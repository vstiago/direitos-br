/** Renderizadores de domínio: Consumidor (CDC, ANAC, ANTT, ANEEL, ANATEL, ANS) e Saúde/SUS. */

import { loadAneelCatalog } from "./aneel-catalog.js";
import { getDomainEngine } from "./loaders.js";
import { formatUnitPt, humanizeCitizenText, renderMobilidadeCidadaniaCard, statusBadge } from "./render-utils.js";
import {
  AVISO_LEGAL,
  appState,
  el,
  esc,
  formatBrlStr,
  getSelectedRefDate,
  renderErrorBox,
} from "./state.js";

let aneelCatalogUiBound = false;

function readProdistFromDom() {
  const dic = el("cons-aneel-prodist-dic")?.value.trim() || "";
  const dicLim = el("cons-aneel-prodist-dic-lim")?.value.trim() || "";
  const fic = el("cons-aneel-prodist-fic")?.value.trim() || "";
  const ficLim = el("cons-aneel-prodist-fic-lim")?.value.trim() || "";
  const dmic = el("cons-aneel-prodist-dmic")?.value.trim() || "";
  const dmicLim = el("cons-aneel-prodist-dmic-lim")?.value.trim() || "";
  const eusdb = el("cons-aneel-prodist-eusdb")?.value.trim() || "";
  const consumo = el("cons-aneel-prodist-consumo")?.value.trim() || "";
  const fiob = el("cons-aneel-prodist-fiob")?.value.trim() || "";
  const dicri = el("cons-aneel-prodist-dicri")?.value.trim() || "";
  const dicriLim = el("cons-aneel-prodist-dicri-lim")?.value.trim() || "";
  const dise = el("cons-aneel-prodist-dise")?.value.trim() || "";
  const dataEv = el("cons-aneel-prodist-data-ev")?.value.trim() || "";
  if (!dic && !fic && !dmic && !eusdb && !consumo && !fiob && !dicri && !dise) {
    return null;
  }
  const eventos = [];
  if (dicri) {
    eventos.push({
      duracao_horas: dicri,
      dicri_limite_horas: dicriLim || null,
      dia_critico: true,
      data_evento: dataEv || null,
    });
  }
  if (dise) {
    eventos.push({
      duracao_horas: dise,
      situacao_emergencia: true,
      data_evento: dataEv || null,
    });
  }
  return {
    grupo_tensao: el("cons-aneel-prodist-tensao")?.value || "bt",
    janela: el("cons-aneel-prodist-janela")?.value || "mensal",
    dic_apurado_horas: dic || "0.0",
    dic_limite_horas: dicLim || null,
    fic_apurado: fic ? Number(fic) : null,
    fic_limite: ficLim ? Number(ficLim) : null,
    dmic_apurado_horas: dmic || "0.0",
    dmic_limite_horas: dmicLim || null,
    ja_compensado_na_janela_brl: el("cons-aneel-prodist-ja-comp")?.value.trim() || "0.00",
    eusdb_medio_brl: eusdb || null,
    consumo_medio_kwh: consumo || null,
    tusd_fio_b_kwh: fiob || null,
    eventos,
  };
}

function formatScaledRate(rawInt, scale) {
  if (rawInt === null || rawInt === undefined || typeof rawInt !== "number") return "";
  const neg = rawInt < 0;
  const absStr = String(Math.abs(rawInt)).padStart(String(scale).length, "0");
  const decLen = String(scale).length - 1;
  const idx = absStr.length - decLen;
  const full = `${absStr.slice(0, idx)}.${absStr.slice(idx)}`.replace(/\.?0+$/, "");
  return (neg ? "-" : "") + (full || "0");
}

function bindAneelCatalogUiOnce() {
  if (aneelCatalogUiBound) return;
  const detailsEl = el("cons-aneel-catalogo-details");
  const ufSel = /** @type {HTMLSelectElement | null} */ (el("cons-aneel-uf"));
  const distSel = /** @type {HTMLSelectElement | null} */ (el("cons-aneel-dist"));
  const infoEl = el("cons-aneel-dist-info");
  if (!detailsEl || !ufSel || !distSel || !infoEl) return;
  aneelCatalogUiBound = true;

  /** @type {Array<Record<string, any>>} */
  let dists = [];
  let loaded = false;
  /** @type {string | null} */
  let catalogAsOf = null;
  let lastAutofilledFioB = "";
  const tensaoSel = /** @type {HTMLSelectElement | null} */ (el("cons-aneel-prodist-tensao"));

  const applySelectedDist = () => {
    const selected = dists.find((d) => String(d.id) === distSel.value);
    if (!selected) return;
    const scaleE = 100000;
    const b1 = selected.b1 || {};
    const conv = b1.conv || {};
    const branca = b1.branca || {};
    const setIf = (id, val) => {
      const input = /** @type {HTMLInputElement | null} */ (el(id));
      if (input && val) input.value = val;
    };
    const fioBInput = /** @type {HTMLInputElement | null} */ (el("cons-aneel-prodist-fiob"));
    const tensao = tensaoSel?.value || "bt";
    let fioBNote = "";
    if (tensao === "bt" && typeof b1.fio_b === "number") {
      const fioVal = formatScaledRate(b1.fio_b, scaleE);
      if (fioBInput) fioBInput.value = fioVal;
      lastAutofilledFioB = fioVal;
      fioBNote = "Fio B B1 preenchido (sem tributos)";
    } else if (tensao !== "bt") {
      if (fioBInput && lastAutofilledFioB && fioBInput.value === lastAutofilledFioB) {
        fioBInput.value = "";
      }
      lastAutofilledFioB = "";
      fioBNote = `Grupo ${tensao.toUpperCase()}: informe EUSDBmédio diretamente da fatura (B1 não se aplica)`;
    }
    let tseeFilled = false;
    if (typeof conv.tusd === "number" && typeof conv.te === "number") {
      const total = formatScaledRate(conv.tusd + conv.te, scaleE);
      setIf("cons-aneel-tb-conv", total);
      setIf("fam-tarifa-b1-kwh", total);
      tseeFilled = true;
    }
    if (typeof b1.cde === "number") {
      setIf("fam-cde-kwh", formatScaledRate(b1.cde, scaleE));
      tseeFilled = true;
    }
    if (branca.p && typeof branca.p.tusd === "number" && typeof branca.p.te === "number") {
      setIf("cons-aneel-tb-ponta", formatScaledRate(branca.p.tusd + branca.p.te, scaleE));
    }
    if (branca.i && typeof branca.i.tusd === "number" && typeof branca.i.te === "number") {
      setIf("cons-aneel-tb-inter", formatScaledRate(branca.i.tusd + branca.i.te, scaleE));
    }
    if (branca.fp && typeof branca.fp.tusd === "number" && typeof branca.fp.te === "number") {
      setIf("cons-aneel-tb-fp", formatScaledRate(branca.fp.tusd + branca.fp.te, scaleE));
    }
    const p = selected.ponta;
    const pontaTxt = p
      ? `Ponta: ${p.ini}–${p.fim} (interm. antes: ${p.inter_antes_min !== null && p.inter_antes_min !== undefined ? `${p.inter_antes_min} min` : "não confirmado"}, depois: ${p.inter_depois_min !== null && p.inter_depois_min !== undefined ? `${p.inter_depois_min} min` : "não confirmado"})`
      : "Ponta: não confirmado";
    const vigTxt = `vigência ${selected.vigencia_ini || "N/A"}–${selected.vigencia_fim || "N/A"}${selected.prorrogada ? " (prorrogada)" : ""}`;
    const tseeTxt = tseeFilled ? " · campos TSEE na aba Família preenchidos" : "";
    infoEl.textContent =
      `${selected.sigla} · ${pontaTxt} · ${vigTxt} · as_of ${catalogAsOf ?? "N/A"} · ` +
      `tarifas B1 sem tributos (ODbL)${fioBNote ? ` · ${fioBNote}` : ""}${tseeTxt}`;
  };

  const populateUfs = async () => {
    if (loaded) return;
    infoEl.textContent = "Carregando catálogo offline ANEEL verificado (SHA-256)...";
    try {
      const cat = await loadAneelCatalog();
      const rawList = Array.isArray(cat.distribuidoras) ? cat.distribuidoras : [];
      dists = rawList;
      catalogAsOf = typeof cat.as_of === "string" ? cat.as_of : null;
      const ufs = Array.from(
        new Set(rawList.flatMap((d) => (Array.isArray(d.ufs) ? d.ufs : []))),
      ).sort();
      ufSel.replaceChildren(new Option("Selecionar UF (opcional)", ""));
      ufs.forEach((uf) => ufSel.appendChild(new Option(String(uf), String(uf))));
      loaded = true;
      infoEl.textContent = `Catálogo carregado (${rawList.length} distribuidoras, tarifas B1 sem tributos, ODbL, as_of ${catalogAsOf ?? "N/A"}).`;
    } catch {
      infoEl.textContent = "Catálogo offline indisponível agora — use preenchimento manual.";
    }
  };

  detailsEl.addEventListener("toggle", () => {
    if (detailsEl.open) void populateUfs();
  });

  ufSel.addEventListener("change", () => {
    const uf = ufSel.value;
    distSel.replaceChildren(new Option(uf ? "Selecionar distribuidora" : "Selecione a UF primeiro", ""));
    if (!uf) {
      distSel.disabled = true;
      return;
    }
    const filtered = dists.filter((d) => Array.isArray(d.ufs) && d.ufs.includes(uf));
    filtered.forEach((d) => distSel.appendChild(new Option(String(d.sigla), String(d.id))));
    distSel.disabled = filtered.length === 0;
  });

  distSel.addEventListener("change", () => {
    applySelectedDist();
    renderConsumidorResults();
  });

  tensaoSel?.addEventListener("change", () => {
    if (distSel.value) applySelectedDist();
    renderConsumidorResults();
  });
}

export function syncConsumidorGroupVisibility(mode) {
  document.querySelectorAll("[data-cons-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.consGroup !== mode;
  });
}

export function renderConsumidorResultCard(target, title, kpisHtml, res) {
  const direitosHtml = res.direitos_aplicaveis.length
    ? `<ul class="program-sublist">${res.direitos_aplicaveis.map((d) => `<li>${esc(d)}</li>`).join("")}</ul>`
    : "";
  const prazosHtml = res.prazos.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Prazos Legais / Regulatórios</span></div><ul class="program-sublist">${res.prazos.map((p) => `<li><strong>${esc(p.descricao)}:</strong> ${esc(formatUnitPt(p.prazo_quantidade, p.unidade))} <span class="mono" style="font-size:0.78rem">(${esc(p.base_legal)})</span></li>`).join("")}</ul></div>`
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
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Onde e como reclamar (roteiro prático)</span></div><ul class="program-sublist">${res.passos_acao.map((s) => `<li><strong>${s.ordem}. ${esc(s.canal)}:</strong> ${esc(s.acao)}${s.url_oficial ? ` <a href="${esc(s.url_oficial)}" target="_blank" rel="noopener noreferrer">Canal oficial</a>` : ""}</li>`).join("")}</ul></div>`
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
    ${prazosHtml}
    ${direitosHtml}
    ${jecHtml}
    ${passosHtml}
    ${ressalvasHtml}
    <div class="program-legal">${esc(citacoesHtml)} · Tabela ${esc(res.versao_parametros)}</div>
    <p style="margin:8px 0 0;font-size:0.78rem;color:var(--ink-muted)">
      ${esc(res.aviso_legal || getDomainEngine("consumidor.js")?.AVISO_LEGAL_CONSUMIDOR || AVISO_LEGAL)}
    </p>
  `;
}

export function renderConsumidorResults() {
  const target = el("consumidor-results");
  if (!target || !appState.paramsBundle) return;
  const mode = el("cons-mode") ? el("cons-mode").value : "cdc";
  syncConsumidorGroupVisibility(mode);
  if (mode !== "antt" && !appState.consumidorBundle) return;

  try {
    const refDate = getSelectedRefDate();
    const {
      evaluateCdc,
      evaluateAnacVoo,
      evaluateAneelEnergia,
      evaluateAneelTarifaBranca,
      evaluateAnatelTelecom,
      evaluateAnsPlanoSaude,
    } = mode === "antt" ? {} : getDomainEngine("consumidor.js");
    if (mode === "cdc") {
      const res = evaluateCdc(
        appState.consumidorBundle,
        appState.paramsBundle,
        {
          tipo_caso: el("cons-cdc-tipo").value,
          compra_fora_estabelecimento: el("cons-cdc-fora-loja").checked,
          dias_desde_recebimento_ou_assinatura: Number(el("cons-cdc-dias-compra").value || 0),
          bem_duravel: el("cons-cdc-duravel").checked,
          vicio_oculto: el("cons-cdc-oculto").checked,
          dias_desde_constatacao_vicio: Number(el("cons-cdc-dias-constatacao").value || 0),
          garantia_contratual_dias: Number(el("cons-cdc-garantia-contratual").value || 0),
          produto_essencial: el("cons-cdc-essencial").checked,
          dias_em_reparo: Number(el("cons-cdc-dias-reparo").value || 0),
          valor_pago: el("cons-cdc-valor-pago").value || "0.00",
          valor_frete: el("cons-cdc-valor-frete").value || "0.00",
          valor_cobrado_indevidamente: el("cons-cdc-valor-indevido").value || "0.00",
          ja_pagou_cobranca_indevida: el("cons-cdc-pago-indevido").checked,
          engano_justificavel: el("cons-cdc-engano").checked,
          servico_nao_solicitado: el("cons-cdc-nao-solicitado").checked,
        },
        refDate,
      );
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Restituição estimada</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_restituicao_estimado))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Devolução em dobro</span>
          <span class="kpi-value">${res.devolucao_em_dobro ? "Sim (art. 42 CDC)" : "Não"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Garantia total</span>
          <span class="kpi-value">${res.prazo_garantia_total_dias} dias</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Prazo reparo (art. 18)</span>
          <span class="kpi-value">${res.prazo_sanar_vicio_dias} dias</span>
        </div>
      `;
      renderConsumidorResultCard(target, "CDC — Código de Defesa do Consumidor", kpisHtml, res);
    } else if (mode === "anac") {
      const cotacaoDes = el("cons-anac-des-brl").value.trim();
      const res = evaluateAnacVoo(
        appState.consumidorBundle,
        appState.paramsBundle,
        {
          tipo_ocorrencia: el("cons-anac-tipo").value,
          tipo_voo: el("cons-anac-voo").value,
          horas_espera: el("cons-anac-espera").value || "0.0",
          necessita_pernoite: el("cons-anac-pernoite").checked,
          no_domicilio: el("cons-anac-domicilio").checked,
          forca_maior_ou_clima: el("cons-anac-clima").checked,
          fechamento_fronteira_aeroporto: el("cons-anac-fronteira").checked,
          valor_passagem: el("cons-anac-passagem").value || "0.00",
          cotacao_des_brl: cotacaoDes === "" ? null : cotacaoDes,
          dias_antecedencia_compra: Number(el("cons-anac-antec-compra").value || 0),
          horas_desde_compra: el("cons-anac-horas-compra").value || "0.0",
          horas_aviso_previo_alteracao: el("cons-anac-aviso-previo").value || "72.0",
          minutos_alteracao_horario: Number(el("cons-anac-min-alt").value || 0),
          dias_bagagem_extraviada: Number(el("cons-anac-bag-dias").value || 0),
          dias_desde_recebimento_bagagem: Number(el("cons-anac-bag-prot").value || 0),
          despesas_emergenciais_bagagem: el("cons-anac-bag-gastos").value || "0.00",
          fez_declaracao_especial_valor: el("cons-anac-decl-valor").checked,
        },
        refDate,
      );
      const assistTxt = res.assistencia_material.length
        ? res.assistencia_material.join(" | ")
        : "Sem faixa adicional pela espera";
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Reembolso estimado</span>
          <span class="kpi-value">${esc(formatBrlStr(res.reembolso_estimado_brl))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Compensação DES</span>
          <span class="kpi-value">${res.compensacao_pretericao_des > 0 ? `${res.compensacao_pretericao_des} DES${res.compensacao_pretericao_brl ? ` (${esc(formatBrlStr(res.compensacao_pretericao_brl))})` : ""}` : "N/A"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Teto bagagem</span>
          <span class="kpi-value">${res.limite_bagagem_des} DES${res.limite_bagagem_brl ? ` (${esc(formatBrlStr(res.limite_bagagem_brl))})` : ""}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Regra ANAC</span>
          <span class="kpi-value">${res.versao_regras_anac === "res_400_2016_pre_813" ? "Pré-26/10/2026" : "Res. 813/819 (26/10+)"}</span>
        </div>
      `;
      const extraBlock = `<div class="rule-row"><div class="program-head"><span class="program-name">Assistência Material &amp; Alternativas</span></div><div style="font-size:0.86rem;color:var(--ink-secondary)"><strong>Assistência:</strong> ${esc(assistTxt)}${res.alternativas_disponiveis.length ? `<br/><strong>Alternativas:</strong> ${esc(res.alternativas_disponiveis.join(" "))}` : ""}</div></div>`;
      renderConsumidorResultCard(target, "ANAC — Direitos do Passageiro Aéreo", kpisHtml, res);
      target.insertAdjacentHTML("beforeend", extraBlock);
    } else if (mode === "aneel") {
      bindAneelCatalogUiOnce();
      const prodistInput = readProdistFromDom();
      const res = evaluateAneelEnergia(
        appState.consumidorBundle,
        appState.paramsBundle,
        {
          tipo_ocorrencia: el("cons-aneel-tipo").value,
          zona: el("cons-aneel-zona").value,
          dias_desde_dano: Number(el("cons-aneel-dias-dano").value || 0),
          equipamento_refrigeracao_ou_medicamento: el("cons-aneel-geladeira").checked,
          valor_estimado_dano: el("cons-aneel-valor-dano").value || "0.00",
          horas_sem_energia: el("cons-aneel-horas-sem-luz").value || "0.0",
          origem_externa_distribuicao: el("cons-aneel-externa").checked,
          violou_limite_dic_fic_dmic: el("cons-aneel-dic-fic").checked,
          horas_desde_pedido_religacao: el("cons-aneel-horas-relig").value || "0.0",
          compensacao_prodist: prodistInput,
        },
        refDate,
      );
      const calcComp = res.calculo_compensacao;
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Compensação fatura</span>
          <span class="kpi-value">${res.compensacao_fatura_cabivel ? "Cabível" : "Não se aplica"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Vistoria PID</span>
          <span class="kpi-value">${res.prazo_vistoria_quantidade > 0 ? esc(formatUnitPt(res.prazo_vistoria_quantidade, res.prazo_vistoria_unidade)) : "N/A"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Resposta / Pgto PID</span>
          <span class="kpi-value">${res.prazo_resposta_dias > 0 ? `${res.prazo_resposta_dias}d / ${res.prazo_ressarcimento_dias}d` : "N/A"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">${calcComp ? "Crédito PRODIST" : "Religação máx."}</span>
          <span class="kpi-value">${calcComp ? esc(formatBrlStr(calcComp.total_compensacao_estimada_brl)) : `${res.prazo_religacao_horas}h ${res.religacao_gratuita ? "(gratuita)" : ""}`}</span>
        </div>
      `;
      renderConsumidorResultCard(target, "ANEEL — Energia Elétrica (REN nº 1.000/2021)", kpisHtml, res);
      if (calcComp) {
        const prodistHtml = `
          <div class="rule-row">
            <div class="program-head"><span class="program-name">Memória PRODIST Módulo 8</span></div>
            <div style="font-size:0.86rem;color:var(--ink-secondary)">
              <strong>EUSDBmédio:</strong> ${calcComp.eusdb_medio_utilizado_brl !== null ? esc(formatBrlStr(calcComp.eusdb_medio_utilizado_brl)) : "N/A"} (${esc(calcComp.modo_eusdb)}) ·
              <strong>Vencedor janela:</strong> ${esc(calcComp.indicador_vencedor_janela)} (${esc(formatBrlStr(calcComp.maior_indicador_janela_brl))}) ·
              <strong>DICRI:</strong> ${esc(formatBrlStr(calcComp.compensacao_dicri_brl))} ·
              <strong>DISE:</strong> ${calcComp.compensacao_dise_brl === null ? "pendente AT" : esc(formatBrlStr(calcComp.compensacao_dise_brl))} ·
              <strong>Total:</strong> <strong class="mono">${esc(formatBrlStr(calcComp.total_compensacao_estimada_brl))}</strong>
            </div>
            <div class="mono" style="font-size:0.79rem;color:var(--ink-secondary);margin-top:0.25rem">
              DIC: ${esc(formatBrlStr(calcComp.compensacao_dic_brl))} ·
              FIC: ${esc(formatBrlStr(calcComp.compensacao_fic_brl))} ·
              DMIC: ${esc(formatBrlStr(calcComp.compensacao_dmic_brl))} ·
              Abatido: ${esc(formatBrlStr(calcComp.ja_compensado_descontado_brl))} ·
              Teto 18x: ${calcComp.teto_18x_eusdb_brl !== null ? esc(formatBrlStr(calcComp.teto_18x_eusdb_brl)) : "N/A"}${calcComp.teto_18x_atingido ? " (atingido)" : ""} ·
              Abaixo piso: ${calcComp.abaixo_piso_minimo ? "sim" : "não"} ·
              Expurgado: ${calcComp.expurgado ? "sim" : "não"}
            </div>
          </div>`;
        target.insertAdjacentHTML("beforeend", prodistHtml);
      }
      if (el("cons-aneel-tb-ativar")?.checked) {
        const tbWrap = document.createElement("div");
        try {
          const tbRes = evaluateAneelTarifaBranca(
            appState.consumidorBundle,
            {
              consumo_mensal_kwh: el("cons-aneel-tb-consumo")?.value || "0",
              tipo_ligacao: el("cons-aneel-tb-ligacao")?.value || "monofasico",
              tarifa_convencional_kwh: el("cons-aneel-tb-conv")?.value || "0.70",
              tarifa_ponta_kwh: el("cons-aneel-tb-ponta")?.value || "1.40",
              tarifa_intermediario_kwh: el("cons-aneel-tb-inter")?.value || "0.90",
              tarifa_fora_ponta_kwh: el("cons-aneel-tb-fp")?.value || "0.55",
              pct_ponta_informado: el("cons-aneel-tb-ponta-pct")?.value || null,
              pct_inter_informado: el("cons-aneel-tb-inter-pct")?.value || null,
              icms_aliquota: el("cons-aneel-tb-icms")?.value || null,
              piscofins_aliquota: el("cons-aneel-tb-piscofins")?.value || null,
              cosip_fixa_brl: el("cons-aneel-tb-cosip")?.value || "0.00",
              possui_geracao_distribuida: Boolean(el("cons-aneel-tb-gd")?.checked),
              elegivel_tsee_ou_desconto_social: Boolean(el("cons-aneel-tb-tsee")?.checked),
            },
            refDate,
          );
          const rowsHtml = tbRes.cenarios
            .map(
              (c) => `<li><strong>${esc(c.nome)}:</strong> Branca ${esc(formatBrlStr(c.valor_branca_brl))} vs. Conv. ${esc(formatBrlStr(c.valor_convencional_brl))} (dif. ${esc(formatBrlStr(c.diferenca_brl))}${c.economia_percentual !== null ? `, econ. ${esc(c.economia_percentual)}%` : ""}${c.vantajosa ? " — vantajosa" : ""})</li>`,
            )
            .join("");
          tbWrap.innerHTML = `
            <div class="rule-row">
              <div class="program-head">
                <span class="program-name">Simulador Conservador de Tarifa Branca</span>
                <span class="mono" style="font-size:0.82rem">${esc(tbRes.recomendacao)}</span>
              </div>
              <p style="font-size:0.86rem;margin:0.35rem 0"><strong>Atenção:</strong> ${esc(tbRes.resumo)}</p>
              <div style="font-size:0.84rem">
                <strong>Custo disp.:</strong> ${tbRes.custo_disponibilidade_kwh} kWh ·
                <strong>Tributos aplicados:</strong> ${tbRes.tributos_aplicados ? "sim" : "não (tarifas sem tributos)"}
                ${tbRes.pct_ponta_equilibrio_max !== null ? ` · <strong>Break-even ponta máx.:</strong> <span class="mono">${esc(tbRes.pct_ponta_equilibrio_max)}%</span>` : ""}
              </div>
              ${rowsHtml ? `<ul class="program-sublist">${rowsHtml}</ul>` : ""}
              ${tbRes.aviso_hora_certa ? `<div style="font-size:0.83rem;color:var(--ink-secondary);margin-top:0.35rem"><strong>Hora Certa:</strong> ${esc(tbRes.aviso_hora_certa)}</div>` : ""}
              ${tbRes.aviso_geracao_distribuida ? `<div style="font-size:0.83rem;color:var(--ink-secondary);margin-top:0.25rem"><strong>GD/SCEE:</strong> ${esc(tbRes.aviso_geracao_distribuida)}</div>` : ""}
              <ul class="program-sublist">${tbRes.ressalvas.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
            </div>`;
        } catch (tbErr) {
          renderErrorBox(tbWrap, tbErr);
        }
        target.appendChild(tbWrap);
      }
    } else if (mode === "anatel") {
      const res = evaluateAnatelTelecom(
        appState.consumidorBundle,
        appState.paramsBundle,
        {
          tipo_ocorrencia: el("cons-anatel-tipo").value,
          servico: el("cons-anatel-servico").value,
          dias_desde_cobranca: Number(el("cons-anatel-dias-cob").value || 0),
          valor_contestado: el("cons-anatel-valor-cont").value || "0.00",
          ja_pagou_valor_contestado: el("cons-anatel-pagou").checked,
          dias_sem_resposta_contestacao: Number(el("cons-anatel-dias-sem-resp").value || 0),
          engano_justificavel: el("cons-anatel-engano").checked,
          canal_cancelamento: el("cons-anatel-canal").value,
          em_fidelidade: el("cons-anatel-fidelidade").checked,
          meses_fidelidade_total: Number(el("cons-anatel-fid-total").value || 12),
          meses_restantes_fidelidade: Number(el("cons-anatel-fid-rest").value || 0),
          valor_multa_fidelidade_integral: el("cons-anatel-multa-base").value || "0.00",
          descumprimento_operadora_ou_aumento_indevido: el("cons-anatel-descumprimento").checked,
          horas_sem_servico: el("cons-anatel-horas-off").value || "0.0",
          valor_mensal_plano: el("cons-anatel-mensalidade").value || "0.00",
          recebeu_aviso_previo_15d: el("cons-anatel-aviso-15d").checked,
          havia_contestacao_aberta: el("cons-anatel-contestacao-aberta").checked,
        },
        refDate,
      );
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Restituição estimada</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_restituicao_estimado))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Cobrança suspensa?</span>
          <span class="kpi-value">${res.suspensao_cobranca_valor_contestado ? "Sim (até resposta)" : "Não / já paga"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Multa fidelidade</span>
          <span class="kpi-value">${esc(formatBrlStr(res.multa_fidelidade_proporcional))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Abatimento corte</span>
          <span class="kpi-value">${esc(formatBrlStr(res.desconto_interrupcao_estimado))}</span>
        </div>
      `;
      renderConsumidorResultCard(target, "ANATEL — Novo RGC (Resolução nº 765/2023)", kpisHtml, res);
    } else if (mode === "ans") {
      const res = evaluateAnsPlanoSaude(
        appState.consumidorBundle,
        appState.paramsBundle,
        {
          tipo_demanda: el("cons-ans-demanda").value,
          categoria_atendimento: el("cons-ans-categoria").value,
          dias_uteis_espera: Number(el("cons-ans-espera-du").value || 0),
          dias_uteis_sem_resposta_operadora: Number(el("cons-ans-resp-du").value || 0),
          carencia_cumprida: el("cons-ans-carencia").checked,
          plano_segmentacao_compativel: el("cons-ans-segmentacao").checked,
          valor_procedimento_ou_reembolso: el("cons-ans-valor").value || "0.00",
          prescricao_profissional_habilitado: el("cons-ans-prescricao").checked,
          sem_negativa_expressa_ou_par_ans: el("cons-ans-sem-par").checked,
          sem_alternativa_adequada_no_rol: el("cons-ans-sem-alt").checked,
          evidencia_cientifica_alto_nivel: el("cons-ans-evidencia").checked,
          registro_anvisa: el("cons-ans-anvisa").checked,
          houve_pedido_previo_operadora: el("cons-ans-pedido-previo").checked,
        },
        refDate,
      );
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Prazo máximo RN 566</span>
          <span class="kpi-value">${res.prazo_maximo_atendimento_dias_uteis} dias úteis</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Resposta RN 623</span>
          <span class="kpi-value">${res.prazo_resposta_rn623_dias_uteis} dias úteis</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Prazo estourado?</span>
          <span class="kpi-value">${res.prazo_atendimento_excedido || res.prazo_resposta_excedido ? "Sim" : "Não"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">STF ADI 7.265</span>
          <span class="kpi-value">${res.criterios_adi7265_atendidos}/5 requisitos</span>
        </div>
      `;
      renderConsumidorResultCard(target, "ANS — Planos de Saúde (RNs 566, 623 e ADI 7.265)", kpisHtml, res);
    } else {
      const { evaluateOnibusAntt } = getDomainEngine("mobilidade_cidadania.js");
      const res = evaluateOnibusAntt(
        appState.paramsBundle,
        {
          cenario: el("antt-cenario").value || "gratuidade_desconto",
          valor_tarifa: el("antt-tarifa").value || "0.00",
          perfil_passageiro: el("antt-perfil").value || "idoso_60_mais",
          idade_anos: Number(el("antt-idade").value || 0),
          renda_referencia_mensal: el("antt-renda").value || "0.00",
          cadunico_ativo: el("antt-cadunico").checked,
          servico_convencional: el("antt-convencional").checked,
          vagas_gratuitas_esgotadas: el("antt-vagas-esgotadas").checked,
          horas_antes_embarque: el("antt-horas-antes").value || "0.0",
          compra_online_ate_7d: el("antt-compra-online-7d").checked,
          horas_atraso: el("antt-horas-atraso").value || "0.0",
          pernoite_necessario: el("antt-pernoite").checked,
          peso_bagageiro_kg: el("antt-peso-bagageiro").value || "0.0",
          peso_porta_embrulhos_kg: el("antt-peso-mao").value || "0.0",
          ocorrencia_bagagem: el("antt-ocorrencia-bagagem").value || "nenhuma",
          valor_bagagem_declarado: el("antt-valor-declarado").value || "0.00",
          equipamento_locomocao_pcd: el("antt-equip-pcd").checked,
        },
        getSelectedRefDate(),
      );
      const atrasoTxt = res.direito_alimentacao
        ? res.direito_hospedagem
          ? "Reac. >1h + Alim. >3h + Pernoite"
          : "Reacomodação >1h + Alim. >3h"
        : res.direito_reacomodacao_ou_reembolso
          ? "Reacomodação ou reembolso (>1h)"
          : "Sem gatilho de atraso";
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Passagem / Desconto</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_passagem_estimado))} (${esc(res.percentual_desconto_aplicavel)}%)</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Reembolso / Multa / Validade</span>
          <span class="kpi-value">${res.pode_cancelar_com_reembolso ? esc(formatBrlStr(res.valor_reembolso_estimado)) : "Sem reembolso (<3h)"} · máx ${esc(res.multa_maxima_pct)}% · ${res.validade_bilhete_meses}m</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Atraso / Assistência TRIP</span>
          <span class="kpi-value">${esc(atrasoTxt)}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Bagagem / Indenização UMRP</span>
          <span class="kpi-value">${res.excesso_bagagem_kg} kg (${esc(formatBrlStr(res.valor_excesso_bagagem))}) · ref ${esc(formatBrlStr(res.valor_indenizacao_referencia))}</span>
        </div>
      `;
      const extraHtml = `
        <div class="rule-row" style="border-left:4px solid var(--blue)">
          <div class="program-head">
            <span class="program-name">Teto ANTT (UMRP) &amp; Juizado Especial Cível (JEC)</span>
            <span class="program-amount">${res.direito_gratuidade_integral ? "Gratuidade 100%" : res.direito_desconto_50_pct ? "Desconto 50%" : "Regra geral"}</span>
          </div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            <strong>Teto indenização bagagem (ANTT):</strong> ${esc(formatBrlStr(res.teto_indenizacao_bagagem_antt))} ·
            <strong>JEC sem advogado (20 SM):</strong> até ${esc(formatBrlStr(res.teto_jec_sem_advogado))} ·
            <strong>Com advogado (40 SM):</strong> até ${esc(formatBrlStr(res.teto_jec_com_advogado))}
          </div>
        </div>
      `;
      renderMobilidadeCidadaniaCard(
        target,
        "ANTT — Ônibus Interestadual (Res. nº 6.033/2023 & Lei nº 11.975/2009)",
        res.status_enquadramento,
        kpisHtml,
        res,
        extraHtml,
      );
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function syncSaudeGroupVisibility(mode) {
  document.querySelectorAll("[data-saude-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.saudeGroup !== mode;
  });
}

export function renderSaudeResultCard(target, title, kpisHtml, res, extraHtml = "") {
  const prazosHtml = res.prazos_legais.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Prazos Legais / Validades</span></div><ul class="program-sublist">${res.prazos_legais.map((p) => `<li><strong>${esc(humanizeCitizenText(p.descricao))}:</strong> ${esc(formatUnitPt(p.prazo_quantidade, p.unidade))}${p.data_limite ? ` · até ${esc(p.data_limite)}` : ""} <span class="mono" style="font-size:0.78rem">(${esc(p.base_legal)})</span></li>`).join("")}</ul></div>`
    : "";
  const criterios = res.criterios_atendidos || res.fundamentos_principais || [];
  const criteriosHtml = criterios.length
    ? `<ul class="program-sublist">${criterios.map((c) => `<li>${esc(humanizeCitizenText(c))}</li>`).join("")}</ul>`
    : "";
  const docs = res.documentos_necessarios || res.documentos_dossie_defensoria || [];
  const docsHtml = docs.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Documentação Orientativa</span></div><ul class="program-sublist">${docs.map((d) => `<li>${esc(humanizeCitizenText(d))}</li>`).join("")}</ul></div>`
    : "";
  const pendenciasHtml = res.pendencias.length
    ? `<ul class="program-sublist">${res.pendencias.map((p) => `<li><strong>Pendência:</strong> ${esc(humanizeCitizenText(p))}</li>`).join("")}</ul>`
    : "";
  const passosHtml = res.passos_praticos.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Roteiro prático no SUS</span></div><ul class="program-sublist">${res.passos_praticos.map((s) => `<li><strong>${s.ordem}. ${esc(humanizeCitizenText(s.canal))}:</strong> ${esc(humanizeCitizenText(s.acao))}${s.url_oficial ? ` <a href="${esc(s.url_oficial)}" target="_blank" rel="noopener noreferrer">Canal oficial</a>` : ""}</li>`).join("")}</ul></div>`
    : "";
  const citacoesHtml = res.citacoes
    .map((c) => `${c.norma} (${c.dispositivo})`)
    .join(" · ");

  target.innerHTML = `
    <div class="sheet-header">
      <h2>${esc(humanizeCitizenText(title))}</h2>
      ${statusBadge(res.status)}
    </div>
    <p style="margin:0 0 12px;color:var(--ink-primary);font-weight:500">${esc(humanizeCitizenText(res.resumo))}</p>
    <div class="kpi-strip">${kpisHtml}</div>
    ${extraHtml}
    ${criteriosHtml}
    ${pendenciasHtml}
    ${prazosHtml}
    ${docsHtml}
    ${passosHtml}
    <div class="program-legal">${esc(citacoesHtml)} · Tabela ${esc(res.versao_parametros)}</div>
    <p style="margin:8px 0 0;font-size:0.78rem;color:var(--ink-muted)">
      ${esc(res.aviso_legal || getDomainEngine("saude.js")?.AVISO_LEGAL_SAUDE || AVISO_LEGAL)}
    </p>
  `;
}

export function renderSaudeResults() {
  const target = el("saude-results");
  if (!target || !appState.saudeBundle || !appState.paramsBundle) return;
  const mode = el("saude-mode") ? el("saude-mode").value : "farmacia_popular";
  syncSaudeGroupVisibility(mode);

  try {
    const { evaluateFarmaciaPopularSaude, evaluateRenameComponente, evaluateFaltaSus } =
      getDomainEngine("saude.js");
    const refDate = getSelectedRefDate();
    if (mode === "farmacia_popular") {
      const res = evaluateFarmaciaPopularSaude(
        appState.saudeBundle,
        appState.paramsBundle,
        {
          tipo_solicitacao: el("saude-fp-tipo").value,
          indicacao_clinica: el("saude-fp-indicacao").value,
          idade: Number(el("saude-fp-idade").value || 0),
          cpf_regular: el("saude-fp-cpf").checked,
          possui_receita_valida: el("saude-fp-receita").checked,
          origem_receita: el("saude-fp-origem").value,
          dias_desde_emissao_receita: Number(el("saude-fp-dias-receita").value || 0),
          pcd_com_laudo: el("saude-fp-pcd").checked,
          retirada_por_terceiro: el("saude-fp-terceiro").checked,
          possui_procuracao_ou_responsavel_legal: el("saude-fp-procuracao").checked,
          pessoa_que_menstrua: el("saude-fp-menstrua").checked,
          cadunico_ativo: el("saude-fp-cadunico").checked,
          renda_familiar_total: el("saude-fp-renda-total").value || "0.00",
          numero_membros_familia: Number(el("saude-fp-membros").value || 1),
          estudante_rede_publica: el("saude-fp-estudante").checked,
          situacao_rua: el("saude-fp-rua").checked,
          possui_autorizacao_meu_sus: el("saude-fp-autorizacao").checked,
          dias_desde_emissao_autorizacao: Number(el("saude-fp-dias-aut").value || 0),
        },
        refDate,
      );
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Gratuidade PFPB</span>
          <span class="kpi-value">${res.gratuidade_percentual}%</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Validade doc.</span>
          <span class="kpi-value">${res.validade_documento_dias} dias</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Doc. no prazo?</span>
          <span class="kpi-value">${res.documento_dentro_validade ? "Sim" : "Não / Pendente"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Elenco gratuito</span>
          <span class="kpi-value">${res.total_itens_gratuitos_programa} itens</span>
        </div>
      `;
      const extraHtml = `
        <div class="rule-row">
          <div class="program-head"><span class="program-name">Exemplos &amp; Quantidade Orientativa</span></div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            <strong>Itens da indicação:</strong> ${esc(res.exemplos_elenco_indicacao)}<br/>
            <strong>Dispensação:</strong> ${esc(res.quantidade_orientativa)}
          </div>
        </div>
      `;
      renderSaudeResultCard(
        target,
        "Farmácia Popular (41 itens) & Dignidade Menstrual",
        kpisHtml,
        res,
        extraHtml,
      );
    } else if (mode === "rename") {
      const res = evaluateRenameComponente(
        appState.saudeBundle,
        {
          componente_suspeito: el("saude-ren-comp").value,
          perfil_doenca: el("saude-ren-perfil").value,
          grupo_ceaf: el("saude-ren-grupo").value,
          consta_na_rename: el("saude-ren-consta").checked,
          possui_registro_anvisa: el("saude-ren-anvisa").checked,
          consta_farmacia_popular: el("saude-ren-pfpb").checked,
          possui_prescricao_dcb: el("saude-ren-dcb").checked,
          possui_lme_preenchido: el("saude-ren-lme").checked,
          dias_desde_emissao_lme: Number(el("saude-ren-dias-lme").value || 0),
          possui_exames_pcdt: el("saude-ren-exames").checked,
          possui_termo_esclarecimento_tcle: el("saude-ren-tcle").checked,
          receita_origem_particular: el("saude-ren-particular").checked,
        },
        refDate,
      );
      const componentMap = {
        cbaf: "Posto de Saúde (UBS)",
        cesaf: "Programa Especial (MS)",
        ceaf: "Farmácia de Alto Custo",
      };
      const componentLabel =
        componentMap[res.componente_roteado] ||
        humanizeCitizenText(res.nome_componente || res.componente_roteado);
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Onde retirar no SUS</span>
          <span class="kpi-value">${esc(componentLabel)}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Exige LME / PCDT</span>
          <span class="kpi-value">${res.exige_lme_pcdt ? "Sim" : "Não"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Validade na Farmácia de Alto Custo</span>
          <span class="kpi-value">${res.vigencia_autorizacao_meses ? `${res.vigencia_autorizacao_meses} meses` : "N/A"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Farmácia Popular?</span>
          <span class="kpi-value">${res.alternativa_farmacia_popular ? "Sim (alternativa)" : "Não"}</span>
        </div>
      `;
      const extraHtml = `
        <div class="rule-row">
          <div class="program-head"><span class="program-name">${esc(humanizeCitizenText(res.nome_componente))}</span></div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            <strong>Financiamento:</strong> ${esc(humanizeCitizenText(res.ente_financiador))}<br/>
            <strong>Dispensação:</strong> ${esc(humanizeCitizenText(res.ente_dispensador))}<br/>
            <strong>Onde retirar:</strong> ${esc(humanizeCitizenText(res.local_retirada))}
          </div>
        </div>
      `;
      renderSaudeResultCard(target, "Onde Retirar Remédio no SUS", kpisHtml, res, extraHtml);
    } else {
      const res = evaluateFaltaSus(
        appState.saudeBundle,
        appState.paramsBundle,
        {
          situacao_medicamento: el("saude-fal-sit").value,
          componente_incorporado: el("saude-fal-comp").value,
          custo_anual_estimado_pmvg: el("saude-fal-custo").value || "0.00",
          medicamento_oncologico: el("saude-fal-onco").checked,
          urgencia_risco_vida_ou_agravamento: el("saude-fal-urgencia").checked,
          possui_negativa_ou_protocolo_administrativo: el("saude-fal-negativa").checked,
          ja_registrou_ouvidoria_136: el("saude-fal-ouv136").checked,
          dias_sem_fornecimento: Number(el("saude-fal-dias").value || 0),
          renda_familiar_mensal: el("saude-fal-renda").value || "0.00",
          ilegalidade_ou_mora_conitec: el("saude-fal-conitec").checked,
          sem_substituto_no_sus: el("saude-fal-sem-subst").checked,
          evidencia_cientifica_alto_nivel: el("saude-fal-evidencia").checked,
          laudo_imprescindibilidade_clinica: el("saude-fal-laudo").checked,
          incapacidade_financeira_paciente: el("saude-fal-incap-fin").checked,
          mora_anvisa_ou_doenca_rara_sem_substituto: el("saude-fal-anvisa-mora").checked,
          registro_agencia_estrangeira_renomada: el("saude-fal-ag-estrang").checked,
        },
        refDate,
      );
      const comp = res.competencia_judicial;
      const justLabel =
        comp.justica_competente === "justica_federal" ? "Justiça Federal (DPU)" : "Justiça Estadual (DPE)";
      const tema6Txt =
        res.requisitos_tema6_total > 0
          ? `${res.requisitos_tema6_cumpridos}/${res.requisitos_tema6_total} requisitos`
          : "N/A (incorporado/T500)";
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Justiça / Defensoria</span>
          <span class="kpi-value">${esc(justLabel)}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Custo anual PMVG</span>
          <span class="kpi-value">${esc(formatBrlStr(res.custo_anual_estimado))} (${esc(res.custo_anual_em_salarios_minimos)} SM)</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Juizado Especial</span>
          <span class="kpi-value">${comp.juizado_especial_cabivel ? "Cabível (<= 60 SM)" : "Vara comum (> 60 SM)"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">STF Tema 6 (SV 61)</span>
          <span class="kpi-value">${esc(tema6Txt)}</span>
        </div>
      `;
      const extraHtml = `
        <div class="rule-row" style="border-left:4px solid var(--blue)">
          <div class="program-head">
            <span class="program-name">Competência Judicial &amp; STF Temas 6 / 500 / 1.234 (SVs 60 e 61)</span>
            <span class="program-amount">Ressarcimento União: ${comp.percentual_ressarcimento_uniao}%</span>
          </div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            ${esc(humanizeCitizenText(comp.orientacao_competencia))}<br/>
            <strong>Polo passivo principal:</strong> ${esc(humanizeCitizenText(comp.ente_polo_passivo_principal))} ·
            <strong>Teto Juizado (60 SM):</strong> ${esc(formatBrlStr(comp.limite_60_sm_brl))} ·
            <strong>Patamar Federal (210 SM):</strong> ${esc(formatBrlStr(comp.limite_210_sm_brl))}
          </div>
        </div>
      `;
      renderSaudeResultCard(
        target,
        "Falta de Medicamento no SUS, Ouvidoria 136 & Defensoria",
        kpisHtml,
        res,
        extraHtml,
      );
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}
