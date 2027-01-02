/** Renderizadores de domínio: Bancos/Dívidas, Tributário/Reforma e Acesso à Justiça/Pensão. */

import { loadBcbCatalog } from "./bcb-catalog.js";
import { getDomainEngine } from "./loaders.js";
import { formatUnitPt, statusBadge } from "./render-utils.js";
import {
  AVISO_LEGAL,
  appState,
  el,
  esc,
  formatBrlStr,
  getSelectedRefDate,
  renderErrorBox,
} from "./state.js";

const ENQUADRAMENTO_TEMA27_LABELS = Object.freeze({
  teto_regulatorio_excedido: "Acima do teto legal/regulatório",
  dentro_ou_abaixo_media: "Dentro ou abaixo da média BCB",
  acima_media_faixa_comum: "Acima da média (faixa usual)",
  discrepancia_relevante: "Discrepância relevante (1,5x a 2,0x)",
  discrepancia_substancial: "Discrepância substancial (≥ 2,0x)",
  indeterminado_sem_referencia: "Sem referência BCB no período",
});

export function syncFinanceiroGroupVisibility(mode) {
  document.querySelectorAll("[data-fin-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.finGroup !== mode;
  });
}

export function renderFinanceiroResultCard(target, title, kpisHtml, res, extraHtml = "") {
  const prazosHtml = res.prazos.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Prazos Legais / Regulatórios</span></div><ul class="program-sublist">${res.prazos.map((p) => `<li><strong>${esc(p.descricao)}:</strong> ${esc(formatUnitPt(p.prazo_quantidade, p.unidade))}${p.data_limite ? ` · até ${esc(p.data_limite)}` : ""} <span class="mono" style="font-size:0.78rem">(${esc(p.base_legal)})</span></li>`).join("")}</ul></div>`
    : "";
  const direitosHtml = res.direitos_aplicaveis.length
    ? `<ul class="program-sublist">${res.direitos_aplicaveis.map((d) => `<li>${esc(d)}</li>`).join("")}</ul>`
    : "";
  const jec = res.juizado_especial;
  const jecLabels = {
    jec_sem_advogado: "JEC sem advogado (<= 20 SM)",
    jec_com_advogado: "JEC com advogado / Defensoria (<= 40 SM)",
    justica_comum: "Justiça Comum (> 40 SM)",
    valor_nao_informado: "Alçada JEC informativa",
  };
  const jecHtml = `
    <div class="rule-row" style="border-left:4px solid var(--blue)">
      <div class="program-head">
        <span class="program-name">Juizado Especial Cível (Lei nº 9.099/1995)</span>
        <span class="program-amount">${esc(jecLabels[jec.via_recomendada] || jec.via_recomendada)}</span>
      </div>
      <div style="font-size:0.86rem;color:var(--ink-secondary)">
        ${esc(jec.resumo)}
      </div>
    </div>
  `;
  const passosHtml = res.passos_acao.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Onde e como agir (roteiro prático)</span></div><ul class="program-sublist">${res.passos_acao.map((s) => `<li><strong>${s.ordem}. ${esc(s.canal)}:</strong> ${esc(s.acao)}${s.url_oficial ? ` <a href="${esc(s.url_oficial)}" target="_blank" rel="noopener noreferrer">Canal oficial</a>` : ""}</li>`).join("")}</ul></div>`
    : "";
  const ressalvasHtml = res.ressalvas.length
    ? `<ul class="program-sublist">${res.ressalvas.map((r) => `<li><strong>Ressalva:</strong> ${esc(r)}</li>`).join("")}</ul>`
    : "";
  const citacoesHtml = res.citacoes
    .map((c) => `${c.norma} (${c.dispositivo})`)
    .join(" · ");

  target.innerHTML = `
    <div class="sheet-header">
      <h2>${esc(title)}</h2>
      ${statusBadge(res.status)}
    </div>
    <p style="margin:0 0 12px;color:var(--ink-primary);font-weight:500">${esc(res.resumo)}</p>
    <div class="kpi-strip">${kpisHtml}</div>
    ${extraHtml}
    ${direitosHtml}
    ${prazosHtml}
    ${jecHtml}
    ${passosHtml}
    ${ressalvasHtml}
    <div class="program-legal">${esc(citacoesHtml)} · Tabela ${esc(res.versao_parametros)}</div>
    <p style="margin:8px 0 0;font-size:0.78rem;color:var(--ink-muted)">
      ${esc(res.aviso_legal || getDomainEngine("financeiro.js")?.AVISO_LEGAL_FINANCEIRO || AVISO_LEGAL)}
    </p>
  `;
}

export function renderFinanceiroResults() {
  const target = el("financeiro-results");
  if (!target || !appState.financeiroBundle || !appState.paramsBundle) return;
  const mode = el("fin-mode") ? el("fin-mode").value : "pix_med";
  syncFinanceiroGroupVisibility(mode);

  try {
    const {
      evaluatePixMedBanco,
      evaluateRotativoConsignado,
      evaluateSuperendividamento,
      evaluateNegativacaoSpcSerasa,
      evaluateJurosBancarios,
      consultarInstituicaoBcbRdr,
    } = getDomainEngine("financeiro.js");
    const refDate = getSelectedRefDate();
    if (mode === "juros_bancarios") {
      const renderWithCat = (bcbCat) => {
        const taxaVal = (el("fin-juros-taxa")?.value || "").trim();
        const taxaAnualCcbVal = (el("fin-juros-taxa-anual-ccb")?.value || "").trim();
        const parcelaRealVal = (el("fin-juros-parcela-real")?.value || "").trim();
        const res = evaluateJurosBancarios(
          appState.financeiroBundle,
          appState.paramsBundle,
          bcbCat,
          {
            modalidade: el("fin-juros-modalidade").value,
            data_contratacao: el("fin-juros-data").value || "2026-06-15",
            tipo_taxa_informada: el("fin-juros-tipo-taxa").value,
            taxa_informada_pct: taxaVal || null,
            periodicidade_taxa: el("fin-juros-periodicidade").value,
            taxa_anual_contrato_pct: taxaAnualCcbVal || null,
            valor_financiado: el("fin-juros-valor").value || "0.00",
            numero_parcelas: Number(el("fin-juros-parcelas").value || 0),
            parcelas_pagas: Number(el("fin-juros-pagas").value || 0),
            parcela_real_contrato: parcelaRealVal || null,
            dias_ate_primeira_parcela: Number(el("fin-juros-dias-1a").value || 30),
            contrato_sem_taxa_expressa: el("fin-juros-sem-taxa").checked,
          },
          refDate,
        );
        const razaoTxt = res.razao_sobre_media_bcb ? `${res.razao_sobre_media_bcb}× média` : "N/D";
        const kpisHtml = `
          <div class="kpi-box highlight">
            <span class="kpi-label">Sua taxa vs. BCB</span>
            <span class="kpi-value">${esc(razaoTxt)}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Taxa informada</span>
            <span class="kpi-value">${res.taxa_contrato_am_pct ? `${esc(res.taxa_contrato_am_pct)}% a.m.` : "Ausente"}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Média BCB (${esc(res.mes_referencia_bcb || "N/D")})</span>
            <span class="kpi-value">${res.taxa_media_bcb_am_pct ? `${esc(res.taxa_media_bcb_am_pct)}% a.m.` : "N/D"}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">${res.tipo_amortizacao === "rotativo" ? "Excesso mensal est." : "Impacto nominal total"}</span>
            <span class="kpi-value">${esc(formatBrlStr(res.economia_total_nominal_estimada))}</span>
          </div>
        `;
        const extraLines = [];
        if (res.parcela_teorica_contrato && res.parcela_referencia_bcb) {
          extraLines.push(
            `<strong>Parcela teórica no contrato:</strong> ${esc(formatBrlStr(res.parcela_teorica_contrato))} · ` +
              `<strong>Na média BCB:</strong> ${esc(formatBrlStr(res.parcela_referencia_bcb))} · ` +
              `<strong>Diferença/mês:</strong> ${esc(formatBrlStr(res.economia_mensal_estimada))}<br/>` +
              `<strong>Já pagas (nominal):</strong> ${esc(formatBrlStr(res.diferenca_nominal_pagas))} · ` +
              `<strong>Vincendas (nominal):</strong> ${esc(formatBrlStr(res.economia_estimada_vincendas))}`,
          );
        }
        if (res.divergencia_parcela_detectada) {
          extraLines.push(
            `<strong>Alerta de parcela real:</strong> diferença de ${esc(formatBrlStr(res.diferenca_parcela_real_vs_teorica))} — verifique IOF, tarifas ou seguro prestamista (Tema 972 STJ).`,
          );
        }
        const pctBar = res.razao_sobre_media_bcb
          ? Math.min(100, Math.max(4, Math.round((Number(res.razao_sobre_media_bcb) / 2.5) * 100)))
          : 0;
        const barHtml = res.razao_sobre_media_bcb
          ? `<div style="margin:8px 0 6px"><div style="height:10px;border-radius:999px;background:var(--line);overflow:hidden"><div style="width:${pctBar}%;height:100%;background:${res.violacao_teto_regulatorio || res.enquadramento_tema_27 === "discrepancia_substancial" ? "var(--danger,#b91c1c)" : res.enquadramento_tema_27 === "discrepancia_relevante" ? "var(--warn,#b45309)" : "var(--blue,#1d4ed8)"}"></div></div><div style="display:flex;justify-content:space-between;font-size:0.74rem;color:var(--ink-muted)"><span>0×</span><span>1,0× média</span><span>1,5×</span><span>2,0×</span><span>2,5×+</span></div></div>`
          : "";
        const enqLabel = Object.hasOwn(ENQUADRAMENTO_TEMA27_LABELS, res.enquadramento_tema_27)
          ? ENQUADRAMENTO_TEMA27_LABELS[res.enquadramento_tema_27]
          : res.enquadramento_tema_27;
        const extraHtml = `<div class="rule-row"><div class="program-head"><span class="program-name">Comparativo SGS ${esc(res.sgs_codigo_am)} (% a.m.) / ${esc(res.sgs_codigo_aa)} (% a.a.)</span><span class="program-amount">${esc(enqLabel)}</span></div>${barHtml}<div style="font-size:0.86rem;color:var(--ink-secondary)">${extraLines.join("<br/>") || "Informe valor financiado e parcelas para estimar o impacto nominal em reais."}</div></div>`;
        renderFinanceiroResultCard(
          target,
          "Auditoria de Juros vs. Média BCB (Tema 27 STJ)",
          kpisHtml,
          res,
          extraHtml,
        );
      };
      if (appState.bcbCatalog) {
        renderWithCat(appState.bcbCatalog);
      } else {
        target.innerHTML = `<div class="sheet-header"><h2>Carregando séries oficiais do Banco Central…</h2></div>`;
        loadBcbCatalog()
          .then((cat) => {
            if (el("fin-mode")?.value === "juros_bancarios") renderWithCat(cat);
          })
          .catch(() => {
            if (el("fin-mode")?.value === "juros_bancarios") renderWithCat(null);
          });
      }
      return;
    }
    if (mode === "ranking_bancos_bcb") {
      const renderRdr = (bcbCat) => {
        const res = consultarInstituicaoBcbRdr(bcbCat, {
          consulta: el("fin-rdr-consulta").value || "itau",
          porte: el("fin-rdr-porte").value || "todos",
          limite: Number(el("fin-rdr-limite").value || 10),
        });
        const rowsHtml = res.resultados.length
          ? `<div class="rule-row"><table style="width:100%;border-collapse:collapse;font-size:0.84rem"><thead><tr><th style="text-align:left;padding:6px 4px;border-bottom:1px solid var(--line)">Instituição</th><th style="text-align:left;padding:6px 4px;border-bottom:1px solid var(--line)">Porte</th><th style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)">Índice / 1M</th><th style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)">Procedentes</th><th style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)">Total</th><th style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)">Clientes CCS+SCR</th></tr></thead><tbody>${res.resultados.map((item) => `<tr><td style="padding:6px 4px;border-bottom:1px solid var(--line)"><strong>${esc(item.nome)}</strong>${item.cnpj8 ? ` <span class="mono" style="font-size:0.74rem;color:var(--ink-muted)">(${esc(item.cnpj8)})</span>` : ""}</td><td style="padding:6px 4px;border-bottom:1px solid var(--line)">${item.porte === "top15" ? "Top 15 / ≥4M" : "Demais"}</td><td style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)" class="mono">${item.indice_reclamacoes ? esc(item.indice_reclamacoes) : "N/D"}</td><td style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)" class="mono">${esc(item.reg_procedentes)}</td><td style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)" class="mono">${esc(item.total_reclamacoes)}</td><td style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)" class="mono">${Number(item.clientes_ccs_scr).toLocaleString("pt-BR")}</td></tr>`).join("")}</tbody></table><p style="margin:6px 0 0;font-size:0.74rem;color:var(--ink-muted)">No layout 2026 do BCB, a coluna <em>Procedentes</em> traz o valor bruto não extrapolado quando &gt; 0 — por isso pode diferir de Índice × Clientes / 1M em grandes conglomerados.</p></div>`
          : `<div class="rule-row"><div style="font-size:0.86rem;color:var(--ink-secondary)">Nenhum resultado encontrado no BCB RDR para a busca informada.</div></div>`;
        const cgSectionHtml = res.consumidor_gov_disponivel
          ? res.resultados_consumidor_gov.length
            ? `<div class="rule-row"><div class="program-head"><span class="program-name">Consumidor.gov.br (Senacon/MJSP — últimos ${esc(res.consumidor_gov_periodo_dias || 365)} dias, adesão voluntária)</span><span class="program-amount">${esc(res.total_consumidor_gov_encontrado)} perfil(is)</span></div><table style="width:100%;border-collapse:collapse;font-size:0.84rem;margin-top:6px"><thead><tr><th style="text-align:left;padding:6px 4px;border-bottom:1px solid var(--line)">Instituição</th><th style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)">Solução (%)</th><th style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)">Satisfação (1–5)</th><th style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)">Prazo (dias)</th><th style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)">Respondidas (%)</th></tr></thead><tbody>${res.resultados_consumidor_gov.map((cg) => `<tr><td style="padding:6px 4px;border-bottom:1px solid var(--line)"><strong>${esc(cg.nome_fantasia)}</strong></td><td style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)" class="mono">${cg.indice_solucao_pct ? `${esc(cg.indice_solucao_pct)}%` : "N/D"}</td><td style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)" class="mono">${cg.indice_satisfacao ? esc(cg.indice_satisfacao) : "N/D"}</td><td style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)" class="mono">${cg.prazo_medio_resposta_dias ? esc(cg.prazo_medio_resposta_dias) : "N/D"}</td><td style="text-align:right;padding:6px 4px;border-bottom:1px solid var(--line)" class="mono">${cg.reclamacoes_respondidas_pct ? `${esc(cg.reclamacoes_respondidas_pct)}%` : "N/D"}</td></tr>`).join("")}</tbody></table><p style="margin:8px 0 0;font-size:0.76rem;color:var(--ink-muted)">${esc(res.aviso_metodologico_consumidor_gov)}</p></div>`
            : `<div class="rule-row"><div class="program-head"><span class="program-name">Consumidor.gov.br (Senacon/MJSP — adesão voluntária)</span></div><div style="font-size:0.84rem;color:var(--ink-secondary)">Nenhum perfil correspondente encontrado (a ausência não indica irregularidade). Nota: a adesão é voluntária, sem denominador de clientes ativos e reclamações não avaliadas após 20 dias contam como &ldquo;Resolvidas&rdquo;.</div></div>`
          : "";
        // Nota (M-050): botões de impressão/cópia/QR são montados centralmente por
        // `report-actions.js` (`mountReportToolbar`) via slug `ranking-bancos-bcb`.
        target.innerHTML = `
          <div class="sheet-header">
            <h2>Ranking de Bancos — BCB RDR &amp; Consumidor.gov.br</h2>
            ${statusBadge(res.fonte_dados === "catalogo_local" ? "elegivel_com_ressalvas" : "pendente_analise_ou_prazo")}
          </div>
          <p style="margin:0 0 12px;color:var(--ink-primary);font-weight:500">${esc(res.resumo)}</p>
          <div class="kpi-strip">
            <div class="kpi-box highlight"><span class="kpi-label">Trimestre BCB RDR</span><span class="kpi-value">${esc(res.trimestre_referencia || "N/D")}</span></div>
            <div class="kpi-box"><span class="kpi-label">BCB RDR</span><span class="kpi-value">${esc(res.total_encontrado)}</span></div>
            ${res.consumidor_gov_disponivel ? `<div class="kpi-box"><span class="kpi-label">Consumidor.gov (365d)</span><span class="kpi-value">${esc(res.total_consumidor_gov_encontrado)}</span></div>` : ""}
            <div class="kpi-box"><span class="kpi-label">Fontes</span><span class="kpi-value">${res.consumidor_gov_disponivel ? "BCB + Senacon" : "BCB RDR (ODbL)"}</span></div>
          </div>
          ${rowsHtml}
          ${cgSectionHtml}
          <div class="rule-row" style="border-left:4px solid var(--blue)">
            <div class="program-head"><span class="program-name">Qual canal usar?</span></div>
            <div style="font-size:0.86rem;color:var(--ink-secondary)">${esc(res.orientacao_canais)}</div>
          </div>
          <p style="margin:8px 0 0;font-size:0.78rem;color:var(--ink-muted)"><strong>${esc(res.aviso_nao_comercial)}</strong></p>
          <p style="margin:6px 0 0;font-size:0.76rem;color:var(--ink-muted)">${esc(res.aviso_legal)}</p>
        `;
      };
      if (appState.bcbCatalog) {
        renderRdr(appState.bcbCatalog);
      } else {
        target.innerHTML = `<div class="sheet-header"><h2>Carregando BCB RDR…</h2></div>`;
        loadBcbCatalog()
          .then((cat) => {
            if (el("fin-mode")?.value === "ranking_bancos_bcb") renderRdr(cat);
          })
          .catch(() => {
            if (el("fin-mode")?.value === "ranking_bancos_bcb") renderRdr(null);
          });
      }
      return;
    }
    if (mode === "pix_med") {
      const dataEventoVal = (el("fin-pix-data")?.value || "").trim();
      const res = evaluatePixMedBanco(
        appState.financeiroBundle,
        appState.paramsBundle,
        {
          tipo_ocorrencia: el("fin-pix-tipo").value,
          dias_desde_evento: Number(el("fin-pix-dias").value || 0),
          valor_afetado: el("fin-pix-valor").value || "0.00",
          contestou_no_banco: el("fin-pix-contestou").checked,
          registrou_bo: el("fin-pix-bo").checked,
          coacao_ou_falha_seguranca_banco: el("fin-pix-falha").checked,
          tarifa_cobrada_em_pacote_essencial: el("fin-pix-tarifa").checked,
          engano_justificavel: el("fin-pix-engano").checked,
          data_evento: dataEventoVal || null,
        },
        refDate,
      );
      const medTxt =
        res.tipo_ocorrencia === "tarifa_pacote_essencial"
          ? "Pacote Essencial"
          : res.med_elegivel
            ? `Sim (até ${res.prazo_med_dias}d)`
            : `Fora (${res.prazo_med_dias}d)`;
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Janela MED / Direito</span>
          <span class="kpi-value">${esc(medTxt)}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">MED 2.0 (multicamadas)</span>
          <span class="kpi-value">${res.rastreamento_multicamadas_ativo ? "Ativo (26/10+)" : "1º nível (pré-26/10)"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Restituição estimada</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_restituicao_estimado))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Devolução em dobro</span>
          <span class="kpi-value">${res.devolucao_em_dobro ? "Sim (CDC art. 42)" : "Simples / Apuração"}</span>
        </div>
      `;
      renderFinanceiroResultCard(
        target,
        "Pix MED 2.0, Fraudes Bancárias & Serviços Essenciais",
        kpisHtml,
        res,
      );
    } else if (mode === "rotativo_consignado") {
      const taxaRaw = (el("fin-consig-taxa")?.value || "").trim();
      const res = evaluateRotativoConsignado(
        appState.financeiroBundle,
        appState.paramsBundle,
        {
          modalidade: el("fin-rc-modalidade").value,
          valor_divida_original: el("fin-rot-orig").value || "0.00",
          total_cobrado_com_juros: el("fin-rot-cobrado").value || "0.00",
          ja_pagou_excesso: el("fin-rot-pago").checked,
          perfil_consignado: el("fin-consig-perfil").value,
          renda_liquida_base: el("fin-consig-renda").value || "0.00",
          desconto_emprestimo_atual: el("fin-consig-emp").value || "0.00",
          desconto_cartao_atual: el("fin-consig-cart").value || "0.00",
          taxa_juros_mensal_cobrada_pct: taxaRaw || null,
          desconto_nao_autorizado: el("fin-consig-nao-aut").checked,
          dias_desde_concessao_inss: Number(el("fin-consig-dias").value || 0),
          engano_justificavel: el("fin-rc-engano").checked,
        },
        refDate,
      );
      let kpisHtml;
      if (res.modalidade === "rotativo_cartao") {
        kpisHtml = `
          <div class="kpi-box highlight">
            <span class="kpi-label">Teto legal (100% / 2x)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.teto_legal_total))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Excesso cobrado</span>
            <span class="kpi-value">${esc(formatBrlStr(res.excesso_acima_teto))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Restituição / Abatimento</span>
            <span class="kpi-value">${esc(formatBrlStr(res.valor_restituicao_estimado))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Violação do teto?</span>
            <span class="kpi-value">${res.violacao_teto_detectada ? "Sim — irregular" : "Dentro do limite"}</span>
          </div>
        `;
      } else {
        const alertaTxt = res.excede_teto_juros_inss
          ? "Juros > Teto CNPS"
          : Number(res.excesso_mensal_desconto) > 0
            ? `Excesso ${formatBrlStr(res.excesso_mensal_desconto)}`
            : "Dentro da margem";
        kpisHtml = `
          <div class="kpi-box highlight">
            <span class="kpi-label">Teto mensal total</span>
            <span class="kpi-value">${esc(formatBrlStr(res.limite_total_mensal))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Teto empréstimo / cartão</span>
            <span class="kpi-value">${esc(formatBrlStr(res.limite_emprestimo_mensal))} + ${esc(formatBrlStr(res.limite_cartao_mensal))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Margem disponível</span>
            <span class="kpi-value">${esc(formatBrlStr(res.margem_disponivel_total))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Status de margem/juros</span>
            <span class="kpi-value">${esc(alertaTxt)}</span>
          </div>
        `;
      }
      renderFinanceiroResultCard(
        target,
        "Rotativo do Cartão (100%) & Margem Consignável",
        kpisHtml,
        res,
      );
    } else if (mode === "superendividamento") {
      const res = evaluateSuperendividamento(
        appState.financeiroBundle,
        appState.paramsBundle,
        {
          renda_mensal_liquida: el("fin-sup-renda").value || "0.00",
          parcelas_dividas_consumo_mensais: el("fin-sup-parcelas").value || "0.00",
          dividas_excluidas_garantia_ou_fiscais: el("fin-sup-excluidas").value || "0.00",
          total_dividas_consumo_acumulado: el("fin-sup-total").value || "0.00",
          inclui_emprestimo_consignado: el("fin-sup-consignado").checked,
          ja_repactuou_nos_ultimos_2_anos: el("fin-sup-repactuou").checked,
        },
        refDate,
      );
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Lei 14.181 aplicável?</span>
          <span class="kpi-value">${res.enquadra_superendividamento ? "Sim" : "Não / Ressalva"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Comprometimento</span>
          <span class="kpi-value">${esc(res.comprometimento_dividas_pct)}%</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Mínimo existencial</span>
          <span class="kpi-value">${esc(formatBrlStr(res.minimo_existencial_decreto))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Teto plano (5 anos)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.parcela_mensal_maxima_plano_5_anos))}/mês</span>
        </div>
      `;
      const extraHtml = `
        <div class="rule-row">
          <div class="program-head"><span class="program-name">Mínimo Existencial &amp; Parcela de Referência (60x)</span></div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            <strong>Sobra após parcelas atuais:</strong> ${esc(formatBrlStr(res.sobra_apos_parcelas))} ·
            <strong>Déficit sobre mínimo existencial:</strong> ${esc(formatBrlStr(res.deficit_mensal_minimo_existencial))}<br/>
            <strong>Referência em 60x sobre montante acumulado:</strong> ${esc(formatBrlStr(res.parcela_referencia_60x))}/mês
          </div>
        </div>
      `;
      renderFinanceiroResultCard(
        target,
        "Superendividamento & Mínimo Existencial (Lei 14.181/2021)",
        kpisHtml,
        res,
        extraHtml,
      );
    } else {
      const res = evaluateNegativacaoSpcSerasa(
        appState.financeiroBundle,
        appState.paramsBundle,
        {
          tipo_ocorrencia: el("fin-neg-tipo").value,
          dias_uteis_apos_quitacao: Number(el("fin-neg-dias-uteis").value || 0),
          recebeu_notificacao_previa: el("fin-neg-notif").checked,
          anos_desde_vencimento_divida: el("fin-neg-anos").value || "0.0",
          outra_negativacao_legitima_preexistente: el("fin-neg-outra").checked,
          valor_cobrado_ou_pago_indevido: el("fin-neg-valor").value || "0.00",
          ja_pagou_valor_indevido: el("fin-neg-pago").checked,
          engano_justificavel: el("fin-neg-engano").checked,
        },
        refDate,
      );
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Exclusão imediata?</span>
          <span class="kpi-value">${res.direito_exclusao_imediata ? "Sim" : "Não / Prazo ativo"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Dano moral (STJ)</span>
          <span class="kpi-value">${res.cabimento_dano_moral ? "Cabível em tese" : "Afastado / N/A"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Prazo baixa / cadastro</span>
          <span class="kpi-value">${res.prazo_baixa_dias_uteis}d úteis / ${res.prazo_max_cadastro_anos}a</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Restituição estimada</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_restituicao_estimado))}</span>
        </div>
      `;
      renderFinanceiroResultCard(
        target,
        "Negativação Indevida & Prescrição SPC/Serasa",
        kpisHtml,
        res,
      );
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function syncTributarioGroupVisibility(mode) {
  document.querySelectorAll("[data-trib-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.tribGroup !== mode;
  });
}

export function renderTributarioResultCard(target, title, kpisHtml, res, extraHtml = "") {
  const prazosHtml = res.prazos.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Prazos Legais &amp; Prescricionais</span></div><ul class="program-sublist">${res.prazos.map((p) => `<li><strong>${esc(p.descricao)}:</strong> ${esc(formatUnitPt(p.prazo_quantidade, p.unidade))}${p.data_limite ? ` · até ${esc(p.data_limite)}` : ""} <span class="mono" style="font-size:0.78rem">(${esc(p.base_legal)})</span></li>`).join("")}</ul></div>`
    : "";
  const direitosHtml = res.direitos_aplicaveis.length
    ? `<ul class="program-sublist">${res.direitos_aplicaveis.map((d) => `<li>${esc(d)}</li>`).join("")}</ul>`
    : "";
  const passosHtml = res.passos_acao.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Onde e como agir (roteiro prático)</span></div><ul class="program-sublist">${res.passos_acao.map((s) => `<li><strong>${s.ordem}. ${esc(s.canal)}:</strong> ${esc(s.acao)}${s.url_oficial ? ` <a href="${esc(s.url_oficial)}" target="_blank" rel="noopener noreferrer">Canal oficial</a>` : ""}</li>`).join("")}</ul></div>`
    : "";
  const ressalvasHtml = res.ressalvas.length
    ? `<ul class="program-sublist">${res.ressalvas.map((r) => `<li><strong>Ressalva:</strong> ${esc(r)}</li>`).join("")}</ul>`
    : "";
  const citacoesHtml = res.citacoes
    .map((c) => `${c.norma} (${c.dispositivo})`)
    .join(" · ");

  target.innerHTML = `
    <div class="sheet-header">
      <h2>${esc(title)}</h2>
      ${statusBadge(res.status)}
    </div>
    <p style="margin:0 0 12px;color:var(--ink-primary);font-weight:500">${esc(res.resumo)}</p>
    <div class="kpi-strip">${kpisHtml}</div>
    ${extraHtml}
    ${direitosHtml}
    ${prazosHtml}
    ${passosHtml}
    ${ressalvasHtml}
    <div class="program-legal">${esc(citacoesHtml)} · Tabela ${esc(res.versao_parametros)}</div>
    <p style="margin:8px 0 0;font-size:0.78rem;color:var(--ink-muted)">
      ${esc(res.aviso_legal || getDomainEngine("tributario.js")?.AVISO_LEGAL_TRIBUTARIO || AVISO_LEGAL)}
    </p>
  `;
}

export function renderTributarioResults() {
  const target = el("tributario-results");
  if (!target || !appState.tributarioBundle) return;
  const mode = el("trib-mode") ? el("trib-mode").value : "ir_doenca_grave";
  syncTributarioGroupVisibility(mode);

  try {
    const { evaluateIrDoencaGrave, evaluateIrpfAnual, evaluateCashbackReforma } =
      getDomainEngine("tributario.js");
    const refDate = getSelectedRefDate();
    if (mode === "ir_doenca_grave") {
      const res = evaluateIrDoencaGrave(
        {
          condicao_medica: el("trib-ir-condicao").value,
          tipo_rendimento: el("trib-ir-rend").value,
          possui_laudo_medico_oficial: el("trib-ir-laudo-of").checked,
          possui_laudo_medico_particular: el("trib-ir-laudo-part").checked,
          doenca_em_remissao_sem_sintomas: el("trib-ir-remissao").checked,
          ir_retido_mensal_medio: el("trib-ir-retido").value || "0.00",
          meses_desde_diagnostico_com_ir: Number(el("trib-ir-meses").value || 0),
        },
        appState.tributarioBundle,
        refDate,
      );
      const viaTxt = !res.isencao_aplicavel
        ? "Não aplicável"
        : res.via_administrativa_pronta
          ? "Admin pronta (laudo oficial)"
          : res.via_judicial_dispensa_laudo_oficial
            ? "Judicial (Súm. 598 STJ)"
            : "Obter laudo";
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Isenção (Lei 7.713/88)</span>
          <span class="kpi-value">${res.isencao_aplicavel ? (res.isencao_parcial_apenas_inatividade ? "Sim (proventos)" : "Sim (integral)") : "Não elegível"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Economia anual (13m)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.economia_anual_estimada))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Restituição (${res.meses_restituiveis}m / máx. 60m)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.restituicao_retroativa_estimada))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Via &amp; JEF (<= ${esc(formatBrlStr(res.teto_jef))})</span>
          <span class="kpi-value">${esc(viaTxt)} · ${res.cabe_jef ? "Cabe JEF" : "Vara Fed."}</span>
        </div>
      `;
      renderTributarioResultCard(
        target,
        "Isenção de IRPF por Doença Grave (Lei nº 7.713/1988)",
        kpisHtml,
        res,
      );
    } else if (mode === "irpf_anual") {
      const res = evaluateIrpfAnual(
        {
          rendimentos_tributaveis_anuais: el("trib-irpf-rend").value || "0.00",
          contribuicao_previdencia_oficial: el("trib-irpf-prev").value || "0.00",
          numero_dependentes: Number(el("trib-irpf-dep").value || 0),
          despesas_medicas_anuais: el("trib-irpf-med").value || "0.00",
          despesas_educacao_anuais: el("trib-irpf-edu").value || "0.00",
          qtd_pessoas_educacao: Number(el("trib-irpf-edu-qtd").value || 0),
          contribuicao_pgbl_anual: el("trib-irpf-pgbl").value || "0.00",
          pensao_alimenticia_judicial_anual: el("trib-irpf-pensao").value || "0.00",
          irrf_retido_ou_carne_leao_anual: el("trib-irpf-retido").value || "0.00",
          aposentado_65_mais: el("trib-irpf-65").checked,
          outros_rendimentos_isentos_ou_exclusivos_anuais: el("trib-irpf-outros").value || "0.00",
        },
        appState.tributarioBundle,
        refDate,
      );
      const fmtSaldo = (raw) => {
        const s = String(raw || "0.00");
        if (s.startsWith("-")) return `Restituição ${formatBrlStr(s.slice(1))}`;
        return `Imposto a pagar ${formatBrlStr(s)}`;
      };
      const modLabels = {
        completo: "Declaração Completa",
        simplificado: "Desconto Simplificado",
        empate: "Empate técnico",
      };
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Opção mais vantajosa</span>
          <span class="kpi-value">${esc(modLabels[res.modelo_mais_vantajoso] || res.modelo_mais_vantajoso)}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Economia vs. outro modelo</span>
          <span class="kpi-value">${esc(formatBrlStr(res.economia_escolha))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">IR Devido Simplificado</span>
          <span class="kpi-value">${esc(formatBrlStr(res.imposto_devido_simplificado))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">IR Devido Completa (${esc(res.aliquota_efetiva_melhor_pct)}%)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.imposto_devido_completa))}</span>
        </div>
      `;
      const extraHtml = `
        <div class="rule-row" style="border-left:4px solid var(--blue)">
          <div class="program-head">
            <span class="program-name">Comparativo de Bases, Redutor Lei nº 15.270/2025 &amp; Saldo na DAA</span>
            <span class="program-amount">${res.alerta_altas_rendas ? "Alerta Altas Rendas (> R$ 600k)" : `Alíquota efetiva ${esc(res.aliquota_efetiva_melhor_pct)}%`}</span>
          </div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            <strong>Simplificada:</strong> desc. ${esc(formatBrlStr(res.desconto_simplificado))} · base ${esc(formatBrlStr(res.base_simplificada))} · redutor art. 11-A ${esc(formatBrlStr(res.reducao_lei_15270_simplificado))} · <strong>${esc(fmtSaldo(res.saldo_simplificado))}</strong><br/>
            <strong>Completa:</strong> deduções ${esc(formatBrlStr(res.total_deducoes_legais))} (dep. ${esc(formatBrlStr(res.deducao_dependentes))}, edu. ${esc(formatBrlStr(res.deducao_educacao_aproveitada))}, PGBL ${esc(formatBrlStr(res.deducao_pgbl_aproveitada))}) · base ${esc(formatBrlStr(res.base_completa))} · redutor ${esc(formatBrlStr(res.reducao_lei_15270_completa))} · <strong>${esc(fmtSaldo(res.saldo_completo))}</strong>
          </div>
        </div>
      `;
      renderTributarioResultCard(
        target,
        "Comparativo IRPF Anual (Simplificado × Completa + Lei nº 15.270/2025)",
        kpisHtml,
        res,
        extraHtml,
      );
    } else {
      const res = evaluateCashbackReforma(
        {
          inscrito_cadunico: el("trib-cb-cadunico").checked,
          cpf_regular: el("trib-cb-cpf").checked,
          reside_no_brasil: el("trib-cb-brasil").checked,
          renda_familiar_mensal: el("trib-cb-renda").value || "0.00",
          membros_familia: Number(el("trib-cb-membros").value || 1),
          gasto_mensal_energia: el("trib-cb-energia").value || "0.00",
          gasto_mensal_agua_esgoto: el("trib-cb-agua").value || "0.00",
          gasto_mensal_gas_botijao_ou_canalizado: el("trib-cb-gas").value || "0.00",
          gasto_mensal_telecom: el("trib-cb-telecom").value || "0.00",
          gasto_mensal_demais_itens_tributados: el("trib-cb-demais").value || "0.00",
        },
        appState.tributarioBundle,
        refDate,
      );
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Renda per capita (teto ${esc(formatBrlStr(res.limite_renda_per_capita))})</span>
          <span class="kpi-value">${esc(formatBrlStr(res.renda_per_capita))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Vigente na data</span>
          <span class="kpi-value">${res.cashback_cbs_ativo_na_data ? `${esc(formatBrlStr(res.cashback_mensal_vigente_na_data))}/mês` : "Inicia jan/2027"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Fase 2027 (CBS 100%/20%)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.cashback_mensal_fase_2027_cbs))}/mês (${esc(formatBrlStr(res.cashback_anual_fase_2027_cbs))}/ano)</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Fase Plena 2029+ (CBS+IBS)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.cashback_mensal_fase_plena_cbs_ibs))}/mês (${esc(formatBrlStr(res.cashback_anual_fase_plena_cbs_ibs))}/ano)</span>
        </div>
      `;
      renderTributarioResultCard(
        target,
        "Cashback da Reforma Tributária (CBS/IBS · LC nº 214/2025)",
        kpisHtml,
        res,
      );
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function syncJusticaGroupVisibility(mode) {
  document.querySelectorAll("[data-just-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.justGroup !== mode;
  });
}

export function renderJusticaResultCard(target, title, kpisHtml, res, extraHtml = "") {
  const prazosHtml = res.prazos.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Prazos &amp; Prescrição</span></div><ul class="program-sublist">${res.prazos.map((p) => `<li><strong>${esc(p.descricao)}:</strong> ${esc(formatUnitPt(p.prazo_quantidade, p.unidade))}${p.data_limite ? ` · até ${esc(p.data_limite)}` : ""} <span class="mono" style="font-size:0.78rem">(${esc(p.base_legal)})</span></li>`).join("")}</ul></div>`
    : "";
  const direitosHtml = res.direitos_aplicaveis.length
    ? `<ul class="program-sublist">${res.direitos_aplicaveis.map((d) => `<li>${esc(d)}</li>`).join("")}</ul>`
    : "";
  const passosHtml = res.passos_acao.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Onde e como agir (roteiro prático)</span></div><ul class="program-sublist">${res.passos_acao.map((s) => `<li><strong>${s.ordem}. ${esc(s.canal)}:</strong> ${esc(s.acao)}${s.url_oficial ? ` <a href="${esc(s.url_oficial)}" target="_blank" rel="noopener noreferrer">Canal oficial</a>` : ""}</li>`).join("")}</ul></div>`
    : "";
  const ressalvasHtml = res.ressalvas.length
    ? `<ul class="program-sublist">${res.ressalvas.map((r) => `<li><strong>Ressalva:</strong> ${esc(r)}</li>`).join("")}</ul>`
    : "";
  const citacoesHtml = res.citacoes
    .map((c) => `${c.norma} (${c.dispositivo})`)
    .join(" · ");

  target.innerHTML = `
    <div class="sheet-header">
      <h2>${esc(title)}</h2>
      ${statusBadge(res.status)}
    </div>
    <p style="margin:0 0 12px;color:var(--ink-primary);font-weight:500">${esc(res.resumo)}</p>
    <div class="kpi-strip">${kpisHtml}</div>
    ${extraHtml}
    ${direitosHtml}
    ${prazosHtml}
    ${passosHtml}
    ${ressalvasHtml}
    <div class="program-legal">${esc(citacoesHtml)} · Tabela ${esc(res.versao_parametros)}</div>
    <p style="margin:8px 0 0;font-size:0.78rem;color:var(--ink-muted)">
      ${esc(res.aviso_legal || getDomainEngine("justica.js")?.AVISO_LEGAL_JUSTICA || AVISO_LEGAL)}
    </p>
  `;
}

export function renderJusticaResults() {
  const target = el("justica-results");
  if (!target || !appState.justicaBundle) return;
  const mode = el("just-mode") ? el("just-mode").value : "gratuidade_acesso";
  syncJusticaGroupVisibility(mode);

  try {
    const { evaluateGratuidadeAcesso, evaluatePensaoAlimenticia } = getDomainEngine("justica.js");
    const refDate = getSelectedRefDate();
    if (mode === "gratuidade_acesso") {
      const res = evaluateGratuidadeAcesso(
        {
          tipo_causa: el("just-grat-causa").value,
          valor_causa: el("just-grat-valor").value || "0.00",
          renda_familiar_mensal: el("just-grat-renda").value || "0.00",
          gastos_saude_ou_extraordinarios_mensais: el("just-grat-gastos").value || "0.00",
          membros_familia: Number(el("just-grat-membros").value || 1),
          recebe_bolsa_familia_ou_bpc: el("just-grat-bf-bpc").checked,
          idoso_renda_ate_1sm: el("just-grat-idoso").checked,
          demanda_pericia_complexa: el("just-grat-pericia").checked,
        },
        appState.justicaBundle,
        refDate,
      );
      const tetoTxt =
        Number(res.teto_juizado_aplicavel) > 0
          ? formatBrlStr(res.teto_juizado_aplicavel)
          : "Vara Comum (s/ JEC)";
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Defensoria / Assistência</span>
          <span class="kpi-value">${esc(res.defensoria_competente)} (${res.presuncao_defensoria_atendida ? "Presunção OK" : "Avaliar vuln."})</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Sem advogado em 1ª inst.?</span>
          <span class="kpi-value">${res.cabe_sem_advogado_1a_instancia ? "Sim (até teto)" : "Advogado / DPE-DPU"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Renda aferida / Per capita</span>
          <span class="kpi-value">${esc(formatBrlStr(res.renda_familiar_aferida))} / ${esc(formatBrlStr(res.renda_per_capita_aferida))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Teto ref. / CPC 98</span>
          <span class="kpi-value">${esc(tetoTxt)} · ${res.suspensao_sucumbencia_anos}a</span>
        </div>
      `;
      const extraHtml = `
        <div class="rule-row" style="border-left:4px solid var(--blue)">
          <div class="program-head">
            <span class="program-name">Órgão Judicial Indicado</span>
            <span class="program-amount">${res.gratuidade_judicial_cpc_aplicavel ? "Gratuidade CPC art. 98" : ""}</span>
          </div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            ${esc(res.orgao_judicial_indicado)}
          </div>
        </div>
      `;
      renderJusticaResultCard(
        target,
        "Gratuidade de Justiça (CPC 98), Defensoria & Juizados",
        kpisHtml,
        res,
        extraHtml,
      );
    } else {
      const res = evaluatePensaoAlimenticia(
        {
          cenario: el("just-pen-cenario").value,
          possui_titulo_judicial_ou_acordo_homologado: el("just-pen-titulo").checked,
          valor_parcela_mensal: el("just-pen-parcela").value || "0.00",
          parcelas_atrasadas_total: Number(el("just-pen-atrasadas").value || 0),
          ganhos_liquidos_alimentante: el("just-pen-renda-liq").value || "0.00",
          base_reajuste: el("just-pen-base-reaj").value,
          percentual_salario_minimo: el("just-pen-pct-sm").value || "0.00",
          indice_reajuste_pct: el("just-pen-indice").value || "0.00",
          idade_alimentando: Number(el("just-pen-idade").value || 0),
          alimentando_estudante_tecnico_ou_superior: el("just-pen-estudante").checked,
          alimentando_tem_renda_propria_suficiente: el("just-pen-renda-prop").checked,
        },
        appState.justicaBundle,
        refDate,
      );
      const difSign = Number(res.diferenca_reajuste_mensal) >= 0 ? "+" : "";
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Rito Prisão (3 últimas)</span>
          <span class="kpi-value">${res.rito_prisao_aplicavel ? `${res.parcelas_rito_prisao}x = ${esc(formatBrlStr(res.valor_principal_rito_prisao))}` : "Não aplicável"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Penhora / Total atrasado</span>
          <span class="kpi-value">${res.parcelas_rito_penhora}x (${esc(formatBrlStr(res.valor_principal_rito_penhora))}) · ${esc(formatBrlStr(res.valor_total_principal_atraso))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Parcela reajustada</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_parcela_reajustada))}/mês (${difSign}${esc(formatBrlStr(res.diferenca_reajuste_mensal))})</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Teto 50% em folha (CPC 529)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.teto_desconto_folha_mensal))} (margem ${esc(formatBrlStr(res.margem_adicional_atrasados_folha))})</span>
        </div>
      `;
      const extraHtml = res.exoneracao_automatica_proibida
        ? `<div class="rule-row" style="border-left:4px solid var(--blue)"><div class="program-head"><span class="program-name">Súmula 358 STJ (Maioridade Civil >= 18 anos)</span></div><div style="font-size:0.86rem;color:var(--ink-secondary)">Cancelamento automático da pensão é proibido: exige decisão judicial com contraditório.</div></div>`
        : "";
      renderJusticaResultCard(
        target,
        "Pensão Alimentícia (Execução 3 Parcelas, Desconto 50%, Reajuste e 18 Anos)",
        kpisHtml,
        res,
        extraHtml,
      );
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}
