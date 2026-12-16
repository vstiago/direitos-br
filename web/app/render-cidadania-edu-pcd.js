/** Renderizadores de domínio: Educação Superior, Direitos PcD, Prioridades/Meia, Trânsito CTB e Regionais. */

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

export function syncEduGroupVisibility(mode) {
  document.querySelectorAll("[data-edu-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.eduGroup !== mode;
  });
}

export function renderEducacaoResults() {
  const target = el("educacao-results");
  if (!target) return;
  const modeEl = el("edu-mode");
  const mode = modeEl ? modeEl.value || "prouni_fies" : "prouni_fies";
  syncEduGroupVisibility(mode);

  try {
    if (mode === "prouni_fies") {
      const res = getDomainEngine("educacao_pcd_cidadania.js").evaluateProuniFies(
        appState.paramsBundle,
        {
          renda_familiar_bruta_mensal: el("edu-renda").value || "0.00",
          numero_membros_familia: Number(el("edu-membros").value || 1),
          media_enem: el("edu-enem").value || "0.00",
          nota_redacao: el("edu-redacao").value || "0.00",
          ano_enem: Number(el("edu-ano-enem").value || 2025),
          participou_como_treineiro: el("edu-treineiro").checked,
          perfil_escolar_prouni: el("edu-perfil-prouni").value,
          curso_licenciatura_ou_pedagogia: el("edu-licenciatura").checked,
          possui_diploma_superior: el("edu-diploma").checked,
          cadunico_ativo: el("edu-cadunico").checked,
          possui_contrato_fies_em_aberto: el("edu-fies-aberto").checked,
        },
        getSelectedRefDate(),
      );

      const prouniDesc =
        res.prouni_bolsa_percentual === 100
          ? res.prouni_dispensa_renda_professor
            ? "Bolsa 100% (Professor rede pública)"
            : "Bolsa Integral (100%)"
          : res.prouni_bolsa_percentual === 50
            ? "Bolsa Parcial (50%)"
            : "Não elegível";

      const fiesDesc =
        res.fies_modalidade === "fies_social"
          ? "FIES Social (até 100%, sem CPSA)"
          : res.fies_modalidade === "fies_regular"
            ? "FIES Regular"
            : "Não elegível";

      const motivosProuniHtml = res.prouni_motivos.length
        ? `<ul class="program-sublist">${res.prouni_motivos.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>`
        : "";
      const motivosFiesHtml = res.fies_motivos.length
        ? `<ul class="program-sublist">${res.fies_motivos.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>`
        : "";
      const passosHtml = res.proximos_passos.length
        ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>ProUni &amp; FIES / FIES Social</h2>
          ${statusBadge(res.prouni_status === "eligible" ? "eligible" : res.fies_status)}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box">
            <span class="kpi-label">Renda per capita</span>
            <span class="kpi-value">${esc(formatBrlStr(res.renda_per_capita))}</span>
          </div>
          <div class="kpi-box ${res.prouni_status === "eligible" ? "highlight" : ""}">
            <span class="kpi-label">ProUni</span>
            <span class="kpi-value">${esc(prouniDesc)}</span>
          </div>
          <div class="kpi-box ${res.fies_modalidade === "fies_social" ? "highlight" : ""}">
            <span class="kpi-label">FIES</span>
            <span class="kpi-value">${esc(fiesDesc)}</span>
          </div>
        </div>
        <div class="rule-row ${res.prouni_status === "eligible" ? "is-eligible" : ""}">
          <div class="program-head">
            <span class="program-name">ProUni (Programa Universidade para Todos)</span>
            ${statusBadge(res.prouni_status)}
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary)">${esc(prouniDesc)}</div>
          ${motivosProuniHtml}
        </div>
        <div class="rule-row ${res.fies_status === "eligible" ? "is-eligible" : ""}">
          <div class="program-head">
            <span class="program-name">FIES / FIES Social</span>
            ${statusBadge(res.fies_status)}
          </div>
          <div style="font-size:0.84rem;color:var(--ink-secondary)">${esc(fiesDesc)}</div>
          ${motivosFiesHtml}
        </div>
        ${alertasHtml}
        ${passosHtml}
        <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
      `;
    } else {
      const res = getDomainEngine("educacao_pcd_cidadania.js").evaluatePeDeMeiaLicenciaturas(
        appState.paramsBundle,
        {
          media_enem: el("pdm-lic-enem").value || "0.00",
          nota_redacao: el("pdm-lic-redacao").value || "0.00",
          participou_como_treineiro: el("pdm-lic-treineiro").checked,
          forma_ingresso: el("pdm-lic-ingresso").value,
          curso_licenciatura_presencial: el("pdm-lic-presencial").checked,
          duracao_curso_meses: Number(el("pdm-lic-duracao").value || 48),
          instituicao_habilitada_mec: el("pdm-lic-ies").checked,
        },
        getSelectedRefDate(),
      );
      const motivosHtml = res.motivos_inelegibilidade.length
        ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Restrição:</strong> ${esc(m)}</li>`).join("")}</ul>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      const passosHtml = res.proximos_passos.length
        ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>Pé-de-Meia Licenciaturas</h2>
          ${statusBadge(res.status)}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">Total mensal (até ${res.meses_beneficio_considerados}m)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.total_mensal))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Bolsa saque livre</span>
            <span class="kpi-value">${esc(formatBrlStr(res.bolsa_mensal_saque_livre))}/mês</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Poupança acumulada</span>
            <span class="kpi-value">${esc(formatBrlStr(res.total_poupanca_acumulada_curso))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Total do curso</span>
            <span class="kpi-value">${esc(formatBrlStr(res.total_acumulado_curso))}</span>
          </div>
        </div>
        ${motivosHtml}
        ${alertasHtml}
        ${passosHtml}
        <div class="program-legal">${res.legal_basis.map((b) => esc(b)).join(" · ")}</div>
      `;
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function syncPcdGroupVisibility(mode) {
  document.querySelectorAll("[data-pcd-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.pcdGroup !== mode;
  });
}

export function renderPcdResults() {
  const target = el("pcd-results");
  if (!target) return;
  const mode = el("pcd-mode") ? el("pcd-mode").value : "passe_livre";
  syncPcdGroupVisibility(mode);

  try {
    if (mode === "passe_livre") {
      const res = getDomainEngine("educacao_pcd_cidadania.js").evaluatePasseLivrePcd(
        appState.paramsBundle,
        {
          possui_deficiencia_pcd: el("pcd-pl-possui").checked,
          registro_referencia_pcd: el("pcd-pl-registro").checked,
          cadunico_ativo: el("pcd-pl-cadunico").checked,
          consta_api_renda_inss_ate_1sm: el("pcd-pl-api-inss").checked,
          renda_familiar_bruta_mensal: el("pcd-pl-renda").value || "0.00",
          membros_familia: Number(el("pcd-pl-membros").value || 1),
          modal_viagem: el("pcd-pl-modal").value || "rodoviario",
          precisa_acompanhante: el("pcd-pl-acompanhante").checked,
          atestado_acompanhante_medico_cfm: el("pcd-pl-atestado-cfm").checked,
          acompanhantes_cadastrados: Number(el("pcd-pl-qtd-acomp").value || 0),
          ja_possui_passe_livre_ativo: el("pcd-pl-ja-possui").checked,
        },
        getSelectedRefDate(),
      );

      const motivosHtml = res.motivos_inelegibilidade.length
        ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Restrição:</strong> ${esc(m)}</li>`).join("")}</ul>`
        : "";
      const pendenciasHtml = res.pendencias.length
        ? `<ul class="program-sublist">${res.pendencias.map((p) => `<li><strong>Pendência:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      const passosHtml = res.proximos_passos.length
        ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li><strong>Próximo passo:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>Passe Livre Interestadual Digital (PcD)</h2>
          ${statusBadge(res.status)}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">Renda per capita</span>
            <span class="kpi-value">${esc(formatBrlStr(res.renda_per_capita_estimada))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Limite legal (1 SM)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.limite_renda_per_capita))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Vagas / Reserva</span>
            <span class="kpi-value">${res.vagas_gratuitas_min_por_veiculo} mín · ${res.antecedencia_minima_reserva_horas}h antes</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Análise digital</span>
            <span class="kpi-value">Até ${res.prazo_analise_dias} dias</span>
          </div>
        </div>
        <div class="rule-row">
          <div class="program-head">
            <span class="program-name">Comprovação automática &amp; Acompanhante</span>
            <span class="program-amount">${res.acompanhante_direito_habilitado ? "Acompanhante habilitado (CFM)" : "Uso individual"}</span>
          </div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            CadÚnico/API INSS: <strong>${res.comprovacao_renda_via_cadunico_ou_inss ? "Sim" : "Pendente"}</strong> ·
            Modal: <strong>${esc(res.modal_viagem)}</strong> ·
            Cadastro de acompanhantes: até <strong>${res.max_acompanhantes_cadastrados}</strong> (máx. <strong>${res.max_acompanhantes_por_viagem}</strong> por trecho) ·
            Portal: <strong>${esc(res.portal_solicitacao)}</strong>
          </div>
        </div>
        ${motivosHtml}
        ${pendenciasHtml}
        ${alertasHtml}
        ${passosHtml}
        <div class="program-legal">${esc(res.legal_basis)}</div>
      `;
    } else if (mode === "veiculo_pcd") {
      const mesesUltimaRaw = el("pcd-veh-meses-ultima").value.trim();
      const res = getDomainEngine("educacao_pcd_cidadania.js").evaluateIsencaoVeiculoPcd(
        appState.paramsBundle,
        {
          tipo_deficiencia: el("pcd-veh-deficiencia").value || "fisica",
          grau_leve_ou_tea_nivel_1: el("pcd-veh-grau-leve").checked,
          tipo_condutor: el("pcd-veh-condutor").value || "condutor",
          possui_laudo_medico_pcd: el("pcd-veh-laudo").checked,
          preco_publico_veiculo: el("pcd-veh-preco").value || "0.00",
          custo_adaptacao_veicular: el("pcd-veh-adaptacao").value || "0.00",
          fabricacao_nacional: el("pcd-veh-nacional").checked,
          numero_portas: Number(el("pcd-veh-portas").value || 4),
          financiamento_bancario: el("pcd-veh-financ").checked,
          potencia_cv: Number(el("pcd-veh-cv").value || 110),
          ja_utilizou_isencao_iof: el("pcd-veh-iof-usado").checked,
          meses_desde_ultima_aquisicao_com_isencao:
            mesesUltimaRaw === "" ? null : Number(mesesUltimaRaw),
          teve_perda_total_ou_furto_veiculo_anterior: el("pcd-veh-perda-total").checked,
        },
        getSelectedRefDate(),
      );

      const icmsRefLabels = {
        isencao_total_ate_70k: "Referência nacional: isenção total ICMS (até R$ 70 mil)",
        isencao_parcial_ate_70k: "Referência nacional: isenção parcial até R$ 70 mil (veículo até R$ 120 mil)",
        fora_do_teto_nacional: "Acima do teto de referência do Convênio ICMS (R$ 120 mil)",
      };
      const motivosHtml = res.motivos_inelegibilidade.length
        ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Restrição federal:</strong> ${esc(m)}</li>`).join("")}</ul>`
        : "";
      const pendenciasHtml = res.pendencias.length
        ? `<ul class="program-sublist">${res.pendencias.map((p) => `<li><strong>Pendência:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      const passosHtml = res.proximos_passos.length
        ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li><strong>Próximo passo:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>Isenção de Veículo PcD (Federal × UF)</h2>
          ${statusBadge(res.status)}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">Parcela federal isenta</span>
            <span class="kpi-value">${esc(formatBrlStr(res.parcela_base_beneficio_federal_isenta))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Preço considerado</span>
            <span class="kpi-value">${esc(formatBrlStr(res.preco_veiculo_considerado))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Excedente CBS/IBS (2027)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.parcela_excedente_tributada_cbs_ibs))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">IOF Financiamento</span>
            <span class="kpi-value">${res.elegivel_isencao_iof ? "Isento (<= 127 cv)" : "Não aplicável"}</span>
          </div>
        </div>
        <div class="rule-row">
          <div class="program-head">
            <span class="program-name">Tributo Federal Uniforme (${esc(res.regime_federal)})</span>
            <span class="program-amount">${res.elegivel_tributo_federal ? "Enquadrado" : "Inelegível"}</span>
          </div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            <strong>Regime:</strong> ${esc(res.tributo_federal_principal)} ·
            <strong>Imposto Seletivo (LC 214):</strong> ${res.elegivel_isencao_imposto_seletivo ? "Zerado até R$ 200 mil" : "Regime IPI até 31/12/2026 ou inelegível"} ·
            <strong>Carta SISEN:</strong> validade ${res.validade_carta_autorizacao_dias} dias ·
            <strong>Carência:</strong> ${res.intervalo_aquisicao_anos} anos
          </div>
        </div>
        <div class="rule-row" style="border-left:4px solid var(--blue)">
          <div class="program-head">
            <span class="program-name">Separação Estadual / Distrital (ICMS e IPVA dependem da UF)</span>
            <span class="program-amount">${esc(icmsRefLabels[res.icms_referencia_enquadramento] || res.icms_referencia_enquadramento)}</span>
          </div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            ${esc(res.aviso_estadual_icms_ipva)}
          </div>
        </div>
        ${motivosHtml}
        ${pendenciasHtml}
        ${alertasHtml}
        ${passosHtml}
        <div class="program-legal">${esc(res.legal_basis)}</div>
      `;
    } else {
      const { evaluatePrioridadesMeiaEntrada } = getDomainEngine("mobilidade_cidadania.js");
      const res = evaluatePrioridadesMeiaEntrada(
        appState.paramsBundle,
        {
          idade_anos: Number(el("prio-idade").value || 0),
          pcd: el("prio-pcd").checked,
          tea_autismo: el("prio-tea").checked,
          gestante: el("prio-gestante").checked,
          lactante: el("prio-lactante").checked,
          crianca_de_colo: el("prio-colo").checked,
          obesidade: el("prio-obesidade").checked,
          mobilidade_reduzida: el("prio-mob-red").checked,
          doador_sangue: el("prio-doador").checked,
          dias_desde_doacao_sangue: Number(el("prio-dias-doacao").value || 0),
          doenca_grave_lei_7713: el("prio-doenca-grave").checked,
          vitima_violencia_domestica: el("prio-violencia").checked,
          estudante_com_cie: el("prio-estudante").checked,
          cadunico_ativo: el("prio-cadunico").checked,
          renda_familiar_mensal: el("prio-renda").value || "0.00",
          precisa_acompanhante: el("prio-acompanhante").checked,
          valor_ingresso_inteira: el("prio-ingresso").value || "0.00",
        },
        getSelectedRefDate(),
      );
      const prioLabels = {
        superprioridade_80_mais: "Superprioridade 80+",
        prioridade_legal_caput: "Prioridade Legal (Caput)",
        prioridade_doador_sangue: "Doador (120d · após caput)",
        fila_comum: "Fila comum",
      };
      const meiaValorTxt = res.elegivel_meia_entrada_federal
        ? `${esc(formatBrlStr(res.valor_meia_entrada))}${res.meia_entrada_acompanhante ? ` (2x acomp.: ${esc(formatBrlStr(res.valor_total_com_acompanhante))})` : ""}`
        : "Não enquadrada (federal)";
      const cotaTxt = res.elegivel_meia_entrada_federal
        ? res.sujeito_cota_40_pct
          ? "Sujeita à cota de 40%"
          : "Sem cota de 40% (Idoso 60+)"
        : "—";
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Atendimento presencial</span>
          <span class="kpi-value">${esc(prioLabels[res.nivel_prioridade_presencial] || res.nivel_prioridade_presencial)}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Meia-entrada (50%)</span>
          <span class="kpi-value">${meiaValorTxt} · ${cotaTxt}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Tramitação prioritária</span>
          <span class="kpi-value">${res.tem_prioridade_processual_judicial ? (res.tem_prioridade_administrativa_federal ? "Judicial + Admin. federal" : "Judicial (CPC art. 1.048)") : "Ordinária"}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Vaga especial / Ônibus 65+</span>
          <span class="kpi-value">${res.direito_vaga_estacionamento_especial ? esc(res.tipo_credencial_estacionamento) : "Sem credencial CDT"} · ${res.transporte_urbano_gratuito_federal ? "Urbano gratuito 65+" : "Sem gratuidade 65+"}</span>
        </div>
      `;
      const blocos = [];
      if (res.grupos_prioridade_presencial.length) {
        blocos.push(
          `<div><strong>Prioridade presencial (Lei 10.048 / 14.626):</strong> ${esc(res.grupos_prioridade_presencial.join(" · "))}</div>`,
        );
      }
      if (res.modalidades_meia_entrada.length) {
        blocos.push(
          `<div><strong>Meia-entrada (economia ${esc(formatBrlStr(res.economia_por_ingresso))}/ingresso):</strong> ${esc(res.modalidades_meia_entrada.join(" · "))}</div>`,
        );
      }
      if (res.fundamentos_tramitacao_prioritaria.length) {
        blocos.push(
          `<div><strong>Tramitação processual/adm.:</strong> ${esc(res.fundamentos_tramitacao_prioritaria.join(" · "))}</div>`,
        );
      }
      const extraHtml = blocos.length
        ? `<div class="rule-row" style="border-left:4px solid var(--blue)"><div class="program-head"><span class="program-name">Enquadramento Consolidado</span></div><div style="font-size:0.86rem;color:var(--ink-secondary)">${blocos.join("")}</div></div>`
        : "";
      renderMobilidadeCidadaniaCard(
        target,
        "Atendimento Prioritário, Meia-Entrada & Tramitação",
        res.nivel_prioridade_presencial,
        kpisHtml,
        res,
        extraHtml,
      );
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}

export function renderMobilidadeCidadaniaCard(target, title, badgeStatus, kpisHtml, res, extraHtml = "") {
  const alertsHtml = res.alertas.length
    ? `<ul class="program-sublist">${res.alertas.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
    : "";
  const prazosHtml = res.prazos.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Prazos Legais / Regulatórios</span></div><ul class="program-sublist">${res.prazos.map((p) => `<li><strong>${esc(p.descricao)}:</strong> ${esc(formatUnitPt(p.prazo_quantidade, p.unidade))}${p.data_limite ? ` · até ${esc(p.data_limite)}` : ""} <span class="mono" style="font-size:0.78rem">(${esc(p.base_legal)})</span></li>`).join("")}</ul></div>`
    : "";
  const passosHtml = res.passos_acao.length
    ? `<div class="rule-row"><div class="program-head"><span class="program-name">Onde e como agir (roteiro prático)</span></div><ul class="program-sublist">${res.passos_acao.map((s) => `<li><strong>${s.ordem}. ${esc(s.canal)}:</strong> ${esc(s.acao)}${s.url_oficial ? ` <a href="${esc(s.url_oficial)}" target="_blank" rel="noopener noreferrer">Canal oficial</a>` : ""}</li>`).join("")}</ul></div>`
    : "";
  const citacoesHtml = res.citacoes
    .map((c) => `${c.norma} (${c.dispositivo})`)
    .join(" · ");

  target.innerHTML = `
    <div class="sheet-header">
      <h2>${esc(title)}</h2>
      ${statusBadge(badgeStatus)}
    </div>
    <p style="margin:0 0 12px;color:var(--ink-primary);font-weight:500">${esc(res.resumo)}</p>
    <div class="kpi-strip">${kpisHtml}</div>
    ${extraHtml}
    ${prazosHtml}
    ${alertsHtml}
    ${passosHtml}
    <div class="program-legal">${esc(citacoesHtml)} · Tabela ${esc(res.versao_parametros)}</div>
    <p style="margin:8px 0 0;font-size:0.78rem;color:var(--ink-muted)">
      ${esc(res.aviso_legal || domainEngineCache.get("mobilidade_cidadania.js")?.AVISO_LEGAL_MOBILIDADE_CIDADANIA || AVISO_LEGAL)}
    </p>
  `;
}

export function syncRegionaisGroupVisibility(mode) {
  document.querySelectorAll("[data-regionais-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.regionaisGroup !== mode;
  });
}

export function renderRegionaisResults() {
  const target = el("regionais-results");
  if (!target) return;
  const mode = el("regionais-mode") ? el("regionais-mode").value : "cnh_social";
  syncRegionaisGroupVisibility(mode);

  try {
    if (mode === "cnh_social") {
      const res = getDomainEngine("educacao_pcd_cidadania.js").evaluateCnhSocial(
        appState.paramsBundle,
        {
          idade: Number(el("cnh-idade").value || 0),
          renda_familiar_bruta_mensal: el("cnh-renda").value || "0.00",
          membros_familia: Number(el("cnh-membros").value || 1),
          modalidade_pretendida: el("cnh-modalidade").value || "primeira_habilitacao_a_b",
          sabe_ler_e_escrever: el("cnh-alfabetizado").checked,
          cadunico_ativo: el("cnh-cadunico").checked,
          possui_cpf_regular: el("cnh-cpf-regular").checked,
          apto_exame_toxicologico: el("cnh-toxicologico").checked,
          edital_detran_uf_aberto: el("cnh-edital-uf").checked,
        },
        getSelectedRefDate(),
      );

      const motivosHtml = res.motivos_inelegibilidade.length
        ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Restrição federal:</strong> ${esc(m)}</li>`).join("")}</ul>`
        : "";
      const pendenciasHtml = res.pendencias.length
        ? `<ul class="program-sublist">${res.pendencias.map((p) => `<li><strong>Pendência:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      const passosHtml = res.proximos_passos.length
        ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li><strong>Próximo passo:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>CNH Social (Critério Federal × Edital Detran UF)</h2>
          ${statusBadge(res.status)}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">Piso federal CadÚnico</span>
            <span class="kpi-value">${res.elegivel_criterio_federal_base ? "Atendido" : "Não atendido"}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Renda per capita</span>
            <span class="kpi-value">${esc(formatBrlStr(res.renda_per_capita_estimada))} (teto ${esc(formatBrlStr(res.limite_per_capita_cadunico))})</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Teto familiar (3 SM)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.limite_familiar_total_cadunico))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Exame toxicológico</span>
            <span class="kpi-value">${res.exame_toxicologico_obrigatorio ? "Obrigatório (1ª A/B)" : "Não exigido nesta opção"}</span>
          </div>
        </div>
        <div class="rule-row" style="border-left:4px solid var(--blue)">
          <div class="program-head">
            <span class="program-name">Execução Estadual (Detran da UF)</span>
            <span class="program-amount">${res.edital_detran_uf_aberto ? "Edital UF confirmado" : "Aguardando confirmação de edital UF"}</span>
          </div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            ${esc(res.aviso_execucao_estadual)}
          </div>
        </div>
        ${motivosHtml}
        ${pendenciasHtml}
        ${alertasHtml}
        ${passosHtml}
        <div class="program-legal">${esc(res.legal_basis)}</div>
      `;
    } else if (mode === "seguro_defeso") {
      const diasRelRaw = el("defeso-dias-rel").value.trim();
      const res = getDomainEngine("educacao_pcd_cidadania.js").evaluateSeguroDefeso(
        appState.paramsBundle,
        {
          pescador_artesanal_exclusivo: el("defeso-exclusivo").checked,
          rgp_ativo_homologado_meses: Number(el("defeso-rgp-meses").value || 0),
          meses_comprovacao_venda_ou_gps_12m: Number(el("defeso-vendas-meses").value || 0),
          meses_duracao_defeso_estimada: Number(el("defeso-duracao").value || 4),
          dias_relativos_ao_inicio_defeso: diasRelRaw === "" ? null : Number(diasRelRaw),
          cadunico_ativo: el("defeso-cadunico").checked,
          biometria_regular: el("defeso-biometria").checked,
          reap_regular: el("defeso-reap").checked,
          municipio_coberto_pelo_defeso: el("defeso-municipio").checked,
          calendario_defeso_uf_confirmado: el("defeso-calendario-uf").checked,
          recebe_outro_beneficio_continuado: el("defeso-outro-ben").checked,
          beneficio_cumulavel_pensao_ou_acidente: el("defeso-ben-cumulavel").checked,
          possui_outra_fonte_renda: el("defeso-outra-renda").checked,
        },
        getSelectedRefDate(),
      );

      const motivosHtml = res.motivos_inelegibilidade.length
        ? `<ul class="program-sublist">${res.motivos_inelegibilidade.map((m) => `<li><strong>Restrição federal:</strong> ${esc(m)}</li>`).join("")}</ul>`
        : "";
      const pendenciasHtml = res.pendencias.length
        ? `<ul class="program-sublist">${res.pendencias.map((p) => `<li><strong>Pendência:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";
      const alertasHtml = res.alerts.length
        ? `<ul class="program-sublist">${res.alerts.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`
        : "";
      const passosHtml = res.proximos_passos.length
        ? `<ul class="program-sublist">${res.proximos_passos.map((p) => `<li><strong>Próximo passo:</strong> ${esc(p)}</li>`).join("")}</ul>`
        : "";

      target.innerHTML = `
        <div class="sheet-header">
          <h2>Seguro-Defeso (Pescador Artesanal · MTE)</h2>
          ${statusBadge(res.status)}
        </div>
        <div class="kpi-strip">
          <div class="kpi-box highlight">
            <span class="kpi-label">Total estimado</span>
            <span class="kpi-value">${esc(formatBrlStr(res.valor_total_estimado))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Valor da parcela (1 SM)</span>
            <span class="kpi-value">${esc(formatBrlStr(res.valor_parcela_mensal))}</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Parcelas no período</span>
            <span class="kpi-value">${res.parcelas_estimadas} / ${res.max_parcelas_anuais} máx.</span>
          </div>
          <div class="kpi-box">
            <span class="kpi-label">Janela do pedido</span>
            <span class="kpi-value">${res.dentro_janela_requerimento ? "Dentro (-30d a +90d)" : "Fora da janela"}</span>
          </div>
        </div>
        <div class="rule-row" style="border-left:4px solid var(--blue)">
          <div class="program-head">
            <span class="program-name">Calendário Regional (Defeso / Piracema) · ${esc(res.orgao_gestor)}</span>
            <span class="program-amount">${res.calendario_defeso_uf_confirmado ? "Portaria UF confirmada" : "Portaria UF/bacia não confirmada"}</span>
          </div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            ${esc(res.aviso_calendario_regional)}
          </div>
        </div>
        ${motivosHtml}
        ${pendenciasHtml}
        ${alertasHtml}
        ${passosHtml}
        <div class="program-legal">${esc(res.legal_basis)}</div>
      `;
    } else {
      const { evaluateTransitoCtb } = getDomainEngine("mobilidade_cidadania.js");
      const diasNpRaw = el("ctb-dias-np").value.trim();
      const res = evaluateTransitoCtb(
        appState.paramsBundle,
        {
          gravidade_infracao: el("ctb-gravidade").value || "media",
          fator_multiplicador: Number(el("ctb-fator").value || 1),
          infracao_autossuspensiva: el("ctb-autossuspensiva").checked,
          pontos_acumulados_12m: Number(el("ctb-pontos-12m").value || 0),
          qtd_gravissimas_12m: Number(el("ctb-qtd-gravissimas").value || 0),
          qtd_medias_12m: Number(el("ctb-qtd-medias").value || 0),
          exerce_atividade_remunerada_ear: el("ctb-ear").checked,
          cnh_provisoria_ppd: el("ctb-ppd").checked,
          sem_outras_infracoes_12m: el("ctb-sem-outras").checked,
          adesao_sne_cdt: el("ctb-sne-cdt").checked,
          orgao_autuador_aderente_sne: el("ctb-orgao-sne").checked,
          dias_expedicao_na: Number(el("ctb-dias-na").value || 0),
          apresentou_defesa_previa: el("ctb-defesa-previa").checked,
          dias_expedicao_np: diasNpRaw === "" ? null : Number(diasNpRaw),
        },
        getSelectedRefDate(),
      );
      const kpisHtml = `
        <div class="kpi-box highlight">
          <span class="kpi-label">Multa cheia / 20% / SNE 40%</span>
          <span class="kpi-value">${esc(formatBrlStr(res.valor_multa_cheio))} · ${esc(formatBrlStr(res.valor_com_desconto_20))} · ${esc(formatBrlStr(res.valor_com_desconto_40_sne))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Economia SNE 40%</span>
          <span class="kpi-value">${esc(formatBrlStr(res.economia_sne_40))}</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Pontos / Teto CNH (20/30/40)</span>
          <span class="kpi-value">${res.pontos_apos_infracao}/${res.teto_pontos_cnh} pts (margem ${res.margem_pontos_restante})</span>
        </div>
        <div class="kpi-box">
          <span class="kpi-label">Risco CNH / PPD / EAR</span>
          <span class="kpi-value">${res.risco_suspensao_cnh || res.risco_perda_ppd ? (res.risco_perda_ppd ? "Risco PPD" : "Risco suspensão") : res.elegivel_reciclagem_preventiva_ear ? "Reciclagem EAR 30–39" : "Sem bloqueio"}</span>
        </div>
      `;
      const extraHtml = `
        <div class="rule-row" style="border-left:4px solid var(--blue)">
          <div class="program-head">
            <span class="program-name">Defesa, Art. 267 CTB &amp; Decadência</span>
            <span class="program-amount">${res.decadencia_notificacao_autuacao || res.decadencia_notificacao_penalidade ? "Decadência configurada" : `Prazo NP: ${res.prazo_limite_np_dias}d`}</span>
          </div>
          <div style="font-size:0.86rem;color:var(--ink-secondary)">
            <strong>Art. 267 (advertência obrigatória):</strong> ${res.elegivel_advertencia_obrigatoria_art267 ? "Elegível (leve/média s/ infrações 12m)" : "Não aplicável"} ·
            <strong>Decadência NA (>30d):</strong> ${res.decadencia_notificacao_autuacao ? "Sim (arquivamento art. 281 II)" : "No prazo"} ·
            <strong>Decadência NP (>${res.prazo_limite_np_dias}d):</strong> ${res.decadencia_notificacao_penalidade ? "Sim (art. 282 § 6º)" : "No prazo ou sem NP"}
          </div>
        </div>
      `;
      renderMobilidadeCidadaniaCard(
        target,
        "Trânsito (CTB) — Multas, Pontos CNH, Art. 267 & SNE 40%",
        res.estrategia_recomendada,
        kpisHtml,
        res,
        extraHtml,
      );
    }
  } catch (err) {
    renderErrorBox(target, err);
  }
}
