/** Renderizadores de domínio: Família (11 Programas Sociais) e Emprego × Bolsa Família. */

import { getDomainEngine } from "./loaders.js";
import {
  DEMO_CASES,
  createDefaultMember,
  humanizeCitizenText,
  statusBadge,
} from "./render-utils.js";
import {
  appState,
  el,
  esc,
  formatBrlStr,
  getSelectedRefDate,
  renderErrorBox,
} from "./state.js";

export function ensureDefaultMembers() {
  if (!appState.householdFallback) appState.householdFallback = DEMO_CASES.caso1;
  if (!Array.isArray(appState.membersState) || appState.membersState.length === 0) {
    appState.membersState = DEMO_CASES.caso1.membros.map((m) => ({
      ...createDefaultMember(),
      ...m,
    }));
  }
}

export function addDefaultMember() {
  ensureDefaultMembers();
  appState.membersState.push(createDefaultMember());
  appState._membersUiReady = true;
  renderMembersEditor();
}

export function hydrateMembersFromArray(list) {
  const source = Array.isArray(list) && list.length ? list : DEMO_CASES.caso1.membros;
  appState.membersState = source.map((m) => ({ ...createDefaultMember(), ...m }));
  appState._membersUiReady = true;
  renderMembersEditor();
}

export function captureHouseholdIncome(renderSyncBarFn = null) {
  if (!appState.sharedStore || !Array.isArray(appState.membersState)) return;
  let cents = 0n;
  for (const m of appState.membersState) {
    const num = Number(String(m?.renda_mensal ?? "0").trim().replace(",", "."));
    if (Number.isFinite(num) && num > 0) cents += BigInt(Math.round(num * 100));
  }
  appState.sharedStore.captureHousehold(
    `${cents / 100n}.${(cents % 100n).toString().padStart(2, "0")}`,
    appState.membersState.length,
    { isUserEdit: !appState.isProgrammaticUpdate },
  );
  renderSyncBarFn?.();
}

export function syncMemberFromControl(target, renderSyncBarFn = null) {
  const member = appState.membersState[Number(target?.dataset?.idx)];
  if (!member) return false;
  if (target.dataset.mfield) {
    const key = target.dataset.mfield;
    const nullable =
      key === "idade_meses" ||
      key === "ano_ensino_medio" ||
      key === "proposta_emprego_formal_salario";
    member[key] = nullable && target.value.trim() === "" ? null : target.value;
  } else if (target.dataset.mcheck) {
    member[target.dataset.mcheck] = Boolean(target.checked);
  }
  captureHouseholdIncome(renderSyncBarFn);
  return true;
}

export function removeMemberAt(index, renderSyncBarFn = null) {
  if (appState.membersState.length <= 1) return false;
  appState.membersState.splice(index, 1);
  renderMembersEditor();
  captureHouseholdIncome(renderSyncBarFn);
  return true;
}

export function loadDemoCase(caseKey, { onRecompute } = {}) {
  const src = DEMO_CASES[caseKey];
  if (!src) return;
  appState.householdFallback = src;
  const setVal = (id, val) => {
    const node = el(id);
    if (node) node.value = val;
  };
  const setChk = (id, val) => {
    const node = el(id);
    if (node) node.checked = Boolean(val);
  };
  const prevProgrammatic = appState.isProgrammaticUpdate;
  appState.isProgrammaticUpdate = true;
  try {
    setChk("fam-cad-inscrito", src.cadunico_inscrito);
    setVal("fam-meses-cad", src.cadunico_meses_desde_atualizacao);
    setChk("fam-cad-averiguacao", src.cadunico_em_averiguacao);
    setChk("fam-cpf-resp", src.cpf_responsavel_regular);
    setChk("fam-indigena-quilombola", src.indigena_ou_quilombola);
    setChk("fam-recebe-bf", src.recebe_bolsa_familia_atualmente);
    setVal("fam-bf-atual", src.bolsa_familia_valor_atual);
    setVal("fam-coorte-bf", src.bolsa_familia_coorte_protecao);
    setVal("fam-meses-prot", src.meses_em_regra_protecao);
    setVal("fam-saiu-bf", src.saiu_bolsa_familia_ha_meses ?? "");
    setVal("fam-despesas-medicas", src.despesas_medicas_continuas_nao_supridas);
    setVal("fam-kwh", src.consumo_energia_kwh_mes ?? "");
    setVal("fam-m3", src.consumo_agua_m3_mes ?? "");
    setChk("fam-situacao-rua", src.situacao_rua);

    appState.membersState = src.membros.map((m) => ({ ...createDefaultMember(), ...m }));
    appState._membersUiReady = true;
    renderMembersEditor();
  } finally {
    appState.isProgrammaticUpdate = prevProgrammatic;
  }
  if (typeof onRecompute === "function") onRecompute();
}

export function renderMembersEditor() {
  const container = el("members-container");
  if (!container) return;
  container.innerHTML = appState.membersState
    .map((m, idx) => {
      const idadeMesesVal = m.idade_meses !== null && m.idade_meses !== undefined ? m.idade_meses : "";
      const salarioPropostoVal =
        m.proposta_emprego_formal_salario !== null &&
        m.proposta_emprego_formal_salario !== undefined
          ? m.proposta_emprego_formal_salario
          : "";
      const anoEmVal = m.ano_ensino_medio !== null && m.ano_ensino_medio !== undefined ? String(m.ano_ensino_medio) : "";
      const hasAdv =
        m.pcd ||
        m.gestante ||
        m.nutriz ||
        m.recebe_bpc ||
        m.recebe_aposentadoria_ate_1sm ||
        m.estudante_ensino_medio_publico ||
        m.usa_aparelho_medico_eletrico ||
        m.doador_medula_ossea ||
        m.pessoa_que_menstrua ||
        Boolean(salarioPropostoVal) ||
        idadeMesesVal !== "";

      return `
      <div class="member-item" data-member-idx="${idx}">
        <div class="member-top">
          <span class="member-title">Membro ${idx + 1}</span>
          ${
            appState.membersState.length > 1
              ? `<button type="button" class="btn btn-ghost-danger" data-remove-member="${idx}">Remover</button>`
              : ""
          }
        </div>
        <div class="form-grid">
          <div class="field">
            <label for="m-idade-${idx}">Idade (anos)</label>
            <input id="m-idade-${idx}" data-mfield="idade" data-idx="${idx}" type="number" min="0" max="130" value="${esc(m.idade)}" />
          </div>
          <div class="field">
            <label for="m-renda-${idx}">Renda mensal bruta (R$)</label>
            <input id="m-renda-${idx}" data-mfield="renda_mensal" data-idx="${idx}" type="text" inputmode="decimal" value="${esc(m.renda_mensal)}" />
          </div>
        </div>
        <details class="member-details-toggle" ${hasAdv ? "open" : ""}>
          <summary>Condições e detalhes (PcD, BPC, estudante, gestante, bebê...)</summary>
          <div class="form-grid">
            <div class="field">
              <label for="m-meses-${idx}">Idade em meses (0–24)</label>
              <input id="m-meses-${idx}" data-mfield="idade_meses" data-idx="${idx}" type="number" min="0" max="24" placeholder="Opcional" value="${esc(idadeMesesVal)}" />
            </div>
            <div class="field">
              <label for="m-apr-${idx}">Renda aprendiz/estágio (R$)</label>
              <input id="m-apr-${idx}" data-mfield="renda_aprendiz_ou_estagio" data-idx="${idx}" type="text" inputmode="decimal" value="${esc(m.renda_aprendiz_ou_estagio)}" />
            </div>
            <div class="field">
              <label for="m-mod-${idx}">Modalidade Ensino Médio público</label>
              <select id="m-mod-${idx}" data-mfield="modalidade_ensino_medio" data-idx="${idx}">
                <option value="nenhuma" ${m.modalidade_ensino_medio === "nenhuma" ? "selected" : ""}>Nenhuma</option>
                <option value="regular" ${m.modalidade_ensino_medio === "regular" ? "selected" : ""}>Regular (14–24 anos)</option>
                <option value="eja" ${m.modalidade_ensino_medio === "eja" ? "selected" : ""}>EJA (19–24 anos)</option>
              </select>
            </div>
            <div class="field">
              <label for="m-ano-em-${idx}">Série Ensino Médio</label>
              <select id="m-ano-em-${idx}" data-mfield="ano_ensino_medio" data-idx="${idx}">
                <option value="" ${anoEmVal === "" ? "selected" : ""}>Não informada</option>
                <option value="1" ${anoEmVal === "1" ? "selected" : ""}>1º ano</option>
                <option value="2" ${anoEmVal === "2" ? "selected" : ""}>2º ano</option>
                <option value="3" ${anoEmVal === "3" ? "selected" : ""}>3º ano (ENEM)</option>
              </select>
            </div>
            <div class="field full">
              <label for="m-oferta-${idx}">Salário formal proposto (simula Auxílio-Inclusão, R$)</label>
              <input id="m-oferta-${idx}" data-mfield="proposta_emprego_formal_salario" data-idx="${idx}" type="text" inputmode="decimal" placeholder="Opcional" value="${esc(salarioPropostoVal)}" />
            </div>
          </div>
          <div class="checks-grid">
            <label class="check-label"><input type="checkbox" data-mcheck="pcd" data-idx="${idx}" ${m.pcd ? "checked" : ""} /><span>Pessoa com deficiência (PcD)</span></label>
            <label class="check-label"><input type="checkbox" data-mcheck="recebe_bpc" data-idx="${idx}" ${m.recebe_bpc ? "checked" : ""} /><span>Já recebe BPC/LOAS</span></label>
            <label class="check-label"><input type="checkbox" data-mcheck="recebe_aposentadoria_ate_1sm" data-idx="${idx}" ${m.recebe_aposentadoria_ate_1sm ? "checked" : ""} /><span>Aposentadoria/pensão &le; 1 SM</span></label>
            <label class="check-label"><input type="checkbox" data-mcheck="estudante_ensino_medio_publico" data-idx="${idx}" ${m.estudante_ensino_medio_publico ? "checked" : ""} /><span>Estudante EM público</span></label>
            <label class="check-label"><input type="checkbox" data-mcheck="frequencia_escolar_adequada" data-idx="${idx}" ${m.frequencia_escolar_adequada ? "checked" : ""} /><span>Frequência escolar &ge; 80%</span></label>
            <label class="check-label"><input type="checkbox" data-mcheck="gestante" data-idx="${idx}" ${m.gestante ? "checked" : ""} /><span>Gestante</span></label>
            <label class="check-label"><input type="checkbox" data-mcheck="nutriz" data-idx="${idx}" ${m.nutriz ? "checked" : ""} /><span>Nutriz (bebê até 6 meses)</span></label>
            <label class="check-label"><input type="checkbox" data-mcheck="usa_aparelho_medico_eletrico" data-idx="${idx}" ${m.usa_aparelho_medico_eletrico ? "checked" : ""} /><span>Aparelho médico elétrico</span></label>
            <label class="check-label"><input type="checkbox" data-mcheck="pessoa_que_menstrua" data-idx="${idx}" ${m.pessoa_que_menstrua ? "checked" : ""} /><span>Dignidade Menstrual</span></label>
            <label class="check-label"><input type="checkbox" data-mcheck="doador_medula_ossea" data-idx="${idx}" ${m.doador_medula_ossea ? "checked" : ""} /><span>Doador(a) medula (REDOME)</span></label>
            <label class="check-label"><input type="checkbox" data-mcheck="cpf_regular" data-idx="${idx}" ${m.cpf_regular ? "checked" : ""} /><span>CPF regular (sem nº)</span></label>
          </div>
        </details>
      </div>`;
    })
    .join("");
}

export function readHouseholdFromDom() {
  ensureDefaultMembers();
  const membersSource = appState.membersState.length
    ? appState.membersState
    : appState.householdFallback.membros || [];
  const mappedMembers = membersSource.map((m) => ({
    idade: Number(m.idade) || 0,
    idade_meses: m.idade_meses === "" || m.idade_meses === null || m.idade_meses === undefined ? null : Number(m.idade_meses),
    renda_mensal: m.renda_mensal || "0.00",
    renda_aprendiz_ou_estagio: m.renda_aprendiz_ou_estagio || "0.00",
    recebe_bpc: Boolean(m.recebe_bpc),
    recebe_aposentadoria_ate_1sm: Boolean(m.recebe_aposentadoria_ate_1sm),
    recebe_auxilio_inclusao: Boolean(m.recebe_auxilio_inclusao),
    pcd: Boolean(m.pcd),
    gestante: Boolean(m.gestante),
    nutriz: Boolean(m.nutriz),
    estudante_ensino_medio_publico: Boolean(m.estudante_ensino_medio_publico),
    modalidade_ensino_medio: m.modalidade_ensino_medio || "nenhuma",
    ano_ensino_medio:
      m.ano_ensino_medio === "" || m.ano_ensino_medio === null || m.ano_ensino_medio === undefined
        ? null
        : Number(m.ano_ensino_medio),
    frequencia_escolar_adequada:
      m.frequencia_escolar_adequada === undefined ? true : Boolean(m.frequencia_escolar_adequada),
    doador_medula_ossea: Boolean(m.doador_medula_ossea),
    pessoa_que_menstrua: Boolean(m.pessoa_que_menstrua),
    usa_aparelho_medico_eletrico: Boolean(m.usa_aparelho_medico_eletrico),
    proposta_emprego_formal_salario:
      m.proposta_emprego_formal_salario === "" ||
      m.proposta_emprego_formal_salario === null ||
      m.proposta_emprego_formal_salario === undefined
        ? null
        : m.proposta_emprego_formal_salario,
    cpf_regular: m.cpf_regular === undefined ? true : Boolean(m.cpf_regular),
  }));

  const cadInscritoEl = el("fam-cad-inscrito");
  if (!cadInscritoEl) {
    return {
      membros: mappedMembers,
      cadunico_inscrito: Boolean(appState.householdFallback.cadunico_inscrito),
      cadunico_meses_desde_atualizacao: Number(
        appState.householdFallback.cadunico_meses_desde_atualizacao || 0,
      ),
      cadunico_em_averiguacao: Boolean(appState.householdFallback.cadunico_em_averiguacao),
      cpf_responsavel_regular: Boolean(appState.householdFallback.cpf_responsavel_regular),
      indigena_ou_quilombola: Boolean(appState.householdFallback.indigena_ou_quilombola),
      recebe_bolsa_familia_atualmente: Boolean(appState.householdFallback.recebe_bolsa_familia_atualmente),
      bolsa_familia_valor_atual: appState.householdFallback.bolsa_familia_valor_atual || "0.00",
      bolsa_familia_coorte_protecao:
        appState.householdFallback.bolsa_familia_coorte_protecao || "post_2025_07",
      meses_em_regra_protecao: Number(appState.householdFallback.meses_em_regra_protecao || 0),
      saiu_bolsa_familia_ha_meses: appState.householdFallback.saiu_bolsa_familia_ha_meses ?? null,
      despesas_medicas_continuas_nao_supridas:
        appState.householdFallback.despesas_medicas_continuas_nao_supridas || "0.00",
      consumo_energia_kwh_mes: appState.householdFallback.consumo_energia_kwh_mes ?? null,
      consumo_agua_m3_mes: appState.householdFallback.consumo_agua_m3_mes ?? null,
      situacao_rua: Boolean(appState.householdFallback.situacao_rua),
    };
  }

  const saiuRaw = el("fam-saiu-bf").value.trim();
  const kwhRaw = el("fam-kwh").value.trim();
  const m3Raw = el("fam-m3").value.trim();

  return {
    membros: mappedMembers,
    cadunico_inscrito: cadInscritoEl.checked,
    cadunico_meses_desde_atualizacao: Number(el("fam-meses-cad").value || 0),
    cadunico_em_averiguacao: el("fam-cad-averiguacao").checked,
    cpf_responsavel_regular: el("fam-cpf-resp").checked,
    indigena_ou_quilombola: el("fam-indigena-quilombola").checked,
    recebe_bolsa_familia_atualmente: el("fam-recebe-bf").checked,
    bolsa_familia_valor_atual: el("fam-bf-atual").value || "0.00",
    bolsa_familia_coorte_protecao: el("fam-coorte-bf").value || "post_2025_07",
    meses_em_regra_protecao: Number(el("fam-meses-prot").value || 0),
    saiu_bolsa_familia_ha_meses: saiuRaw === "" ? null : Number(saiuRaw),
    despesas_medicas_continuas_nao_supridas: el("fam-despesas-medicas").value || "0.00",
    consumo_energia_kwh_mes: kwhRaw === "" ? null : Number(kwhRaw),
    consumo_agua_m3_mes: m3Raw === "" ? null : Number(m3Raw),
    situacao_rua: el("fam-situacao-rua").checked,
  };
}

export function renderFamiliaResults() {
  const target = el("familia-results");
  if (!target) return;
  try {
    ensureDefaultMembers();
    if (el("members-container") && !appState._membersUiReady) {
      appState._membersUiReady = true;
      renderMembersEditor();
    }
    const profile = readHouseholdFromDom();
    const refDate = getSelectedRefDate();
    const report = getDomainEngine("familia_social.js").runCheckup(appState.paramsBundle, profile, refDate);
    const bpcDetail = getDomainEngine("familia_social.js").evaluateBpcLoas(appState.paramsBundle, profile, refDate);

    const kpis = `
      <div class="sheet-header">
        <h2>Resultado do Check-up (11 Programas)</h2>
        <span class="mono" style="font-size:0.82rem;color:var(--ink-secondary)">Versão ${esc(report.versao_parametros)}</span>
      </div>
      <div class="kpi-strip">
        <div class="kpi-box highlight">
          <span class="kpi-label">Estimativa mensal</span>
          <span class="kpi-value">${esc(formatBrlStr(report.total_mensal_estimado))}</span>
        </div>
        <div class="kpi-box highlight">
          <span class="kpi-label">Estimativa anual</span>
          <span class="kpi-value">${esc(formatBrlStr(report.total_anual_estimado))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Renda per capita</span>
          <span class="kpi-value">${esc(formatBrlStr(report.renda_per_capita_cadunico))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Elegíveis / ativos</span>
          <span class="kpi-value">${report.total_elegiveis + report.total_ja_recebidos} de 11</span>
        </div>
      </div>
    `;

    const cards = report.programas
      .map((prog) => {
        const hasCash = prog.valor_mensal_estimado !== null && Number(prog.valor_mensal_estimado) > 0;
        const cardClass =
          prog.status === "eligible" || prog.status === "already_receiving"
            ? "is-active"
            : prog.status === "potentially_eligible_judicial"
              ? "is-judicial"
              : prog.status.startsWith("eligible_pending")
                ? "is-pending"
                : "";

        let extraHtml = "";
        if (prog.programa_id === "bolsa_familia" && Number(prog.valor_mensal_estimado) > 0) {
          const d = prog.detalhes;
          extraHtml = `<div class="program-legal mono">Composição: Benefício Base ${esc(formatBrlStr(d.brc))} · Complemento ${esc(formatBrlStr(d.bco))} · Primeira Infância ${esc(formatBrlStr(d.bpi))} · Gestante/Jovem ${esc(formatBrlStr(d.bvf))}</div>`;
        }
        if (prog.programa_id === "tarifa_social_energia") {
          const tB1 = el("fam-tarifa-b1-kwh")?.value.trim() || "";
          const tCde = el("fam-cde-kwh")?.value.trim() || "";
          if (tB1 || tCde) {
            const opts = {};
            if (tB1) opts.tarifa_b1_kwh = tB1;
            if (tCde) opts.cde_kwh = tCde;
            const tseeEst = getDomainEngine("familia_social.js").evaluateTarifaSocialEnergia(
              appState.paramsBundle,
              profile,
              refDate,
              opts,
            );
            extraHtml = `<div class="program-legal mono">Economia estimada TSEE/Desconto Social: ${esc(formatBrlStr(tseeEst.valor_mensal_estimado))}/mês (${esc(formatBrlStr(tseeEst.valor_anual_estimado))}/ano) · estimativa sem tributos (cde_kwh = apenas TUSD_CDE exato)</div>`;
          }
        }
        if (prog.programa_id === "bpc_loas" && bpcDetail.auditorias_membros.length > 0) {
          const first = bpcDetail.auditorias_membros[0];
          extraHtml = `
            <div class="audit-grid">
              <div class="audit-box">
                <h4>Via Administrativa (INSS) ${statusBadge(first.trilha_administrativa.elegivel ? "eligible" : "ineligible")}</h4>
                <div>Per capita: <strong class="mono">${esc(formatBrlStr(first.trilha_administrativa.renda_per_capita))}</strong></div>
                <div style="color:var(--ink-secondary);margin-top:3px">${esc(first.trilha_administrativa.observacao)}</div>
              </div>
              <div class="audit-box">
                <h4>Via Judicial ${statusBadge(first.trilha_judicial.elegivel ? "potentially_eligible_judicial" : "ineligible")}</h4>
                <div>Per capita: <strong class="mono">${esc(formatBrlStr(first.trilha_judicial.renda_per_capita))}</strong></div>
                <div style="color:var(--ink-secondary);margin-top:3px">${esc(first.trilha_judicial.observacao)}</div>
              </div>
            </div>`;
        }

        const pendHtml =
          prog.pendencias && prog.pendencias.length
            ? `<ul class="program-sublist">${prog.pendencias.map((x) => `<li><strong>Pendência:</strong> ${esc(humanizeCitizenText(x))}</li>`).join("")}</ul>`
            : "";
        const passHtml =
          prog.proximos_passos && prog.proximos_passos.length
            ? `<ul class="program-sublist">${prog.proximos_passos.map((x) => `<li>${esc(humanizeCitizenText(x))}</li>`).join("")}</ul>`
            : "";

        return `
        <article class="program-card ${cardClass}">
          <div class="program-head">
            <span class="program-name">${esc(prog.nome)}</span>
            <div class="program-meta-right">
              ${hasCash ? `<span class="program-amount">${esc(formatBrlStr(prog.valor_mensal_estimado))}/mês</span>` : ""}
              ${statusBadge(prog.status)}
            </div>
          </div>
          <p class="program-summary">${esc(humanizeCitizenText(prog.resumo))}</p>
          ${extraHtml}
          ${pendHtml}
          ${passHtml}
          <div class="program-legal">${esc(prog.base_legal)}</div>
        </article>`;
      })
      .join("");

    target.innerHTML = `${kpis}<div class="program-list">${cards}</div>`;
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function renderEmpregoResults() {
  const target = el("emprego-results");
  if (!target) return;
  try {
    ensureDefaultMembers();
    if (el("members-container") && !appState._membersUiReady) {
      appState._membersUiReady = true;
      renderMembersEditor();
    }
    const profile = readHouseholdFromDom();
    const refDate = getSelectedRefDate();
    const salario = el("emp-salario").value || "0.00";
    const coorteOverride = el("emp-coorte").value || null;
    const sim = getDomainEngine("familia_social.js").simulateBolsaFamiliaJobTransition(
      appState.paramsBundle,
      profile,
      salario,
      refDate,
      coorteOverride,
    );

    const vals = [
      Number(sim.renda_total_atual),
      Number(sim.renda_total_durante_protecao),
      Number(sim.renda_total_apos_protecao),
    ];
    const maxVal = Math.max(1, ...vals);

    target.innerHTML = `
      <div class="sheet-header">
        <h2>Impacto Financeiro da Contratação</h2>
        ${statusBadge(sim.vale_a_pena_financeiramente ? "eligible" : "potentially_eligible_judicial")}
      </div>
      <div class="kpi-strip">
        <div class="kpi-box">
          <span class="kpi-label">Renda total atual</span>
          <span class="kpi-value">${esc(formatBrlStr(sim.renda_total_atual))}</span>
        </div>
        <div class="kpi-box highlight">
          <span class="kpi-label">Durante Regra Proteção</span>
          <span class="kpi-value">${esc(formatBrlStr(sim.renda_total_durante_protecao))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Ganho líquido imediato</span>
          <span class="kpi-value">${esc(formatBrlStr(sim.ganho_liquido_mensal_durante_protecao))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Retorno Garantido</span>
          <span class="kpi-value">${sim.retorno_garantido_meses} meses</span>
        </div>
      </div>

      <p class="program-summary">${esc(humanizeCitizenText(sim.resumo))}</p>

      <div class="bar-group">
        <div>
          <div class="bar-row-head"><span>Cenário atual (sem salário novo)</span><strong class="mono">${esc(formatBrlStr(sim.renda_total_atual))}</strong></div>
          <div class="bar-track"><div class="bar-fill muted" style="width:${((vals[0] / maxVal) * 100).toFixed(1)}%"></div></div>
        </div>
        <div>
          <div class="bar-row-head"><span>Com emprego + proteção (${sim.meses_duracao_regra_protecao} meses)</span><strong class="mono">${esc(formatBrlStr(sim.renda_total_durante_protecao))}</strong></div>
          <div class="bar-track"><div class="bar-fill" style="width:${((vals[1] / maxVal) * 100).toFixed(1)}%"></div></div>
        </div>
        <div>
          <div class="bar-row-head"><span>Após término da Regra de Proteção</span><strong class="mono">${esc(formatBrlStr(sim.renda_total_apos_protecao))}</strong></div>
          <div class="bar-track"><div class="bar-fill amber" style="width:${((vals[2] / maxVal) * 100).toFixed(1)}%"></div></div>
        </div>
      </div>

      ${
        sim.alertas_outros_programas.length
          ? `<div class="section-sub">Alertas de faixas em outros benefícios</div><ul class="program-sublist">${sim.alertas_outros_programas.map((a) => `<li>${esc(humanizeCitizenText(a))}</li>`).join("")}</ul>`
          : ""
      }
      <div class="program-legal">${esc(sim.base_legal)}</div>
    `;
  } catch (err) {
    renderErrorBox(target, err);
  }
}
