/** Renderizadores de domínio: Trabalho CLT, IRPF, Seguro-Desemprego, Abono, INSS, FGTS e MEI/PJ. */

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

export function renderSeguroResults() {
  const target = el("seguro-results");
  if (!target) return;
  try {
    const res = getDomainEngine("trabalho_inss.js").evaluateSeguroDesemprego(
      appState.paramsBundle,
      {
        modalidade: el("sd-modalidade").value,
        dispensa_sem_justa_causa: el("sd-sem-justa-causa").checked,
        media_ultimos_3_salarios: el("sd-media").value || "0.00",
        meses_trabalhados_janela: Number(el("sd-meses").value || 0),
        numero_solicitacao: Number(el("sd-solicitacao").value || 1),
        possui_outra_renda_propria_suficiente: el("sd-outra-renda").checked,
        recebe_beneficio_continuado_inss: el("sd-beneficio-inss").checked,
      },
      getSelectedRefDate(),
    );

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Resultado Seguro-Desemprego</h2>
        ${statusBadge(res.status)}
      </div>
      <div class="kpi-strip">
        <div class="kpi-box highlight">
          <span class="kpi-label">Valor da parcela</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_parcela))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Parcelas</span>
          <span class="kpi-value">${res.quantidade_parcelas}x</span>
        </div>
        <div class="kpi-box highlight">
          <span class="kpi-label">Total estimado</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_total_estimado))}</span>
        </div>
      </div>
      <p class="program-summary">${esc(res.resumo)}</p>
      <div class="program-legal">Faixa aplicada: <code>${esc(res.faixa_aplicada)}</code></div>
      ${res.motivos_inelegibilidade.length ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}
      ${res.proximos_passos.length ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>` : ""}
      <div class="program-legal">${esc(res.base_legal)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function renderAbonoResults() {
  const target = el("abono-results");
  if (!target) return;
  try {
    const res = getDomainEngine("trabalho_inss.js").evaluateAbonoSalarial(
      appState.paramsBundle,
      {
        anos_cadastro_pis_pasep: Number(el("ab-anos-pis").value || 0),
        meses_trabalhados_ano_base: Number(el("ab-meses").value || 0),
        dias_trabalhados_ano_base: Number(el("ab-dias").value || 0),
        remuneracao_media_mensal_ano_base: el("ab-remuneracao").value || "0.00",
        empregador_pessoa_juridica_contribuinte: el("ab-emp-pj").checked,
        informado_rais_esocial: el("ab-rais").checked,
      },
      getSelectedRefDate(),
    );

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Resultado Abono PIS/PASEP</h2>
        ${statusBadge(res.status)}
      </div>
      <div class="kpi-strip">
        <div class="kpi-box highlight">
          <span class="kpi-label">Valor estimado</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_abono))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Limite salarial</span>
          <span class="kpi-value">${esc(formatBrlStr(res.limite_remuneracao_mensal))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Ano-base</span>
          <span class="kpi-value">${res.ano_base_referencia}</span>
        </div>
      </div>
      <p class="program-summary">${esc(res.resumo)}</p>
      ${res.motivos_inelegibilidade.length ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}
      ${res.pendencias.length ? `<ul class="program-sublist">${res.pendencias.map((p) => `<li><strong>Pendência:</strong> ${esc(p)}</li>`).join("")}</ul>` : ""}
      ${res.proximos_passos.length ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>` : ""}
      <div class="program-legal">${esc(res.base_legal)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function syncInssGroupVisibility(mode) {
  document.querySelectorAll("[data-inss-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.inssGroup !== mode;
  });
}

export function renderInssResults() {
  const target = el("inss-results");
  if (!target) return;
  const modeEl = el("inss-mode");
  const mode = modeEl ? modeEl.value || "aposentadoria" : "aposentadoria";
  syncInssGroupVisibility(mode);

  try {
    if (mode === "aposentadoria") {
      const t19 = el("inss-tempo-2019").value.trim();
      const mediaRaw = el("inss-media").value.trim();
      const res = getDomainEngine("trabalho_inss.js").evaluateInssRetirement(
        appState.paramsBundle,
        {
          sexo: el("inss-sexo").value,
          idade_anos: Number(el("inss-idade-anos").value || 0),
          idade_meses_adicionais: Number(el("inss-idade-meses").value || 0),
          tempo_contribuicao_anos: el("inss-tempo").value || "0.0",
          carencia_meses: Number(el("inss-carencia").value || 0),
          filiado_antes_reforma_2019: el("inss-pre-reforma").checked,
          tempo_contribuicao_ate_2019_11_anos: t19 === "" ? null : t19,
          professor_educacao_basica: el("inss-prof").checked,
          trabalhador_rural_segurado_especial: el("inss-rural").checked,
          media_salarial_desde_1994: mediaRaw === "" ? null : mediaRaw,
        },
        getSelectedRefDate(),
      );

      const rulesHtml = res.regras
        .map(
          (r) => `
      <div class="rule-row ${r.elegivel ? "is-eligible" : ""}">
        <div class="program-head">
          <span class="program-name">${esc(r.nome)}</span>
          <div class="program-meta-right">
            ${r.rmi_estimada !== null ? `<span class="program-amount">${esc(formatBrlStr(r.rmi_estimada))}/mês</span>` : ""}
            ${statusBadge(r.elegivel ? "eligible" : "ineligible")}
          </div>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary)">${esc(r.observacao)}</div>
        ${
          r.requisitos_faltantes.length
            ? `<ul class="program-sublist">${r.requisitos_faltantes.map((req) => `<li>Falta: ${esc(req)}</li>`).join("")}</ul>`
            : ""
        }
      </div>`,
        )
        .join("");

      target.innerHTML = `
      <div class="sheet-header">
        <h2>Análise das 6 Regras do INSS</h2>
        <span class="mono" style="font-size:0.82rem;color:var(--ink-secondary)">Pontos: ${esc(res.pontos_atuais)}</span>
      </div>
      <div class="kpi-strip">
        <div class="kpi-box">
          <span class="kpi-label">Pontuação atual</span>
          <span class="kpi-value">${esc(res.pontos_atuais)}</span>
        </div>
        <div class="kpi-box highlight">
          <span class="kpi-label">Melhor RMI estimada</span>
          <span class="kpi-value">${res.melhor_rmi_estimada ? esc(formatBrlStr(res.melhor_rmi_estimada)) : "—"}</span>
        </div>
      </div>
      <p class="program-summary">${esc(res.resumo)}</p>
      ${rulesHtml}
      <div class="program-legal">${esc(res.base_legal)}</div>
    `;
    } else if (mode === "incapacidade") {
      const m12Raw = (el("inc-media-12").value || "").trim();
      const res = getDomainEngine("trabalho_inss.js").evaluateIncapacidadeTemporaria(
        appState.paramsBundle,
        {
          categoria_segurado: el("inc-categoria").value,
          media_salarios_contribuicao: el("inc-media").value || "0.00",
          media_ultimos_12_salarios: m12Raw === "" ? null : m12Raw,
          contribuicoes_carencia_meses: Number(el("inc-carencia").value || 0),
          dias_afastamento: Number(el("inc-dias").value || 30),
          mantem_qualidade_segurado: el("inc-qualidade").checked,
          acidente_ou_doenca_grave_isenta_carencia: el("inc-acidente").checked,
        },
        getSelectedRefDate(),
      );
      const motivosHtml = res.motivos_inelegibilidade.length
        ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Restrição:</strong> ${esc(m)}</li>`).join("")}</ul>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      target.innerHTML = `
        <div class="sheet-header">
          <h2>Auxílio por Incapacidade Temporária</h2>
          ${statusBadge(res.elegivel ? "eligible" : "ineligible")}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">RMI mensal</span>
            <span class="kpi-value">${esc(formatBrlStr(res.rmi_mensal))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Estimativa INSS (${esc(res.dias_pagos_inss)}d)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.valor_estimado_inss_periodo))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">91% do Salário Benef.</span>
            <span class="kpi-value">${esc(formatBrlStr(res.rmi_91_porcento))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Carência exigida</span>
            <span class="kpi-value">${res.carencia_exigida_meses}m</span>
          </div>
        </div>
        <div class="rule-row ${res.elegivel ? "is-eligible" : ""}">
          <div class="program-head">
            <span class="program-name">Rateio Empresa × INSS</span>
            <span class="program-amount">${res.dias_pagos_empregador}d empresa / ${res.dias_pagos_inss}d INSS</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            Salário de benefício base: <strong>${esc(formatBrlStr(res.salario_beneficio_base))}</strong> ·
            Limitado à média dos 12 últimos: <strong>${res.limitado_media_ultimos_12 ? "Sim" : "Não"}</strong>
          </div>
        </div>
        ${motivosHtml}
        ${alertasHtml}
        <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
      `;
    } else if (mode === "maternidade") {
      const res = getDomainEngine("trabalho_inss.js").evaluateSalarioMaternidade(
        appState.paramsBundle,
        {
          categoria_segurada: el("mat-categoria").value,
          evento: el("mat-evento").value,
          remuneracao_ou_media_mensal: el("mat-remuneracao").value || "1621.00",
          contribuicoes_meses: Number(el("mat-contribuicoes").value || 0),
          mantem_qualidade_segurada: el("mat-qualidade").checked,
          empresa_cidada: el("mat-empresa-cidada").checked,
        },
        getSelectedRefDate(),
      );
      const motivosHtml = res.motivos_inelegibilidade.length
        ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Restrição:</strong> ${esc(m)}</li>`).join("")}</ul>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      const respLabel =
        res.responsavel_pagamento === "empregador_com_compensacao_inss"
          ? "Empregador (c/ compensação)"
          : "INSS direto";
      target.innerHTML = `
        <div class="sheet-header">
          <h2>Salário-Maternidade (${esc(res.duracao_dias)} dias)</h2>
          ${statusBadge(res.elegivel ? "eligible" : "ineligible")}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">RMI mensal</span>
            <span class="kpi-value">${esc(formatBrlStr(res.rmi_mensal))}</span>
          </div>
          <div class="kpi-box highlight">
            <span class="kpi-label">Total estimado (${esc(res.duracao_dias)}d)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.valor_total_estimado))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Carência exigida</span>
            <span class="kpi-value">${esc(res.carencia_exigida_meses)} contrib.</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Pagamento</span>
            <span class="kpi-value" style="font-size:0.9rem">${esc(respLabel)}</span>
          </div>
        </div>
        ${motivosHtml}
        ${alertasHtml}
        <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
      `;
    } else {
      const idadeRaw = (el("pen-idade").value || "").trim();
      const res = getDomainEngine("trabalho_inss.js").evaluatePensaoMorte(
        appState.paramsBundle,
        {
          valor_aposentadoria_ou_base_instituidor: el("pen-base").value || "0.00",
          numero_dependentes: Number(el("pen-deps").value || 1),
          idade_conjuge_no_obito: idadeRaw === "" ? null : Number(idadeRaw),
          meses_casamento_ou_uniao: Number(el("pen-uniao").value || 0),
          contribuicoes_instituidor_meses: Number(el("pen-contribs").value || 0),
          mantem_qualidade_segurado_no_obito: el("pen-qualidade").checked,
          inclui_conjuge_ou_companheiro: el("pen-conjuge").checked,
          unica_fonte_renda_formal: el("pen-unica").checked,
          existe_dependente_invalido_ou_pcd_grave: el("pen-pcd").checked,
          obito_acidente_ou_doenca_trabalho: el("pen-acidente").checked,
        },
        getSelectedRefDate(),
      );
      const motivosHtml = res.motivos_inelegibilidade.length
        ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Restrição:</strong> ${esc(m)}</li>`).join("")}</ul>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      target.innerHTML = `
        <div class="sheet-header">
          <h2>Pensão por Morte (EC 103/2019)</h2>
          ${statusBadge(res.elegivel ? "eligible" : "ineligible")}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box">
            <span class="kpi-label">Cota aplicada</span>
            <span class="kpi-value">${esc(res.cota_percentual)}%</span>
          </div>
          <div class="kpi-box highlight">
            <span class="kpi-label">Valor mensal total</span>
            <span class="kpi-value">${esc(formatBrlStr(res.valor_mensal_total))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Cota por dependente</span>
            <span class="kpi-value">${esc(formatBrlStr(res.valor_por_dependente))}</span>
          </div>
        </div>
        <div class="rule-row ${res.elegivel ? "is-eligible" : ""}">
          <div class="program-head">
            <span class="program-name">Duração do Cônjuge / Companheiro(a)</span>
            <span class="program-amount">${esc(res.duracao_conjuge_meses !== null ? `${res.duracao_conjuge_meses} meses` : res.duracao_conjuge_tipo)}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            ${esc(res.duracao_conjuge_descricao)}<br />
            Base do instituidor: <strong>${esc(formatBrlStr(res.base_calculo))}</strong> ·
            Valor bruto das cotas: <strong>${esc(formatBrlStr(res.valor_bruto_cotas))}</strong>
          </div>
        </div>
        ${motivosHtml}
        ${alertasHtml}
        <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
      `;
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function renderIrrfResults() {
  const target = el("irrf-results");
  if (!target) return;

  try {
    const depsSf = Number(el("irrf-dependentes-sf")?.value || 0);
    const res = getDomainEngine("clt_renda.js").evaluateSalarioLiquido(
      appState.paramsBundle,
      {
        salario_bruto: el("irrf-bruto").value || "0.00",
        numero_dependentes: Number(el("irrf-dependentes").value || 0),
        pensao_alimenticia: el("irrf-pensao").value || "0.00",
        outras_deducoes_legais: el("irrf-outras-deducoes").value || "0.00",
        outros_descontos_folha: el("irrf-outros-descontos").value || "0.00",
        dependentes_salario_familia: depsSf,
      },
      getSelectedRefDate(),
    );

    const leiLabel =
      res.reducao_lei_15270_faixa === "isencao_total"
        ? "Isenção total (até R$ 5 mil)"
        : res.reducao_lei_15270_faixa === "reducao_gradual"
          ? "Redução gradual (R$ 5 mil–7.350)"
          : "Tabela padrão (> R$ 7.350)";

    const faixasHtml = res.inss_faixas.length
      ? res.inss_faixas
          .map(
            (f) => `
        <div class="rule-row">
          <div class="program-head">
            <span class="program-name">INSS Faixa ${esc(f.faixa)} (${esc(f.aliquota_percentual)}%)</span>
            <span class="program-amount">${esc(formatBrlStr(f.contribuicao))}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary)">
            Base na faixa: ${esc(formatBrlStr(f.base_na_faixa))}
          </div>
        </div>`,
          )
          .join("")
      : "";

    const alertasHtml = res.alerts.length
      ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
      : "";

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Demonstrativo CLT &amp; IRPF 2026</h2>
        <span class="mono" style="font-size:0.82rem;color:var(--ink-secondary)">${esc(leiLabel)}</span>
      </div>
      <div class="kpi-strip">
        <div class="kpi-box highlight">
          <span class="kpi-label">Salário líquido</span>
          <span class="kpi-value">${esc(formatBrlStr(res.salario_liquido))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">INSS (${esc(res.inss_aliquota_efetiva_percentual)}%)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.inss_descontado))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">IRRF (${esc(res.irrf_aliquota_efetiva_percentual)}%)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.irrf_devido))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">FGTS patronal (8%)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.fgts_deposito_empregador))}</span>
        </div>
      </div>
      <div class="rule-row is-eligible">
        <div class="program-head">
          <span class="program-name">Cálculo do IRRF (método: ${esc(res.metodo_deducao)})</span>
          <span class="program-amount">Redução Lei 15.270: -${esc(formatBrlStr(res.reducao_lei_15270_aplicada))}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
          Base IRRF: <strong>${esc(formatBrlStr(res.base_calculo_irrf))}</strong>
          (dedução aplicada: ${esc(formatBrlStr(res.deducao_aplicada))}) ·
          Tabela antes da redução (${esc(res.irrf_aliquota_marginal_percentual)}%):
          <strong>${esc(formatBrlStr(res.irrf_tabela_progressiva))}</strong><br />
          Economia anual estimada pela Lei nº 15.270/2025 (13 meses):
          <strong>${esc(formatBrlStr(res.economia_anual_lei_15270))}</strong>
        </div>
      </div>
      ${
        depsSf > 0 || res.salario_familia_elegivel
          ? `<div class="rule-row ${res.salario_familia_elegivel ? "is-eligible" : "is-ineligible"}">
        <div class="program-head">
          <span class="program-name">Salário-Família (${esc(String(res.salario_familia_cotas))} cota${res.salario_familia_cotas === 1 ? "" : "s"})</span>
          <span class="program-amount">${res.salario_familia_elegivel ? `+${esc(formatBrlStr(res.salario_familia_valor))}` : "R$ 0,00"}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
          ${
            res.salario_familia_elegivel
              ? `Soma líquida ao salário (Portaria MPS/MF nº 13/2026) · ${esc(String(depsSf))} filho(s)/equiparado(s) até 14 anos ou PcD.`
              : `Inelegível: salário bruto (${esc(formatBrlStr(res.salario_bruto))}) excede o limite de Salário-Família para ${esc(String(depsSf))} cota(s).`
          }
        </div>
      </div>`
          : ""
      }
      ${faixasHtml}
      ${alertasHtml}
      <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function syncCltGroupVisibility(mode) {
  document.querySelectorAll("[data-clt-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.cltGroup !== mode;
  });
}

export function renderEmpregadoDomesticoResults(target) {
  try {
    const { evaluateEmpregadoDomestico } = getDomainEngine("contratos_trabalho.js");
    const res = evaluateEmpregadoDomestico(
      appState.paramsBundle,
      {
        salario_bruto: el("clt-dom-bruto").value || "0.00",
        dias_trabalhados_semana: Number(el("clt-dom-dias").value || 5),
        dependentes_irrf: Number(el("clt-dom-deps").value || 0),
        dependentes_salario_familia: Number(el("clt-dom-deps-sf").value || 0),
        pensao_alimenticia: el("clt-dom-pensao").value || "0.00",
        outras_deducoes_irrf: el("clt-dom-outras-ded").value || "0.00",
        recebe_vale_transporte: el("clt-dom-vt").checked,
        valor_vale_transporte_mensal: el("clt-dom-vt-valor").value || "0.00",
        incluir_provisao_mensal_ferias_13: el("clt-dom-provisao").checked,
      },
      getSelectedRefDate(),
    );

    const alertasHtml = res.alertas.length
      ? `<ul class="program-sublist">${res.alertas.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
      : "";
    const statusCls =
      res.status === "abaixo_salario_minimo" ? "is-ineligible" : "is-eligible";

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Empregado Doméstico &amp; Guia DAE (LC nº 150/2015 · ${esc(res.parameter_version)})</h2>
        ${statusBadge(res.status)}
      </div>
      <div class="kpi-strip">
        <div class="kpi-box highlight">
          <span class="kpi-label">Guia DAE (dia 20)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.total_guia_dae))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Líquido empregado</span>
          <span class="kpi-value">${esc(formatBrlStr(res.salario_liquido_empregado))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Desembolso mês</span>
          <span class="kpi-value">${esc(formatBrlStr(res.custo_mensal_desembolso_empregador))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Custo real c/ provisões</span>
          <span class="kpi-value">${esc(formatBrlStr(res.custo_mensal_real_com_provisoes))}</span>
        </div>
      </div>
      <p class="program-summary">${esc(res.resumo)}</p>
      <div class="rule-row ${statusCls}">
        <div class="program-head">
          <span class="program-name">Encargos Patronais (20% Simples Doméstico)</span>
          <span class="program-amount">${esc(formatBrlStr(res.total_encargos_patronais))}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
          <strong>INSS Patronal (8%):</strong> ${esc(formatBrlStr(res.inss_patronal))} ·
          <strong>GILRAT (0,8%):</strong> ${esc(formatBrlStr(res.gilrat))} ·
          <strong>FGTS (8%):</strong> ${esc(formatBrlStr(res.fgts_mensal))} ·
          <strong>Reserva Rescisória (3,2%):</strong> ${esc(formatBrlStr(res.fgts_reserva_indenizatoria))}
        </div>
      </div>
      <div class="rule-row">
        <div class="program-head">
          <span class="program-name">Contracheque, IRRF &amp; Provisões</span>
          <span class="program-amount">${res.caracteriza_vinculo_domestico ? "Vínculo doméstico (3+ d/sem)" : "Diarista (<= 2d/sem)"}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
          <strong>INSS empregado:</strong> ${esc(formatBrlStr(res.inss_empregado))} ·
          <strong>IRRF (${esc(res.metodo_deducao_irrf)}):</strong> ${esc(formatBrlStr(res.irrf_empregado))} ·
          <strong>Salário-Família:</strong> ${res.salario_familia_elegivel ? `+${esc(formatBrlStr(res.salario_familia_valor))}` : "R$ 0,00"}<br />
          <strong>Desconto VT empregado:</strong> ${esc(formatBrlStr(res.desconto_vale_transporte))} ·
          <strong>Custo VT empregador:</strong> ${esc(formatBrlStr(res.custo_vale_transporte_empregador))} ·
          <strong>Provisão 13º + férias/1/3:</strong> ${esc(formatBrlStr(res.provisao_mensal_ferias_13_encargos))}
        </div>
      </div>
      ${alertasHtml}
      <div class="program-legal">${esc(res.aviso_legal || domainEngineCache.get("contratos_trabalho.js")?.AVISO_LEGAL_TRABALHO_COMPLEMENTAR || AVISO_LEGAL)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function renderAdicionaisCltResults(target) {
  try {
    const { evaluateAdicionaisClt } = getDomainEngine("contratos_trabalho.js");
    const res = evaluateAdicionaisClt(
      appState.paramsBundle,
      {
        salario_base: el("clt-adic-bruto").value || "0.00",
        divisor_mensal: Number(el("clt-adic-divisor").value || 220),
        horas_extras_50: el("clt-adic-he50").value || "0.00",
        horas_extras_100: el("clt-adic-he100").value || "0.00",
        horas_noturnas_relogio: el("clt-adic-not-horas").value || "0.00",
        regime_noturno: el("clt-adic-not-regime").value,
        grau_insalubridade: el("clt-adic-insal").value,
        exposto_periculosidade: el("clt-adic-peric").checked,
        dias_uteis_mes: Number(el("clt-adic-dias-uteis").value || 25),
        domingos_feriados_mes: Number(el("clt-adic-dom-fer").value || 5),
        situacao_estabilidade: el("clt-adic-estabilidade").value,
        meses_restantes_estabilidade: Number(el("clt-adic-estab-meses").value || 0),
      },
      getSelectedRefDate(),
    );

    const alertasHtml = res.alertas.length
      ? `<ul class="program-sublist">${res.alertas.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
      : "";

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Adicionais, DSR &amp; Estabilidades CLT (${esc(res.parameter_version)})</h2>
        ${statusBadge(res.status)}
      </div>
      <div class="kpi-strip">
        <div class="kpi-box highlight">
          <span class="kpi-label">Total adicionais</span>
          <span class="kpi-value">${esc(formatBrlStr(res.total_adicionais_mensal))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Remuneração bruta</span>
          <span class="kpi-value">${esc(formatBrlStr(res.remuneracao_bruta_estimada))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">DSR s/ variáveis</span>
          <span class="kpi-value">${esc(formatBrlStr(res.dsr_sobre_variaveis))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">FGTS s/ adicionais (8%)</span>
          <span class="kpi-value">${esc(formatBrlStr(res.fgts_sobre_adicionais))}</span>
        </div>
      </div>
      <p class="program-summary">${esc(res.resumo)}</p>
      <div class="rule-row is-eligible">
        <div class="program-head">
          <span class="program-name">Horas Extras, Noturno &amp; Adicional de Risco</span>
          <span class="program-amount">Hora base HE: ${esc(formatBrlStr(res.base_hora_extra_valor_hora))}</span>
        </div>
        <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
          <strong>Hora normal:</strong> ${esc(formatBrlStr(res.valor_hora_normal))} ·
          <strong>HE 50%:</strong> ${esc(formatBrlStr(res.valor_horas_extras_50))} ·
          <strong>HE 100%:</strong> ${esc(formatBrlStr(res.valor_horas_extras_100))}<br />
          <strong>Noturno (${esc(res.adicional_noturno_percentual)}%, ${esc(res.horas_noturnas_computadas)}h comp.):</strong>
          ${esc(formatBrlStr(res.valor_adicional_noturno))}<br />
          <strong>Risco aplicado (${esc(res.adicional_risco_aplicado)}):</strong> ${esc(formatBrlStr(res.adicional_risco_valor))}
          (Insalubridade: ${esc(formatBrlStr(res.adicional_insalubridade_candidato))} vs.
          Periculosidade: ${esc(formatBrlStr(res.adicional_periculosidade_candidato))};
          não-cumulação: ${res.regra_nao_cumulacao_aplicada ? "Sim" : "Não"})<br />
          <strong>Estabilidade provisória legal:</strong> ${res.possui_estabilidade_legal ? "Sim" : "Não"} ·
          <strong>Indenização est. período restante:</strong> ${esc(formatBrlStr(res.indenizacao_estabilidade_estimada))}
        </div>
      </div>
      ${alertasHtml}
      <div class="program-legal">${esc(res.aviso_legal || domainEngineCache.get("contratos_trabalho.js")?.AVISO_LEGAL_TRABALHO_COMPLEMENTAR || AVISO_LEGAL)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function renderCltResults() {
  const target = el("clt-results");
  const modeEl = el("clt-mode");
  if (!target || !modeEl) return;

  const mode = modeEl.value || "rescisao";
  syncCltGroupVisibility(mode);

  try {
    if (mode === "empregado_domestico") {
      renderEmpregadoDomesticoResults(target);
      return;
    }
    if (mode === "adicionais_clt") {
      renderAdicionaisCltResults(target);
      return;
    }
    if (mode === "rescisao") {
      const res = getDomainEngine("clt_renda.js").evaluateRescisaoClt(
        appState.paramsBundle,
        {
          salario_bruto: el("clt-r-bruto").value || "0.00",
          tipo_rescisao: el("clt-r-tipo").value,
          aviso_previo: el("clt-r-aviso").value,
          dias_trabalhados_no_mes: Number(el("clt-r-dias").value || 0),
          anos_completos_empresa: Number(el("clt-r-anos").value || 0),
          meses_trabalhados_no_ano: Number(el("clt-r-meses-13").value || 0),
          ferias_vencidas_periodos: Number(el("clt-r-ferias-vencidas").value || 0),
          meses_ferias_proporcionais: Number(el("clt-r-meses-ferias").value || 0),
          saldo_fgts: el("clt-r-fgts").value || "0.00",
          numero_dependentes: Number(el("clt-r-deps").value || 0),
          pensao_alimenticia: el("clt-r-pensao").value || "0.00",
          adiantamento_13_recebido: el("clt-r-adiant13").value || "0.00",
          incluir_projecao_aviso_previo: el("clt-r-projecao").checked,
        },
        getSelectedRefDate(),
      );

      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      const feriasVencTotal =
        formatBrlStr(res.ferias_vencidas) + " + 1/3 " + formatBrlStr(res.terco_ferias_vencidas);
      const feriasPropTotal =
        formatBrlStr(res.ferias_proporcionais) +
        " + 1/3 " +
        formatBrlStr(res.terco_ferias_proporcionais);

      target.innerHTML = `
        <div class="sheet-header">
          <h2>Demonstrativo de Rescisão CLT (TRCT)</h2>
          <span class="mono" style="font-size:0.82rem;color:var(--ink-secondary)">Aviso Lei 12.506: ${esc(res.aviso_previo_dias_lei_12506)}d (+${esc(res.avos_projecao_aviso)} avo)</span>
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">Líquido no TRCT</span>
            <span class="kpi-value">${esc(formatBrlStr(res.liquido_rescisao_trct))}</span>
          </div>
          <div class="kpi-box highlight">
            <span class="kpi-label">Total c/ Saque FGTS</span>
            <span class="kpi-value">${esc(formatBrlStr(res.total_geral_com_fgts))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Multa FGTS (${esc(res.fgts_multa_aliquota_percentual)}%)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.fgts_multa_rescisoria))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Seguro-Desemprego</span>
            <span class="kpi-value">${res.direito_seguro_desemprego ? "Sim (elegível)" : "Não"}</span>
          </div>
        </div>
        <div class="rule-row is-eligible">
          <div class="program-head">
            <span class="program-name">Proventos Brutos TRCT</span>
            <span class="program-amount">${esc(formatBrlStr(res.total_proventos_trct))}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            Saldo salário: <strong>${esc(formatBrlStr(res.saldo_salario))}</strong> ·
            Aviso indenizado: <strong>${esc(formatBrlStr(res.aviso_previo_indenizado))}</strong><br />
            13º prop. (${esc(res.decimo_terceiro_avos)}/12): <strong>${esc(formatBrlStr(res.decimo_terceiro_proporcional))}</strong> ·
            Férias prop. (${esc(res.ferias_proporcionais_avos)}/12): <strong>${esc(feriasPropTotal)}</strong> ·
            Vencidas: <strong>${esc(feriasVencTotal)}</strong>
          </div>
        </div>
        <div class="rule-row">
          <div class="program-head">
            <span class="program-name">Descontos Tributários e Legais Separados</span>
            <span class="program-amount">-${esc(formatBrlStr(res.total_descontos_trct))}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            Saldo (INSS ${esc(formatBrlStr(res.inss_sobre_saldo_salario))} / IRRF ${esc(formatBrlStr(res.irrf_sobre_saldo_salario))}) ·
            13º (INSS ${esc(formatBrlStr(res.inss_sobre_decimo_terceiro))} / IRRF ${esc(formatBrlStr(res.irrf_sobre_decimo_terceiro))})<br />
            Desconto aviso: ${esc(formatBrlStr(res.desconto_aviso_previo))} · Adiantamento 13º: ${esc(formatBrlStr(res.desconto_adiantamento_13))}<br />
            FGTS mês (8%): ${esc(formatBrlStr(res.fgts_deposito_rescisao))} · Saque FGTS estimado (${esc(res.fgts_saque_percentual)}%): <strong>${esc(formatBrlStr(res.fgts_total_estimado_saque))}</strong>
          </div>
        </div>
        ${alertasHtml}
        <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
      `;
    } else if (mode === "ferias") {
      const res = getDomainEngine("clt_renda.js").evaluateFerias(
        appState.paramsBundle,
        {
          salario_bruto: el("clt-f-bruto").value || "0.00",
          media_variaveis: el("clt-f-variaveis").value || "0.00",
          dias_gozo: Number(el("clt-f-dias").value || 30),
          dias_abono_pecuniario: Number(el("clt-f-abono").value || 0),
          adiantar_primeira_parcela_13: el("clt-f-adiantar13").checked,
          numero_dependentes: Number(el("clt-f-deps").value || 0),
          pensao_alimenticia: el("clt-f-pensao").value || "0.00",
          outras_deducoes_legais: el("clt-f-outras").value || "0.00",
        },
        getSelectedRefDate(),
      );
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>Recibo de Férias CLT (${esc(res.dias_gozo)}d gozo / ${esc(res.dias_abono_pecuniario)}d abono)</h2>
          <span class="mono" style="font-size:0.82rem;color:var(--ink-secondary)">IRRF: ${esc(res.metodo_deducao_irrf)}</span>
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">Férias líquidas</span>
            <span class="kpi-value">${esc(formatBrlStr(res.valor_liquido))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Abono pecuniário isento</span>
            <span class="kpi-value">${esc(formatBrlStr(res.total_abono_isento))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">INSS descontado</span>
            <span class="kpi-value">${esc(formatBrlStr(res.inss_descontado))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">IRRF (${esc(res.metodo_deducao_irrf)})</span>
            <span class="kpi-value">${esc(formatBrlStr(res.irrf_devido))}</span>
          </div>
        </div>
        <div class="rule-row is-eligible">
          <div class="program-head">
            <span class="program-name">Composição Bruta de Férias</span>
            <span class="program-amount">${esc(formatBrlStr(res.total_bruto))}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            Férias (${esc(formatBrlStr(res.valor_ferias_gozadas))}) + 1/3 (${esc(formatBrlStr(res.terco_ferias_gozadas))}) =
            Base tributável <strong>${esc(formatBrlStr(res.base_tributavel))}</strong><br />
            Abono (${esc(formatBrlStr(res.valor_abono_pecuniario))}) + 1/3 (${esc(formatBrlStr(res.terco_abono_pecuniario))}) ·
            Adianto 13º: <strong>${esc(formatBrlStr(res.adiantamento_primeira_parcela_13))}</strong> ·
            Redução Lei 15.270: -${esc(formatBrlStr(res.reducao_lei_15270_aplicada))}
          </div>
        </div>
        ${alertasHtml}
        <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
      `;
    } else if (mode === "decimo_terceiro") {
      const adiantRaw = (el("clt-13-adiant").value || "").trim();
      const res = getDomainEngine("clt_renda.js").evaluateDecimoTerceiro(
        appState.paramsBundle,
        {
          salario_bruto: el("clt-13-bruto").value || "0.00",
          media_variaveis: el("clt-13-variaveis").value || "0.00",
          meses_trabalhados: Number(el("clt-13-meses").value || 12),
          numero_dependentes: Number(el("clt-13-deps").value || 0),
          pensao_alimenticia: el("clt-13-pensao").value || "0.00",
          outras_deducoes_legais: el("clt-13-outras").value || "0.00",
          adiantamento_ja_recebido: adiantRaw === "" ? null : adiantRaw,
        },
        getSelectedRefDate(),
      );
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>13º Salário CLT (${esc(res.meses_trabalhados)}/12 avos)</h2>
          <span class="mono" style="font-size:0.82rem;color:var(--ink-secondary)">Tributação exclusiva na fonte</span>
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">1ª Parcela (sem descontos)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.primeira_parcela))}</span>
          </div>
          <div class="kpi-box highlight">
            <span class="kpi-label">2ª Parcela líquida</span>
            <span class="kpi-value">${esc(formatBrlStr(res.segunda_parcela_liquida))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Líquido total no ano</span>
            <span class="kpi-value">${esc(formatBrlStr(res.valor_liquido_total))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">FGTS patronal (8%)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.fgts_total_empregador))}</span>
          </div>
        </div>
        <div class="rule-row is-eligible">
          <div class="program-head">
            <span class="program-name">Descontos Exclusivos (2ª Parcela)</span>
            <span class="program-amount">-${esc(formatBrlStr(res.total_descontos))}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            13º bruto total: <strong>${esc(formatBrlStr(res.valor_bruto_total))}</strong> ·
            INSS exclusivo: <strong>${esc(formatBrlStr(res.inss_descontado))}</strong> ·
            IRRF (${esc(res.metodo_deducao_irrf)}): <strong>${esc(formatBrlStr(res.irrf_devido))}</strong>
            (Redução Lei 15.270: -${esc(formatBrlStr(res.reducao_lei_15270_aplicada))})
          </div>
        </div>
        ${alertasHtml}
        <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
      `;
    } else if (mode === "fgts_saque_aniversario") {
      const res = getDomainEngine("trabalho_inss.js").evaluateFgtsSaqueAniversario(
        appState.paramsBundle,
        {
          saldo_fgts_total: el("fgts-saldo").value || "0.00",
          mes_aniversario: Number(el("fgts-mes").value || 6),
          modalidade_atual: el("fgts-modalidade").value,
          cenario_demissao: el("fgts-cenario").value,
          possui_antecipacao_ativa: el("fgts-antecipacao-ativa").checked,
          valor_bloqueado_antecipacao: el("fgts-bloqueado").value || "0.00",
          dias_desde_adesao_saque_aniversario: Number(el("fgts-dias-adesao").value || 0),
          simular_retorno_saque_rescisao: el("fgts-simular-retorno").checked,
        },
        getSelectedRefDate(),
      );

      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      const passosHtml = res.proximos_passos.length
        ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li><strong>Próximo passo:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";
      const retornoTexto = res.retorno_bloqueado_por_antecipacao
        ? "BLOQUEADO (há antecipação ativa / saldo bloqueado)"
        : `Efetivação em ${res.data_efetivacao_retorno_rescisao} (${res.carencia_retorno_mes_efetivacao}º mês)`;

      target.innerHTML = `
        <div class="sheet-header">
          <h2>FGTS Saque-Aniversário vs. Rescisão (${esc(res.parameter_version)})</h2>
          <span class="status-badge ${res.retorno_bloqueado_por_antecipacao ? "status-eligible_pending_cadunico" : "status-eligible"}">${esc(res.faixa_descricao)}</span>
        </div>
        <div class="kpi-grid">
          <div class="kpi-box">
            <span class="kpi-label">Cota Anual (Saque-Aniversário)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.valor_saque_aniversario_anual))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Demissão (Saque-Rescisão)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.total_no_saque_rescisao))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Demissão (Saque-Aniversário)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.total_no_saque_aniversario))}</span>
          </div>
        </div>
        <div class="rule-row is-eligible">
          <div class="program-head">
            <span class="program-name">Tabela Lei nº 8.036/1990 &amp; Janela de Saque</span>
            <span class="program-amount">${esc(res.aliquota_faixa_pct)}% + ${esc(formatBrlStr(res.parcela_adicional_faixa))}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            <strong>Janela de aniversário (${esc(res.mes_aniversario_nome)}):</strong> ${esc(res.janela_saque_descricao)}
            (${res.em_janela_saque_na_data_referencia ? "aberta na data de referência" : "fechada na data de referência"})<br />
            <strong>Saldo total:</strong> ${esc(formatBrlStr(res.saldo_fgts_total))} ·
            <strong>Saldo livre sem bloqueio:</strong> ${esc(formatBrlStr(res.saldo_livre_sem_bloqueio_antecipacao))}
          </div>
        </div>
        <div class="rule-row ${res.retorno_bloqueado_por_antecipacao ? "is-ineligible" : "is-eligible"}">
          <div class="program-head">
            <span class="program-name">Comparativo na Demissão (${esc(res.cenario_demissao)}) &amp; Retorno</span>
            <span class="program-amount">Diferença: ${esc(formatBrlStr(res.diferenca_imediata_demissao))}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            <strong>Multa rescisória (${esc(res.multa_rescisoria_pct)}%):</strong> ${esc(formatBrlStr(res.valor_multa_rescisoria))} ·
            <strong>Saldo retido no Saque-Aniversário:</strong> ${esc(formatBrlStr(res.saldo_retido_na_demissao))}<br />
            <strong>Retorno ao Saque-Rescisão:</strong> ${esc(retornoTexto)}<br />
            <strong>Antecipação (CCFGTS 1.130/2025):</strong> até ${esc(res.antecipacao_max_parcelas_vigente)} parcelas anuais
            (${esc(formatBrlStr(res.antecipacao_valor_min_parcela))} a ${esc(formatBrlStr(res.antecipacao_valor_max_parcela))}/parcela; cai para ${esc(res.antecipacao_max_parcelas_pos_transicao)} em 01/04/2027)
          </div>
        </div>
        <div class="rule-row">
          <div class="program-head">
            <span class="program-name">MP nº 1.331/2025 (Demissões até 23/12/2025)</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary)">${esc(res.nota_mp_1331_2025)}</div>
        </div>
        ${alertasHtml}
        ${passosHtml}
        <div class="program-legal">${esc(res.legal_basis)}</div>
      `;
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function syncMeiGroupVisibility(mode) {
  document.querySelectorAll("[data-mei-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.meiGroup !== mode;
  });
}

export function renderMeiPjResults() {
  const target = el("mei-results");
  const modeEl = el("mei-mode");
  if (!target || !modeEl) return;

  const mode = modeEl.value || "mei";
  syncMeiGroupVisibility(mode);

  try {
    if (mode === "mei") {
      const res = getDomainEngine("clt_renda.js").evaluateMei(
        appState.paramsBundle,
        {
          categoria: el("mei-categoria").value,
          faturamento_anual_acumulado: el("mei-faturamento").value || "0.00",
          meses_atividade_no_ano: Number(el("mei-meses").value || 12),
          despesas_comprovadas_anuais: el("mei-despesas").value || "0.00",
        },
        getSelectedRefDate(),
      );

      const statusLabel =
        res.enquadramento_status === "regular"
          ? "Regular (MEI)"
          : res.enquadramento_status === "excesso_ate_20_porcento"
            ? "Excesso ≤ 20%"
            : "Desenquadramento (>20%)";
      const statusCls = res.enquadramento_status === "regular" ? "is-eligible" : "";
      const coberturaHtml = res.cobertura_previdenciaria.length
        ? `<ul class="program-sublist">${res.cobertura_previdenciaria.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>Simulador MEI (${esc(res.parameter_version)})</h2>
          <span class="mono" style="font-size:0.82rem;color:var(--ink-secondary)">${esc(statusLabel)} · Até ${esc(res.max_empregados)} empregado(s)</span>
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">DAS mensal</span>
            <span class="kpi-value">${esc(formatBrlStr(res.das_mensal_total))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Teto proporcional (${esc(el("mei-meses").value || 12)}m)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.limite_proporcional))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Parcela isenta IRPF (${esc(res.presuncao_isencao_percentual)}%)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.parcela_isenta_irpf))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Parcela tributável IRPF</span>
            <span class="kpi-value">${esc(formatBrlStr(res.parcela_tributavel_irpf))}</span>
          </div>
        </div>
        <div class="rule-row ${statusCls}">
          <div class="program-head">
            <span class="program-name">Composição do DAS &amp; Limite de Faturamento</span>
            <span class="program-amount">${esc(res.percentual_uso_limite)}% do teto</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            INSS: <strong>${esc(formatBrlStr(res.das_inss))}</strong> ·
            ICMS: <strong>${esc(formatBrlStr(res.das_icms))}</strong> ·
            ISS: <strong>${esc(formatBrlStr(res.das_iss))}</strong> ·
            DAS anual estimado: <strong>${esc(formatBrlStr(res.das_anual_estimado))}</strong><br />
            Teto integral: ${esc(formatBrlStr(res.limite_anual_integral))} ·
            Tolerância +20%: <strong>${esc(formatBrlStr(res.limite_tolerancia_20_porcento))}</strong> ·
            Excedente: <strong>${esc(formatBrlStr(res.valor_excedente))}</strong> ·
            Lucro evidenciado: <strong>${esc(formatBrlStr(res.lucro_evidenciado))}</strong>
          </div>
        </div>
        ${alertasHtml}
        ${coberturaHtml}
        <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
      `;
    } else {
      const proLabRaw = (el("pj-prolabore").value || "").trim();
      const res = getDomainEngine("clt_renda.js").evaluateComparadorCltPj(
        appState.paramsBundle,
        {
          salario_clt_bruto: el("pj-clt-bruto").value || "0.00",
          beneficios_clt_mensais: el("pj-clt-beneficios").value || "0.00",
          faturamento_pj_mensal: el("pj-faturamento").value || "0.00",
          regime_pj: el("pj-regime").value,
          custos_fixos_pj_mensais: el("pj-custos").value || "300.00",
          numero_dependentes: Number(el("pj-deps").value || 0),
          pensao_alimenticia: el("pj-pensao").value || "0.00",
          pro_labore_mensal: proLabRaw === "" ? null : proLabRaw,
          incluir_fgts_no_comparativo: el("pj-fgts").checked,
        },
        getSelectedRefDate(),
      );

      const vencedorText =
        res.regime_mais_vantajoso === "pj"
          ? `PJ vence (+${formatBrlStr(res.diferenca_anual_pj_menos_clt)}/ano)`
          : res.regime_mais_vantajoso === "clt"
            ? `CLT vence (${formatBrlStr(res.diferenca_anual_pj_menos_clt)}/ano PJ−CLT)`
            : "Empate técnico";
      const anexoLabel =
        res.pj_anexo_aplicado === "anexo_3"
          ? "Anexo III"
          : res.pj_anexo_aplicado === "anexo_5"
            ? "Anexo V"
            : "MEI";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>Comparador CLT × PJ (${esc(anexoLabel)})</h2>
          <span class="mono" style="font-size:0.82rem;color:var(--ink-secondary)">${esc(vencedorText)}</span>
        </div>
        <div class="kpi-strip">
          <div class="kpi-box">
            <span class="kpi-label">CLT equivalente/mês</span>
            <span class="kpi-value">${esc(formatBrlStr(res.clt_equivalente_mensal))}</span>
          </div>
          <div class="kpi-box highlight">
            <span class="kpi-label">PJ líquido/mês</span>
            <span class="kpi-value">${esc(formatBrlStr(res.pj_liquido_mensal))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Diferença mensal (PJ−CLT)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.diferenca_mensal_pj_menos_clt))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Relação PJ / CLT</span>
            <span class="kpi-value">${esc(res.razao_pj_sobre_clt_percentual)}%</span>
          </div>
        </div>
        <div class="rule-row is-eligible">
          <div class="program-head">
            <span class="program-name">Pacote Anual CLT (11m + Férias + 13º + FGTS + Benef.)</span>
            <span class="program-amount">${esc(formatBrlStr(res.clt_total_anual))}</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            Salário líquido/mês: <strong>${esc(formatBrlStr(res.clt_salario_liquido_mensal))}</strong>
            (INSS ${esc(formatBrlStr(res.clt_inss_mensal))} · IRRF ${esc(formatBrlStr(res.clt_irrf_mensal))})<br />
            Férias líquidas: <strong>${esc(formatBrlStr(res.clt_ferias_liquidas))}</strong> ·
            13º líquido: <strong>${esc(formatBrlStr(res.clt_decimo_terceiro_liquido))}</strong> ·
            FGTS anual (8%): <strong>${esc(formatBrlStr(res.clt_fgts_anual))}</strong> ·
            Benefícios anuais: <strong>${esc(formatBrlStr(res.clt_beneficios_anuais))}</strong>
          </div>
        </div>
        <div class="rule-row">
          <div class="program-head">
            <span class="program-name">Tributos &amp; Líquido PJ (${esc(anexoLabel)} · Fator R ${esc(res.pj_fator_r_percentual)}%)</span>
            <span class="program-amount">${esc(formatBrlStr(res.pj_liquido_anual))}/ano</span>
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary);line-height:1.5">
            DAS mensal: <strong>${esc(formatBrlStr(res.pj_das_mensal))}</strong> (${esc(res.pj_aliquota_efetiva_das_percentual)}%) ·
            Pró-labore: <strong>${esc(formatBrlStr(res.pj_pro_labore_mensal))}</strong> ·
            INSS 11%: <strong>${esc(formatBrlStr(res.pj_inss_pro_labore_mensal))}</strong> ·
            IRRF PL: <strong>${esc(formatBrlStr(res.pj_irrf_pro_labore_mensal))}</strong><br />
            Impostos totais/mês: <strong>${esc(formatBrlStr(res.pj_total_impostos_mensal))}</strong>
            (carga ${esc(res.pj_carga_tributaria_efetiva_percentual)}%) ·
            Custos fixos: <strong>${esc(formatBrlStr(res.pj_custos_fixos_mensais))}</strong>
          </div>
        </div>
        ${alertasHtml}
        <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
      `;
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}
