/** Renderizadores de domínio: Moradia (MCMV, Reforma, Inquilinato, Distrato), PRONAF/PAA e Crédito. */

import { getDomainEngine } from "./loaders.js";
import { statusBadge } from "./render-utils.js";
import {
  AVISO_LEGAL,
  appState,
  el,
  esc,
  formatBrlStr,
  getSelectedRefDate,
  renderErrorBox,
} from "./state.js";

export function syncCampoGroupVisibility(mode) {
  document.querySelectorAll("[data-campo-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.campoGroup !== mode;
  });
}

export function renderPronafOnlyResults(target) {
  try {
    const res = getDomainEngine("habitacao_campo_credito.js").evaluatePronaf(
      appState.paramsBundle,
      {
        possui_caf_ativo: el("pr-caf").checked,
        renda_bruta_anual_familiar: el("pr-rbaf").value || "0.00",
        area_modulos_fiscais: el("pr-modulos").value || "1.0",
        mao_de_obra_predominantemente_familiar: el("pr-mao-familiar").checked,
        empregados_permanentes: Number(el("pr-empregados").value || 0),
        percentual_renda_rural: el("pr-perc-rural").value || "100.0",
        producao_alimentos_cesta_basica_ou_organicos: el("pr-alimentos").checked,
        aquisicao_maquinas_pequenas: el("pr-maquinas").checked,
        proponente_mulher: el("pr-mulher").checked,
        proponente_idade: Number(el("pr-idade").value || 35),
        beneficiario_reforma_agraria_ou_credito_fundiario: el("pr-reforma").checked,
        indigena_ou_quilombola: el("pr-indigena").checked,
      },
      getSelectedRefDate(),
    );

    const linesHtml = res.linhas_elegiveis
      .map(
        (l) => `
      <div class="rule-row is-eligible">
        <div class="program-head">
          <span class="program-name">${esc(l.nome)}</span>
          <span class="program-amount">${esc(l.taxa_juros_anual)}% a.a.${l.teto_financiamento ? ` · Teto ${esc(formatBrlStr(l.teto_financiamento))}` : ""}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary)">${esc(l.observacao)}</div>
      </div>`,
      )
      .join("");

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Enquadramento PRONAF</h2>
        ${statusBadge(res.status)}
      </div>
      <p class="program-summary">${esc(res.resumo)}</p>
      ${res.motivos_inelegibilidade.length ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}
      ${res.pendencias.length ? `<ul class="program-sublist">${res.pendencias.map((p) => `<li><strong>Pendência:</strong> ${esc(p)}</li>`).join("")}</ul>` : ""}
      ${linesHtml}
      ${res.proximos_passos.length ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>` : ""}
      <div class="program-legal">${esc(res.base_legal)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

const PAA_MODALIDADE_LABELS = {
  compra_doacao_simultanea: "Compra com Doação Simultânea (CDS)",
  compra_direta: "Compra Direta da Agricultura Familiar (CDAF)",
  formacao_estoques: "Apoio à Formação de Estoques",
  paa_leite: "PAA-Leite",
  compra_institucional: "Compra Institucional",
};

export function renderPaaResults(target) {
  try {
    const res = getDomainEngine("habitacao_campo_credito.js").evaluatePaa(
      appState.paramsBundle,
      {
        modalidade: el("paa-modalidade").value,
        perfil_fornecedor: el("paa-perfil").value,
        numero_orgaos_compradores: Number(el("paa-orgaos").value || 1),
        valor_ja_vendido_ano: el("paa-vendido").value || "0.00",
        possui_caf_ativo: el("paa-caf").checked,
        possui_dap_ativa: el("paa-dap").checked,
        agricultor_familiar_lei_11326: el("paa-lei11326").checked,
        participacao_dupla_cds: el("paa-dupla-cds").checked,
        situacao_emergencial_ou_especial: el("paa-emergencial").checked,
        primeira_operacao_estoques: el("paa-primeira-estoques").checked,
        producao_organica_ou_agroecologica: el("paa-organico").checked,
        mulher_agricultora: el("paa-mulher").checked,
        jovem_rural_18_29: el("paa-jovem").checked,
        povo_indigena_ou_comunidade_tradicional: el("paa-indigena").checked,
        assentado_reforma_agraria: el("paa-assentado").checked,
        cadunico_ativo: el("paa-cadunico").checked,
        fornecimento_cozinha_solidaria: el("paa-cozinha").checked,
      },
      getSelectedRefDate(),
    );

    const modLabel = PAA_MODALIDADE_LABELS[res.modalidade] || res.modalidade;
    const perfilLabel =
      res.perfil_fornecedor === "organizacao_fornecedora"
        ? "Organização fornecedora (cooperativa/associação)"
        : "Unidade familiar individual";
    const motivosHtml = res.motivos.length
      ? `<ul class="program-sublist">${res.motivos.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>`
      : "";
    const pendenciasHtml = res.pendencias.length
      ? `<ul class="program-sublist">${res.pendencias.map((p) => `<li><strong>Pendência:</strong> ${esc(p)}</li>`).join("")}</ul>`
      : "";
    const prioridadesHtml = res.prioridades_selecao.length
      ? `<div class="rule-row">
          <div class="program-head">
            <span class="program-name">Critérios de Prioridade &amp; Bônus</span>
            <span class="program-amount">${esc(res.prioridades_selecao.length)} critério(s)</span>
          </div>
          <ul class="program-sublist">${res.prioridades_selecao.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>
        </div>`
      : "";
    const alertasHtml = res.alerts.length
      ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
      : "";
    const passosHtml = res.proximos_passos.length
      ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li><strong>Próximo passo:</strong> ${esc(p)}</li>`).join("")}</ul>`
      : "";

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Programa de Aquisição de Alimentos — PAA (${esc(res.parameter_version)})</h2>
        ${statusBadge(res.status)}
      </div>
      <div class="kpi-strip">
        <div class="kpi-box">
          <span class="kpi-label">Teto base</span>
          <span class="kpi-value">${esc(formatBrlStr(res.limite_anual_base))}</span>
        </div>
        <div class="kpi-box highlight">
          <span class="kpi-label">Limite aplicável no ano</span>
          <span class="kpi-value">${esc(formatBrlStr(res.limite_anual_aplicavel))}</span>
        </div>
        <div class="kpi-box highlight">
          <span class="kpi-label">Saldo disponível no ano</span>
          <span class="kpi-value">${esc(formatBrlStr(res.saldo_disponivel_ano))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Acréscimo orgânico</span>
          <span class="kpi-value">+${esc(res.acrescimo_organico_max_pct)}%</span>
        </div>
      </div>
      <div class="rule-row ${res.elegivel ? "is-eligible" : "is-ineligible"}">
        <div class="program-head">
          <span class="program-name">${esc(modLabel)}</span>
          <span class="program-amount">${res.excedeu_limite ? "Teto atingido no ano" : "Com saldo disponível"}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
          Perfil: <strong>${esc(perfilLabel)}</strong> ·
          Teto base: <strong>${esc(formatBrlStr(res.limite_anual_base))}</strong> ·
          Teto aplicável: <strong>${esc(formatBrlStr(res.limite_anual_aplicavel))}</strong> ·
          Saldo restante: <strong>${esc(formatBrlStr(res.saldo_disponivel_ano))}</strong>
        </div>
      </div>
      ${motivosHtml}
      ${pendenciasHtml}
      ${prioridadesHtml}
      ${alertasHtml}
      ${passosHtml}
      <div class="program-legal">${Array.isArray(res.legal_basis) ? res.legal_basis.map((b) => esc(b)).join(" · ") : esc(res.legal_basis)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function renderPronafResults() {
  const target = el("pronaf-results");
  if (!target) return;
  const modeEl = el("campo-mode");
  const mode = modeEl ? modeEl.value || "pronaf" : "pronaf";
  syncCampoGroupVisibility(mode);

  if (mode === "paa") {
    renderPaaResults(target);
    return;
  }
  renderPronafOnlyResults(target);
}

const MOVE_COMPATIBLE_PROFILES = {
  aplicativos_taxistas: ["motorista_aplicativo", "taxista", "cooperativa_taxi"],
  entregadores_motoapps: ["entregador_aplicativo", "entregador_clt"],
  caminhoes_onibus: ["caminhoneiro_autonomo", "cooperativado_carga", "empresa_transporte"],
};

const ACREDITA_LINHA_LABELS = {
  ambas: "Primeiro Passo + ProCred 360",
  primeiro_passo: "Acredita no Primeiro Passo",
  procred_360: "ProCred 360",
  pronampe_alternativo: "Pronampe (alternativo)",
  nenhuma: "Sem enquadramento direto",
};

const MOVE_MODALIDADE_LABELS = {
  aplicativos_taxistas: "Move Aplicativos & Taxistas",
  entregadores_motoapps: "Entregadores & Motoapps (2 rodas)",
  caminhoes_onibus: "Caminhões, Ônibus & Implementos (BNDES)",
};

const MOVE_PERFIL_LABELS = {
  motorista_aplicativo: "Motorista de aplicativo",
  taxista: "Taxista autônomo",
  cooperativa_taxi: "Cooperativa de táxi",
  entregador_aplicativo: "Entregador de aplicativo / motoapp",
  entregador_clt: "Entregador / motofretista CLT",
  caminhoneiro_autonomo: "Caminhoneiro autônomo",
  cooperativado_carga: "Cooperativado(a) de carga",
  empresa_transporte: "Empresa transportadora (PJ)",
};

export function syncCreditoGroupVisibility(mode) {
  document.querySelectorAll("[data-credito-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.creditoGroup !== mode;
  });
}

export function syncMovePerfilCompatibility() {
  const modEl = el("move-modalidade");
  const perfilEl = el("move-perfil");
  if (!modEl || !perfilEl) return "motorista_aplicativo";

  const compat =
    MOVE_COMPATIBLE_PROFILES[modEl.value] || MOVE_COMPATIBLE_PROFILES.aplicativos_taxistas;
  Array.from(perfilEl.options).forEach((opt) => {
    opt.disabled = !compat.includes(opt.value);
  });
  if (!compat.includes(perfilEl.value)) {
    perfilEl.value = compat[0];
  }
  return perfilEl.value;
}

export function renderCreditoResults() {
  const target = el("credito-results");
  const modeEl = el("credito-mode");
  if (!target || !modeEl) return;

  const mode = modeEl.value || "acredita";
  syncCreditoGroupVisibility(mode);

  try {
    if (mode === "acredita") {
      const selicRaw = (el("acr-selic").value || "").trim();
      const res = getDomainEngine("habitacao_campo_credito.js").evaluateAcredita(
        appState.paramsBundle,
        {
          perfil_empreendedor: el("acr-perfil").value,
          idade: Number(el("acr-idade").value || 0),
          faturamento_bruto_anual_anterior: el("acr-faturamento").value || "0.00",
          taxa_selic_referencia_aa_pct: selicRaw === "" ? null : selicRaw,
          cadunico_ativo: el("acr-cadunico").checked,
          cadunico_atualizado_24m: el("acr-cadunico-24m").checked,
          beneficiario_bolsa_familia: el("acr-bolsa-familia").checked,
          empresa_liderada_por_mulher: el("acr-mulher-lider").checked,
          mulher_empreendedora: el("acr-mulher-emp").checked,
          agricultor_familiar_ou_tradicional: el("acr-rural-trad").checked,
          pessoa_com_deficiencia: el("acr-pcd").checked,
          cnpj_regular_e_declaracao_entregue: el("acr-cnpj-reg").checked,
        },
        getSelectedRefDate(),
      );

      const overallStatus =
        res.primeiro_passo_status === "eligible" || res.procred360_status === "eligible"
          ? "eligible"
          : res.primeiro_passo_status !== "ineligible"
            ? res.primeiro_passo_status
            : res.procred360_status;

      const ppRange =
        res.primeiro_passo_valor_max !== "0.00"
          ? `${formatBrlStr(res.primeiro_passo_valor_min)} – ${formatBrlStr(res.primeiro_passo_valor_max)}`
          : res.primeiro_passo_status === "eligible_pending_documentation"
            ? "Qualificação (16–17a)"
            : "—";

      const jurosProcred =
        res.procred360_taxa_max_estimada_aa_pct !== null
          ? `${res.procred360_taxa_max_estimada_aa_pct}% a.a.`
          : res.procred360_taxa_juros_formula;

      const prioridadesHtml = res.prioridades.length
        ? `<div class="rule-row">
            <div class="program-head">
              <span class="program-name">Critérios de Prioridade Social</span>
              <span class="program-amount">${esc(res.prioridades.length)} prioridade(s)</span>
            </div>
            <ul class="program-sublist">${res.prioridades.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>
          </div>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      const passosHtml = res.proximos_passos.length
        ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li><strong>Próximo passo:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>Programa Acredita (${esc(res.parameter_version)})</h2>
          ${statusBadge(overallStatus)}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box">
            <span class="kpi-label">Linha recomendada</span>
            <span class="kpi-value" style="font-size:0.95rem">${esc(ACREDITA_LINHA_LABELS[res.linha_recomendada] || res.linha_recomendada)}</span>
          </div>
          <div class="kpi-box highlight">
            <span class="kpi-label">1º Passo (FGO ${esc(res.primeiro_passo_garantia_fgo_max_pct)}%)</span>
            <span class="kpi-value">${esc(ppRange)}</span>
          </div>
          <div class="kpi-box highlight">
            <span class="kpi-label">ProCred 360 (${esc(res.procred360_percentual_faturamento_pct)}%)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.procred360_limite_credito_estimado))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Juros máx. ProCred</span>
            <span class="kpi-value" style="font-size:0.95rem">${esc(jurosProcred)}</span>
          </div>
        </div>
        <div class="rule-row ${res.primeiro_passo_status === "eligible" ? "is-eligible" : res.primeiro_passo_status === "ineligible" ? "is-ineligible" : ""}">
          <div class="program-head">
            <span class="program-name">Eixo 1 — Acredita no Primeiro Passo (CadÚnico)</span>
            ${statusBadge(res.primeiro_passo_status)}
          </div>
          <ul class="program-sublist">${res.primeiro_passo_motivos.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>
        </div>
        <div class="rule-row ${res.procred360_status === "eligible" ? "is-eligible" : res.procred360_status === "ineligible" ? "is-ineligible" : ""}">
          <div class="program-head">
            <span class="program-name">Eixo 2 — ProCred 360 (MEI / Microempresa)</span>
            ${statusBadge(res.procred360_status)}
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);margin-bottom:6px">
            Prazo máximo: <strong>${esc(res.procred360_prazo_max_meses)} meses</strong> ·
            Carência máxima: <strong>${esc(res.procred360_carencia_max_meses)} meses</strong> ·
            Taxa: <strong>${esc(res.procred360_taxa_juros_formula)}</strong>
          </div>
          <ul class="program-sublist">${res.procred360_motivos.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>
        </div>
        ${prioridadesHtml}
        <div class="rule-row">
          <div class="program-head">
            <span class="program-name">Aviso Obrigatório de Análise Bancária</span>
          </div>
          <p class="program-summary" style="margin:0">${esc(res.aviso_analise_bancaria)}</p>
        </div>
        ${alertasHtml}
        ${passosHtml}
        <div class="program-legal">${Array.isArray(res.legal_basis) ? res.legal_basis.map((b) => esc(b)).join(" · ") : esc(res.legal_basis)}</div>
      `;
    } else {
      const validPerfil = syncMovePerfilCompatibility();
      const res = getDomainEngine("habitacao_campo_credito.js").evaluateMoveBrasil(
        appState.paramsBundle,
        {
          modalidade: el("move-modalidade").value,
          perfil: validPerfil,
          meses_atividade_mesma_plataforma_ou_empresa: Number(el("move-meses").value || 0),
          corridas_ou_entregas_periodo: Number(el("move-viagens").value || 0),
          valor_veiculo: el("move-valor").value || "0.00",
          mulher_condutora: el("move-mulher").checked,
          conta_gov_br_ativa: el("move-govbr").checked,
          plataforma_credenciada_mdic: el("move-plataforma").checked,
          rntrc_ou_licenca_regular: el("move-licenca").checked,
          cnh_compativel: el("move-cnh").checked,
          veiculo_novo: el("move-novo").checked,
          veiculo_nacional_ou_lista_mdic: el("move-lista-mdic").checked,
          propulsao_sustentavel_ou_elegivel: el("move-propulsao").checked,
          bicicleta_eletrica_ate_1000w: el("move-bike").checked,
        },
        getSelectedRefDate(),
      );

      const tetoTexto =
        res.teto_financiamento_referencia !== null
          ? formatBrlStr(res.teto_financiamento_referencia)
          : "Lista oficial MDIC";
      const taxaTexto =
        res.taxa_juros_max_am_pct !== null
          ? `${res.taxa_juros_max_aa_pct}% a.a. (${res.taxa_juros_max_am_pct}% a.m.)`
          : `${res.taxa_juros_max_aa_pct}% a.a. (ref.)`;
      const garantiaTexto =
        res.garantia_cobertura_op_pct !== null
          ? `${res.garantia_fundo_nome} (${res.garantia_cobertura_op_pct}%)`
          : res.garantia_fundo_nome;

      const motivosHtml = res.motivos_inelegibilidade.length
        ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Restrição:</strong> ${esc(m)}</li>`).join("")}</ul>`
        : "";
      const pendenciasHtml = res.pendencias.length
        ? `<ul class="program-sublist">${res.pendencias.map((p) => `<li><strong>Pendência:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";
      const checklistHtml = res.checklist_documentos.length
        ? `<div class="rule-row">
            <div class="program-head">
              <span class="program-name">Checklist de Documentos &amp; Requisitos</span>
              <span class="program-amount">gov.br: até ${esc(res.prazo_resposta_govbr_dias_uteis)} dias úteis</span>
            </div>
            <ul class="program-sublist">${res.checklist_documentos.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>
          </div>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      const passosHtml = res.proximos_passos.length
        ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li><strong>Próximo passo:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>${esc(MOVE_MODALIDADE_LABELS[res.modalidade] || res.modalidade)} (${esc(res.parameter_version)})</h2>
          ${statusBadge(res.status)}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">Teto de referência</span>
            <span class="kpi-value">${esc(tetoTexto)}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Prazo / Carência</span>
            <span class="kpi-value" style="font-size:0.95rem">${esc(res.prazo_max_meses)}m (${esc(res.carencia_max_meses)}m carência)</span>
          </div>
          <div class="kpi-box highlight">
            <span class="kpi-label">Juros máximo</span>
            <span class="kpi-value" style="font-size:0.95rem">${esc(taxaTexto)}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Garantia</span>
            <span class="kpi-value" style="font-size:0.9rem">${esc(garantiaTexto)}</span>
          </div>
        </div>
        <div class="rule-row ${res.elegivel_habilitacao ? "is-eligible" : "is-ineligible"}">
          <div class="program-head">
            <span class="program-name">Habilitação Move Brasil — ${esc(MOVE_PERFIL_LABELS[res.perfil] || res.perfil)}</span>
            <span class="program-amount">${res.elegivel_habilitacao ? "Apto(a) à solicitação no gov.br" : "Verificar restrições/pendências"}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary)">
            Resposta oficial de elegibilidade no gov.br: <strong>até ${esc(res.prazo_resposta_govbr_dias_uteis)} dias úteis</strong>.
          </div>
        </div>
        ${motivosHtml}
        ${pendenciasHtml}
        ${checklistHtml}
        <div class="rule-row">
          <div class="program-head">
            <span class="program-name">Aviso Obrigatório de Análise Bancária</span>
          </div>
          <p class="program-summary" style="margin:0">${esc(res.aviso_analise_bancaria)}</p>
        </div>
        ${alertasHtml}
        ${passosHtml}
        <div class="program-legal">${Array.isArray(res.legal_basis) ? res.legal_basis.map((b) => esc(b)).join(" · ") : esc(res.legal_basis)}</div>
      `;
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function syncMoradiaGroupVisibility(mode) {
  document.querySelectorAll("[data-moradia-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.moradiaGroup !== mode;
  });
}

export function renderReformaCasaBrasilResults(target) {
  try {
    const res = getDomainEngine("habitacao_campo_credito.js").evaluateReformaCasaBrasil(
      appState.paramsBundle,
      {
        renda_familiar_bruta_mensal: el("rcb-renda").value || "0.00",
        valor_credito_solicitado: el("rcb-credito").value || "0.00",
        prazo_meses: Number(el("rcb-prazo").value || 60),
        idade_anos: Number(el("rcb-idade").value || 38),
        sistema_amortizacao: el("rcb-amortizacao").value,
        quantidade_servicos_selecionados: Number(el("rcb-servicos").value || 2),
        canal_solicitacao: el("rcb-canal").value,
        area_urbana: el("rcb-urbana").checked,
        imovel_residencial_ou_misto_residencia_propria: el("rcb-residencia").checked,
        imovel_alugado_para_terceiros: el("rcb-alugado-terceiros").checked,
        area_risco_app_ou_embargada: el("rcb-risco").checked,
        possui_matricula_registro: el("rcb-matricula").checked,
        imovel_alugado_pelo_proponente: el("rcb-inquilino").checked,
        contrato_ativo_reforma_mesmo_cpf: el("rcb-contrato-ativo").checked,
        composicao_renda_familiar: el("rcb-composicao").checked,
        possui_conta_gov_br: el("rcb-govbr").checked,
      },
      getSelectedRefDate(),
    );

    const taxaTexto =
      res.taxa_mensal_pct !== null
        ? `${res.taxa_mensal_pct}% a.m. (~${res.taxa_anual_equivalente_pct}% a.a.)`
        : "Não se aplica";
    const parcRefTexto =
      res.parcela_referencia_sistema !== null
        ? formatBrlStr(res.parcela_referencia_sistema)
        : "Fora da faixa";
    const priceTexto =
      res.parcela_price_estimada !== null ? formatBrlStr(res.parcela_price_estimada) : "—";
    const sacTexto =
      res.primeira_parcela_sac_estimada !== null
        ? formatBrlStr(res.primeira_parcela_sac_estimada)
        : "—";
    const credMaxRendaTexto =
      res.valor_credito_max_pela_renda !== null
        ? formatBrlStr(res.valor_credito_max_pela_renda)
        : "—";

    const motivosHtml = res.motivos_inelegibilidade.length
      ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Impedimento:</strong> ${esc(m)}</li>`).join("")}</ul>`
      : "";
    const pendenciasHtml = res.pendencias.length
      ? `<ul class="program-sublist">${res.pendencias.map((p) => `<li><strong>Pendência / Orientação:</strong> ${esc(p)}</li>`).join("")}</ul>`
      : "";
    const alertasHtml = res.alerts.length
      ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
      : "";
    const passosHtml = res.proximos_passos.length
      ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li><strong>Próximo passo:</strong> ${esc(p)}</li>`).join("")}</ul>`
      : "";

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Reforma Casa Brasil (${esc(res.parameter_version)})</h2>
        ${statusBadge(res.status)}
      </div>
      <div class="kpi-grid">
        <div class="kpi-box">
          <span class="kpi-label">Parcela (${esc(res.sistema_amortizacao.toUpperCase())} / ${esc(res.prazo_meses)}m)</span>
          <span class="kpi-value">${esc(parcRefTexto)}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Taxa de Juros</span>
          <span class="kpi-value">${esc(taxaTexto)}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Margem 25% da Renda</span>
          <span class="kpi-value">${esc(formatBrlStr(res.comprometimento_max_mensal))}</span>
        </div>
      </div>
      <div class="rule-row ${res.elegivel_programa ? "is-eligible" : "is-ineligible"}">
        <div class="program-head">
          <span class="program-name">${esc(res.faixa_descricao)}</span>
          <span class="program-amount">${res.elegivel_fghab ? "FGHab elegível" : "Sem FGHab"}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
          <strong>Parcela Price:</strong> ${esc(priceTexto)} ·
          <strong>1ª Parcela SAC:</strong> ${esc(sacTexto)} ·
          <strong>Crédito máx. pela renda (25%):</strong> ${esc(credMaxRendaTexto)}<br />
          <strong>Liberação 90% inicial / 10% após fotos (${esc(res.prazo_execucao_obra_dias)} dias):</strong>
          ${esc(formatBrlStr(res.liberacao_inicial_estimada))} + ${esc(formatBrlStr(res.liberacao_final_estimada))}<br />
          <strong>Idade + prazo:</strong> ${esc(res.soma_idade_mais_prazo_anos)} / ${esc(res.idade_mais_prazo_max_anos)} anos ·
          <strong>Canal recomendado:</strong> ${res.canal_recomendado === "agencia_caixa" ? "Agência Caixa" : "App Caixa Tem / Web"} ·
          <strong>FGTS:</strong> Não amortiza parcelas
        </div>
      </div>
      <div class="rule-row">
        <div class="program-head">
          <span class="program-name">Análise Bancária &amp; Inspeção Fotográfica</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary)">${esc(res.aviso_analise_bancaria)}</div>
      </div>
      ${motivosHtml}
      ${pendenciasHtml}
      ${alertasHtml}
      ${passosHtml}
      <div class="program-legal">${esc(res.legal_basis)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function renderInquilinatoResults(target) {
  try {
    const { evaluateInquilinato } = getDomainEngine("contratos_trabalho.js");
    const res = evaluateInquilinato(
      appState.paramsBundle,
      {
        cenario: el("inq-cenario").value,
        valor_aluguel: el("inq-aluguel").value || "0.00",
        prazo_contrato_meses: Number(el("inq-prazo").value || 30),
        meses_cumpridos: Number(el("inq-cumpridos").value || 0),
        multa_contratual_alugueis: el("inq-multa-alugueis").value || "0.00",
        contrato_prazo_indeterminado: el("inq-indeterminado").checked,
        transferencia_empregador_com_aviso_30d: el("inq-transferencia").checked,
        numero_garantias_exigidas: Number(el("inq-num-garantias").value || 1),
        caucao_dinheiro_meses: el("inq-caucao-meses").value || "0.00",
        tipo_despesa: el("inq-tipo-despesa").value,
        valor_despesa_questionada: el("inq-valor-despesa").value || "0.00",
      },
      getSelectedRefDate(),
    );

    const alertasHtml = res.alertas.length
      ? `<ul class="program-sublist">${res.alertas.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
      : "";
    const statusCls =
      res.status === "alerta_irregularidade" ? "is-ineligible" : "is-eligible";

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Lei do Inquilinato (Lei nº 8.245/1991 · ${esc(res.parameter_version)})</h2>
        ${statusBadge(res.status)}
      </div>
      <div class="kpi-strip">
        <div class="kpi-box highlight">
          <span class="kpi-label">Multa proporcional</span>
          <span class="kpi-value">${esc(formatBrlStr(res.multa_proporcional_devida))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Teto caução (3x)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.teto_caucao_dinheiro))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Excesso na caução</span>
          <span class="kpi-value">${esc(formatBrlStr(res.excesso_caucao_dinheiro))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Responsável despesa</span>
          <span class="kpi-value">${esc(res.responsavel_despesa.toUpperCase())}</span>
        </div>
      </div>
      <p class="program-summary">${esc(res.resumo)}</p>
      <div class="rule-row ${statusCls}">
        <div class="program-head">
          <span class="program-name">Parâmetros da Locação &amp; Competência JEC</span>
          <span class="program-amount">Meses restantes: ${esc(res.meses_restantes)}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
          <strong>Multa integral contratual:</strong> ${esc(formatBrlStr(res.multa_integral_contrato))} ·
          <strong>Isenção art. 4º/6º:</strong> ${res.isento_multa_lei_8245 ? "Sim" : "Não"}<br />
          <strong>Caução informada:</strong> ${esc(formatBrlStr(res.caucao_cobrada))} ·
          <strong>Garantia irregular (art. 37/38):</strong> ${res.garantia_irregular ? "Sim" : "Não"} ·
          <strong>Denúncia vazia (art. 46/47):</strong> ${res.denuncia_vazia_permitida ? "Permitida" : "Restrita"}<br />
          <strong>Juizado Especial Cível:</strong>
          ${res.cabe_jec_sem_advogado ? "Cabe sem advogado" : res.cabe_jec_com_advogado ? "Cabe com advogado" : "Vara Cível"}
          (tetos ${esc(formatBrlStr(res.teto_jec_sem_advogado))} / ${esc(formatBrlStr(res.teto_jec_com_advogado))})
        </div>
      </div>
      ${alertasHtml}
      <div class="program-legal">${esc(res.aviso_legal || domainEngineCache.get("contratos_trabalho.js")?.AVISO_LEGAL_IMOBILIARIO || AVISO_LEGAL)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function renderDistratoResults(target) {
  try {
    const { evaluateDistratoImovel } = getDomainEngine("contratos_trabalho.js");
    const res = evaluateDistratoImovel(
      appState.paramsBundle,
      {
        tipo_empreendimento: el("dist-tipo").value,
        motivo_rescisao: el("dist-motivo").value,
        valor_total_contrato: el("dist-valor-total").value || "0.00",
        valor_efetivamente_pago: el("dist-valor-pago").value || "0.00",
        comissao_corretagem_destacada: el("dist-corretagem").value || "0.00",
        percentual_multa_contratual: el("dist-pct-multa").value || "0.00",
        dias_atraso_obra: Number(el("dist-dias-atraso").value || 0),
        opcao_comprador_atraso: el("dist-opcao-atraso").value,
        houve_entrega_chaves_fruicao: el("dist-houve-fruicao").checked,
        meses_fruicao: Number(el("dist-meses-fruicao").value || 0),
        unidade_revendida: el("dist-unidade-revendida").checked,
      },
      getSelectedRefDate(),
    );

    const alertasHtml = res.alertas.length
      ? `<ul class="program-sublist">${res.alertas.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
      : "";
    const statusCls =
      res.status === "alerta_abusividade" ? "is-ineligible" : "is-eligible";

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Distrato de Imóvel / Lote (Lei nº 13.786/2018 · ${esc(res.parameter_version)})</h2>
        ${statusBadge(res.status)}
      </div>
      <div class="kpi-strip">
        <div class="kpi-box highlight">
          <span class="kpi-label">Valor a restituir</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_a_restituir_estimado))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Retenção total est.</span>
          <span class="kpi-value">${esc(formatBrlStr(res.total_retido_estimado))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Teto legal da multa</span>
          <span class="kpi-value">${esc(res.teto_retencao_legal_pct)}%</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Indenização atraso</span>
          <span class="kpi-value">${esc(formatBrlStr(res.indenizacao_atraso_estimada))}</span>
        </div>
      </div>
      <p class="program-summary">${esc(res.resumo)}</p>
      <div class="rule-row ${statusCls}">
        <div class="program-head">
          <span class="program-name">Detalhamento das Retenções &amp; Prazos</span>
          <span class="program-amount">${res.multa_contratual_excede_teto ? "Multa contratual abusiva" : "Dentro do teto"}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
          <strong>Multa retida (limitada ao teto):</strong> ${esc(formatBrlStr(res.multa_retida_teto_legal))} ·
          <strong>Corretagem destacada:</strong> ${esc(formatBrlStr(res.corretagem_descontada))} ·
          <strong>Fruição estimada:</strong> ${esc(formatBrlStr(res.taxa_fruicao_estimada))}<br />
          <strong>Dias além da tolerância de 180d:</strong> ${esc(res.dias_atraso_alem_tolerancia)} dia(s)<br />
          <strong>Prazo de devolução:</strong> ${esc(res.prazo_devolucao_descricao)}
        </div>
      </div>
      ${alertasHtml}
      <div class="program-legal">${esc(res.aviso_legal || domainEngineCache.get("contratos_trabalho.js")?.AVISO_LEGAL_IMOBILIARIO || AVISO_LEGAL)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function renderMcmvResults() {
  const target = el("mcmv-results");
  if (!target) return;

  const modeEl = el("moradia-mode");
  const mode = modeEl ? modeEl.value || "mcmv" : "mcmv";
  syncMoradiaGroupVisibility(mode);
  if (mode === "reforma") {
    renderReformaCasaBrasilResults(target);
    return;
  }
  if (mode === "inquilinato") {
    renderInquilinatoResults(target);
    return;
  }
  if (mode === "distrato") {
    renderDistratoResults(target);
    return;
  }

  const area = el("mcmv-area").value;
  const rendaLabel = el("mcmv-renda-label");
  if (rendaLabel) {
    rendaLabel.textContent =
      area === "rural"
        ? "Renda familiar bruta anual (R$)"
        : "Renda familiar bruta mensal (R$)";
  }

  try {
    const rendaVal = el("mcmv-renda").value || "0.00";
    const inputPayload = {
      area,
      regiao: el("mcmv-regiao").value,
      renda_familiar_bruta_mensal: area === "urbana" ? rendaVal : "0.00",
      renda_familiar_bruta_anual: area === "rural" ? rendaVal : null,
      valor_beneficios_excluidos_mensal: el("mcmv-excluidos").value || "0.00",
      valor_imovel: el("mcmv-imovel").value || "220000.00",
      valor_entrada_e_fgts: el("mcmv-entrada").value || "0.00",
      prazo_meses: Number(el("mcmv-prazo").value || 360),
      primeiro_imovel: el("mcmv-primeiro-imovel").checked,
      cotista_fgts_36_meses: el("mcmv-cotista").checked,
      possui_bolsa_familia_ou_bpc: el("mcmv-bf-bpc").checked,
    };

    const res = getDomainEngine("habitacao_campo_credito.js").evaluateMcmv(appState.paramsBundle, inputPayload, getSelectedRefDate());
    const taxaText =
      res.taxa_juros_anual_min === null
        ? "—"
        : res.taxa_juros_anual_min === res.taxa_juros_anual_max
          ? `${res.taxa_juros_anual_min}% a.a.`
          : `${res.taxa_juros_anual_min}%–${res.taxa_juros_anual_max}% a.a.`;

    const alertasHtml = res.alertas.length
      ? `<ul class="program-sublist">${res.alertas.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
      : "";
    const motivosHtml = res.motivos_inelegibilidade.length
      ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Restrição:</strong> ${esc(m)}</li>`).join("")}</ul>`
      : "";
    const passosHtml = res.proximos_passos.length
      ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>`
      : "";

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Simulação MCMV</h2>
        ${statusBadge(res.status)}
      </div>
      <div class="kpi-strip">
        <div class="kpi-box">
          <span class="kpi-label">Faixa</span>
          <span class="kpi-value" style="font-size:0.95rem">${esc(res.faixa_descricao.split("(")[0].trim())}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Taxa nominal</span>
          <span class="kpi-value">${esc(taxaText)}</span>
        </div>
        <div class="kpi-box highlight">
          <span class="kpi-label">${res.isencao_parcelas_faixa_1_subsidiada ? "Parcela (Subsidiada)" : "Parcela Price"}</span>
          <span class="kpi-value">${res.parcela_price !== null ? esc(formatBrlStr(res.parcela_price)) : "—"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Subsídio máx. região</span>
          <span class="kpi-value">${esc(formatBrlStr(res.subsidio_maximo_regiao))}</span>
        </div>
      </div>
      <p class="program-summary">${esc(res.resumo)}</p>
      <div class="rule-row">
        <div class="program-head">
          <span class="program-name">Detalhes do Financiamento</span>
          <span class="program-amount">Base financiada: ${esc(formatBrlStr(res.valor_financiado_base))}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
          Renda considerada: <strong>${esc(formatBrlStr(res.renda_considerada_mensal))}/mês</strong>
          (${esc(formatBrlStr(res.renda_considerada_anual))}/ano) ·
          Teto do imóvel: <strong>${res.teto_imovel_max ? esc(formatBrlStr(res.teto_imovel_max)) : "—"}</strong><br />
          1ª parcela SAC: <strong>${res.primeira_parcela_sac !== null ? esc(formatBrlStr(res.primeira_parcela_sac)) : "—"}</strong> ·
          Parcela Price (${esc(res.prazo_meses)}x): <strong>${res.parcela_price !== null ? esc(formatBrlStr(res.parcela_price)) : "—"}</strong> ·
          Limite 30% renda: <strong>${esc(formatBrlStr(res.parcela_maxima_renda_30))}/mês</strong>
        </div>
      </div>
      ${motivosHtml}
      ${alertasHtml}
      ${passosHtml}
      <div class="program-legal">${esc(res.base_legal)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}
