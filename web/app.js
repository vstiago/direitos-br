import {
  AVISO_LEGAL,
  evaluateAbonoSalarial,
  evaluateAcredita,
  evaluateBpcLoas,
  evaluateCnhSocial,
  evaluateComparadorCltPj,
  evaluateDecimoTerceiro,
  evaluateFerias,
  evaluateFgtsSaqueAniversario,
  evaluateIncapacidadeTemporaria,
  evaluateInssRetirement,
  evaluateIsencaoVeiculoPcd,
  evaluateMcmv,
  evaluateMei,
  evaluateMoveBrasil,
  evaluatePaa,
  evaluatePasseLivrePcd,
  evaluatePeDeMeiaLicenciaturas,
  evaluatePensaoMorte,
  evaluatePronaf,
  evaluateProuniFies,
  evaluateReformaCasaBrasil,
  evaluateRescisaoClt,
  evaluateSalarioLiquido,
  evaluateSalarioMaternidade,
  evaluateSeguroDefeso,
  evaluateSeguroDesemprego,
  formatBrlStr,
  loadParams,
  runCheckup,
  simulateBolsaFamiliaJobTransition,
} from "./engine.js";
import { createSharedStateStore } from "./shared-state.js";
import { createQrSvgElement } from "./qrcode.js";
import { encodeShareFragment, parseShareFragment } from "./share-state.js";
import { initEcoPrefs } from "./vendor/ecobr/prefs.js";
import { createCommandPalette } from "./vendor/ecobr/eco-shell.js";
import {
  compareScenarios,
  createScenarioSnapshot,
  renderCompareTable,
} from "./vendor/ecobr/compare-core.js";
import {
  buildPlainTextSummary,
  buildProtocolDraft,
  collectPanelParameters,
  downloadDireitosShareCardPng,
  mountReportToolbar,
  populatePrintDossier,
} from "./report-tools.js";

let safeSessionStorage = null;
try {
  safeSessionStorage = typeof window !== "undefined" ? window.sessionStorage : null;
} catch {
  safeSessionStorage = null;
}
const sharedStore = createSharedStateStore({ storage: safeSessionStorage });
let isProgrammaticUpdate = false;
let includeQrOnPrint = true;
const defaultFormSnapshot = new Map();

const APP_BASE_URL = new URL("./", import.meta.url);

const domainEngineCache = new Map();
const domainEnginePromises = new Map();
const domainBundlePromises = new Map();

const BUNDLE_ERROR_LABELS = {
  consumidor: "parâmetros de consumidor",
  saude: "parâmetros de saúde SUS",
  financeiro: "parâmetros financeiros",
  tributario: "parâmetros tributários",
  justica: "parâmetros de justiça",
};

function loadDomainEngine(filename) {
  if (domainEngineCache.has(filename)) {
    return Promise.resolve(domainEngineCache.get(filename));
  }
  if (!domainEnginePromises.has(filename)) {
    const promise = import(new URL(`engines/${filename}`, APP_BASE_URL))
      .then((mod) => {
        domainEngineCache.set(filename, mod);
        return mod;
      })
      .catch((err) => {
        domainEnginePromises.delete(filename);
        throw err;
      });
    domainEnginePromises.set(filename, promise);
  }
  return domainEnginePromises.get(filename);
}

function getDomainEngine(filename) {
  const mod = domainEngineCache.get(filename);
  if (!mod) {
    throw new Error(`Módulo '${filename}' ainda não carregado.`);
  }
  return mod;
}

function getCachedBundle(name) {
  if (name === "consumidor") return consumidorBundle;
  if (name === "saude") return saudeBundle;
  if (name === "financeiro") return financeiroBundle;
  if (name === "tributario") return tributarioBundle;
  if (name === "justica") return justicaBundle;
  return null;
}

function setCachedBundle(name, data) {
  if (name === "consumidor") consumidorBundle = data;
  else if (name === "saude") saudeBundle = data;
  else if (name === "financeiro") financeiroBundle = data;
  else if (name === "tributario") tributarioBundle = data;
  else if (name === "justica") justicaBundle = data;
}

function loadDomainBundle(name) {
  const existing = getCachedBundle(name);
  if (existing) return Promise.resolve(existing);
  if (!domainBundlePromises.has(name)) {
    const promise = fetch(new URL(`data/${name}.json`, APP_BASE_URL))
      .then((resp) => {
        if (!resp.ok) {
          throw new Error(
            `Falha ao carregar ${BUNDLE_ERROR_LABELS[name] || name} (HTTP ${resp.status}).`,
          );
        }
        return resp.json();
      })
      .then((data) => {
        setCachedBundle(name, data);
        return data;
      })
      .catch((err) => {
        domainBundlePromises.delete(name);
        throw err;
      });
    domainBundlePromises.set(name, promise);
  }
  return domainBundlePromises.get(name);
}

function getRequiredResourcesForCalc(calcKey, submodeValue) {
  const sub = String(submodeValue || "");
  if (calcKey === "tab-btn-mcmv" && (sub === "inquilinato" || sub === "distrato")) {
    return { engines: ["contratos_trabalho.js"], bundles: [] };
  }
  if (
    calcKey === "tab-btn-clt" &&
    (sub === "empregado_domestico" || sub === "adicionais_clt")
  ) {
    return { engines: ["contratos_trabalho.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-pcd" && sub === "prioridades_meia_entrada") {
    return { engines: ["mobilidade_cidadania.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-regionais" && sub === "transito_ctb") {
    return { engines: ["mobilidade_cidadania.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-consumidor") {
    if (sub === "antt") {
      return { engines: ["mobilidade_cidadania.js"], bundles: [] };
    }
    return { engines: ["consumidor.js"], bundles: ["consumidor"] };
  }
  if (calcKey === "tab-btn-saude") {
    return { engines: ["saude.js"], bundles: ["saude"] };
  }
  if (calcKey === "tab-btn-financeiro") {
    return { engines: ["financeiro.js"], bundles: ["financeiro"] };
  }
  if (calcKey === "tab-btn-tributario") {
    return { engines: ["tributario.js"], bundles: ["tributario"] };
  }
  if (calcKey === "tab-btn-justica") {
    return { engines: ["justica.js"], bundles: ["justica"] };
  }
  return { engines: [], bundles: [] };
}

function hasRequiredResources(req) {
  return (
    req.engines.every((file) => domainEngineCache.has(file)) &&
    req.bundles.every((name) => Boolean(getCachedBundle(name)))
  );
}

function ensureResources(req) {
  const tasks = [
    ...req.engines.map((file) => loadDomainEngine(file)),
    ...req.bundles.map((name) => loadDomainBundle(name)),
  ];
  return tasks.length ? Promise.all(tasks) : Promise.resolve([]);
}

const DEFAULT_PAGE_TITLE = "direitos-br — Calculadora de Direitos Sociais";
const DEFAULT_HERO_H1 = "Calcule seus direitos sociais, trabalhistas e do consumidor";
const DEFAULT_HERO_SUBTITLE =
  "46 simuladores gratuitos com regras federais 2026/2027 para família, trabalho, moradia, SUS, bancos, impostos e justiça — sem cadastro.";

const PARAM_BAR_PANELS = new Set([
  "panel-familia",
  "panel-emprego",
  "panel-seguro",
  "panel-abono",
  "panel-inss",
  "panel-irrf",
  "panel-clt",
  "panel-mei",
  "panel-tributario",
]);

function getPathnameSlug() {
  if (typeof window === "undefined") return "";
  const basePath = APP_BASE_URL.pathname;
  const curPath = window.location.pathname || "/";
  if (!curPath.startsWith(basePath)) return "";
  const rel = curPath.slice(basePath.length).replace(/\/index\.html$/, "").replace(/^\/+|\/+$/g, "");
  if (!rel || rel.includes("/")) return "";
  return rel.toLowerCase();
}

const STATUS_LABELS = {
  eligible: "Elegível",
  elegivel: "Elegível",
  already_receiving: "Já recebe",
  eligible_pending_cadunico: "Pendente CadÚnico",
  eligible_pending_documentation: "Pendente doc./RAIS",
  potentially_eligible_judicial: "Potencial via judicial",
  ineligible: "Não elegível",
  nao_elegivel: "Não elegível",
  aguardando_vigencia: "Aguardando vigência (2027)",
  atencao_procedimento: "Atenção ao procedimento",
  nao_aplicavel: "Não aplicável",
  direito_configurado: "Direito configurado",
  pendente_prazo_fornecedor: "Dentro do prazo / carência",
  pendente_analise_ou_prazo: "Em análise / prazo",
  elegivel_com_ressalvas: "Elegível com ressalvas",
  prazo_expirado_ou_nao_aplicavel: "Prazo expirado / não aplicável",
  requer_documentacao: "Requer documentação / protocolo",
  fora_do_elenco_ou_criterio: "Fora do elenco / critério",
  fora_do_prazo_ou_limite: "Fora do prazo / limite",
  orientacao_preventiva: "Orientação preventiva",
  via_judicial_excepcional: "Via judicial excepcional (STF)",
  alerta_irregularidade: "Alerta de irregularidade",
  alerta_abusividade: "Cláusula / multa abusiva",
  tolerancia_em_curso: "Dentro da tolerância (180d)",
  enquadramento_domestico: "Enquadramento doméstico (DAE)",
  alerta_diarista: "Perfil diarista (<= 2d/sem)",
  abaixo_salario_minimo: "Abaixo do salário mínimo",
  calculado: "Calculado",
  estabilidade_legal: "Estabilidade provisória legal",
  verificar_cct: "Verificar norma coletiva (CCT)",
  informativo: "Informativo",
  alerta_cobranca_ou_prazo: "Alerta de cobrança ou prazo",
  arquivamento_decadencia: "Arquivamento por decadência",
  conversao_advertencia_art267: "Conversão obrigatória (Art. 267 CTB)",
  defesa_ou_recurso_preservar_cnh: "Defesa/recurso para preservar CNH",
  reciclagem_preventiva_ear: "Reciclagem preventiva EAR (30–39 pts)",
  avaliar_sne_40_sem_recurso: "Avaliar SNE 40% (sem recurso)",
  pagamento_20_ou_defesa: "Desconto 20% ou defesa",
  superprioridade_80_mais: "Superprioridade (80+ anos)",
  prioridade_legal_caput: "Prioridade legal (caput)",
  prioridade_doador_sangue: "Prioridade doador (120 dias)",
  fila_comum: "Fila comum (prioridade ordinária)",
};

const DEMO_CASES = {
  caso1: {
    cadunico_inscrito: true,
    cadunico_meses_desde_atualizacao: 6,
    cadunico_em_averiguacao: false,
    cpf_responsavel_regular: true,
    indigena_ou_quilombola: false,
    recebe_bolsa_familia_atualmente: false,
    bolsa_familia_valor_atual: "0.00",
    bolsa_familia_coorte_protecao: "post_2025_07",
    meses_em_regra_protecao: 0,
    saiu_bolsa_familia_ha_meses: null,
    despesas_medicas_continuas_nao_supridas: "0.00",
    consumo_energia_kwh_mes: 75,
    consumo_agua_m3_mes: 12,
    situacao_rua: false,
    membros: [
      { idade: 31, renda_mensal: "400.00", pessoa_que_menstrua: true },
      {
        idade: 17,
        renda_mensal: "0.00",
        estudante_ensino_medio_publico: true,
        modalidade_ensino_medio: "regular",
        ano_ensino_medio: 3,
      },
      { idade: 4, renda_mensal: "0.00" },
      { idade: 0, idade_meses: 4, renda_mensal: "0.00" },
    ],
  },
  caso2: {
    cadunico_inscrito: true,
    cadunico_meses_desde_atualizacao: 10,
    cadunico_em_averiguacao: false,
    cpf_responsavel_regular: true,
    indigena_ou_quilombola: false,
    recebe_bolsa_familia_atualmente: true,
    bolsa_familia_valor_atual: "749.00",
    bolsa_familia_coorte_protecao: "post_2025_07",
    meses_em_regra_protecao: 0,
    saiu_bolsa_familia_ha_meses: null,
    despesas_medicas_continuas_nao_supridas: "250.00",
    consumo_energia_kwh_mes: null,
    consumo_agua_m3_mes: null,
    situacao_rua: false,
    membros: [
      { idade: 67, renda_mensal: "0.00" },
      { idade: 35, renda_mensal: "650.00" },
      { idade: 10, renda_mensal: "0.00" },
    ],
  },
  caso3: {
    cadunico_inscrito: true,
    cadunico_meses_desde_atualizacao: 3,
    cadunico_em_averiguacao: false,
    cpf_responsavel_regular: true,
    indigena_ou_quilombola: false,
    recebe_bolsa_familia_atualmente: true,
    bolsa_familia_valor_atual: "691.00",
    bolsa_familia_coorte_protecao: "post_2025_07",
    meses_em_regra_protecao: 0,
    saiu_bolsa_familia_ha_meses: null,
    despesas_medicas_continuas_nao_supridas: "0.00",
    consumo_energia_kwh_mes: null,
    consumo_agua_m3_mes: null,
    situacao_rua: false,
    membros: [
      {
        idade: 28,
        renda_mensal: "0.00",
        pcd: true,
        recebe_bpc: true,
        proposta_emprego_formal_salario: "1900.00",
      },
      { idade: 26, renda_mensal: "0.00" },
      { idade: 5, renda_mensal: "0.00" },
    ],
  },
};

let paramsBundle = null;
let consumidorBundle = null;
let saudeBundle = null;
let financeiroBundle = null;
let tributarioBundle = null;
let justicaBundle = null;
let membersState = [];
let householdFallback = DEMO_CASES.caso1;

function el(id) {
  return document.getElementById(id);
}

const HTML_ESCAPE_MAP = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => HTML_ESCAPE_MAP[ch]);
}

function humanizeCitizenText(value) {
  return String(value ?? "")
    .replace(/\((coorte post_2025_07)\)/gi, "(regra atual)")
    .replace(/\((coorte pre_2025_07)\)/gi, "(regra anterior a jul/2025)")
    .replace(/\(coorte post_2025_07,\s*/gi, "(regra atual, ")
    .replace(/\(coorte pre_2025_07,\s*/gi, "(regra anterior a jul/2025, ")
    .replace(/\b(?:CBAF|CESAF|CEAF)\s*[—–-]\s*/g, "")
    .replace(/\bCEAF\s+(Grupo\s+[0-9A-Za-z/]+)\b/g, "Alto Custo $1")
    .replace(/\s*\((?:CBAF|CESAF|CEAF)\b([^)]*)\)/g, (_, rest) =>
      rest && rest.trim() ? ` (${rest.replace(/^\s*[—–-]\s*/, "").trim()})` : "",
    )
    .replace(/\bno\s+CEAF\b/g, "na Farmácia de Alto Custo")
    .replace(/\bdo\s+CEAF\b/g, "da Farmácia de Alto Custo")
    .replace(/\bpara\s+o\s+CEAF\b/g, "para a Farmácia de Alto Custo")
    .replace(/\bprocesso\s+CEAF\b/gi, "processo da Farmácia de Alto Custo")
    .replace(/\bCEAF estadual\b/gi, "Farmácia de Alto Custo estadual")
    .replace(/\bCEAF\b/g, "Farmácia de Alto Custo")
    .replace(/\bCBAF\b/g, "Posto de Saúde (UBS)")
    .replace(/\bCESAF\b/g, "Programa Especial do Ministério da Saúde")
    .replace(/\bRENAME\s*[—–-]\s*/g, "")
    .replace(/(^|\s)(na|da|à)\s+RENAME\/PCDT\b/g, "$1$2 lista oficial e protocolo do SUS")
    .replace(/(^|\s)(na|da|à)\s+RENAME\b/g, "$1$2 lista oficial do SUS")
    .replace(/\bRENAME\/PCDT\b/g, "lista oficial e protocolo do SUS")
    .replace(/\bRENAME\/SUS\b/g, "lista oficial do SUS")
    .replace(/\bRENAME\b/g, "lista oficial do SUS");
}

function renderErrorBox(target, err) {
  if (!target) return;
  const box = document.createElement("div");
  box.className = "error-box";
  box.textContent = err instanceof Error ? err.message : String(err ?? "Erro inesperado.");
  target.replaceChildren(box);
}

function statusBadge(status) {
  const label = STATUS_LABELS[status] ?? status;
  return `<span class="status-badge status-${esc(status)}">${esc(label)}</span>`;
}

function getSelectedRefDate() {
  return el("ref-date-select")?.value || "2026-11-01";
}

function renderParamBanner() {
  const banner = el("param-banner");
  if (!paramsBundle || !banner) return;
  const { params } = loadParams(paramsBundle, getSelectedRefDate());
  const sm = params.salario_minimo;
  const bf = params.bolsa_familia;
  const provBadge = params.meta.provisional
    ? `<span class="param-pill is-provisional">Tabela PROVISÓRIA (${esc(params.meta.version)})</span>`
    : `<span class="param-pill">Vigência: <strong>${esc(params.meta.version)}</strong> (desde ${esc(params.meta.effective_from)})</span>`;

  banner.innerHTML = `
    ${provBadge}
    <span class="param-pill">SM: <strong class="mono">${esc(formatBrlStr(sm.valor))}</strong></span>
    <span class="param-pill">1/4 SM (BPC): <strong class="mono">${esc(formatBrlStr(sm.um_quarto))}</strong></span>
    <span class="param-pill">1/2 SM: <strong class="mono">${esc(formatBrlStr(sm.meio))}</strong></span>
    <span class="param-pill">Piso Bolsa Família: <strong class="mono">${esc(formatBrlStr(bf.piso_familiar))}</strong></span>
  `;
}

function createDefaultMember() {
  return {
    idade: 30,
    idade_meses: null,
    renda_mensal: "0.00",
    renda_aprendiz_ou_estagio: "0.00",
    pcd: false,
    gestante: false,
    nutriz: false,
    recebe_bpc: false,
    recebe_aposentadoria_ate_1sm: false,
    recebe_auxilio_inclusao: false,
    estudante_ensino_medio_publico: false,
    modalidade_ensino_medio: "nenhuma",
    ano_ensino_medio: null,
    frequencia_escolar_adequada: true,
    doador_medula_ossea: false,
    pessoa_que_menstrua: false,
    usa_aparelho_medico_eletrico: false,
    proposta_emprego_formal_salario: null,
    cpf_regular: true,
  };
}

function loadDemoCase(caseKey) {
  const src = DEMO_CASES[caseKey];
  if (!src) return;
  householdFallback = src;
  const setVal = (id, val) => {
    const node = el(id);
    if (node) node.value = val;
  };
  const setChk = (id, val) => {
    const node = el(id);
    if (node) node.checked = Boolean(val);
  };
  const prevProgrammatic = isProgrammaticUpdate;
  isProgrammaticUpdate = true;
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

    membersState = src.membros.map((m) => ({ ...createDefaultMember(), ...m }));
    renderMembersEditor();
  } finally {
    isProgrammaticUpdate = prevProgrammatic;
  }
  recomputeAll();
}

function renderMembersEditor() {
  const container = el("members-container");
  if (!container) return;
  container.innerHTML = membersState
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
            membersState.length > 1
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

function readHouseholdFromDom() {
  const membersSource = membersState.length ? membersState : householdFallback.membros || [];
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
      cadunico_inscrito: Boolean(householdFallback.cadunico_inscrito),
      cadunico_meses_desde_atualizacao: Number(
        householdFallback.cadunico_meses_desde_atualizacao || 0,
      ),
      cadunico_em_averiguacao: Boolean(householdFallback.cadunico_em_averiguacao),
      cpf_responsavel_regular: Boolean(householdFallback.cpf_responsavel_regular),
      indigena_ou_quilombola: Boolean(householdFallback.indigena_ou_quilombola),
      recebe_bolsa_familia_atualmente: Boolean(householdFallback.recebe_bolsa_familia_atualmente),
      bolsa_familia_valor_atual: householdFallback.bolsa_familia_valor_atual || "0.00",
      bolsa_familia_coorte_protecao:
        householdFallback.bolsa_familia_coorte_protecao || "post_2025_07",
      meses_em_regra_protecao: Number(householdFallback.meses_em_regra_protecao || 0),
      saiu_bolsa_familia_ha_meses: householdFallback.saiu_bolsa_familia_ha_meses ?? null,
      despesas_medicas_continuas_nao_supridas:
        householdFallback.despesas_medicas_continuas_nao_supridas || "0.00",
      consumo_energia_kwh_mes: householdFallback.consumo_energia_kwh_mes ?? null,
      consumo_agua_m3_mes: householdFallback.consumo_agua_m3_mes ?? null,
      situacao_rua: Boolean(householdFallback.situacao_rua),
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

function renderFamiliaResults() {
  const target = el("familia-results");
  if (!target) return;
  try {
    const profile = readHouseholdFromDom();
    const refDate = getSelectedRefDate();
    const report = runCheckup(paramsBundle, profile, refDate);
    const bpcDetail = evaluateBpcLoas(paramsBundle, profile, refDate);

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

function renderEmpregoResults() {
  const target = el("emprego-results");
  if (!target) return;
  try {
    const profile = readHouseholdFromDom();
    const refDate = getSelectedRefDate();
    const salario = el("emp-salario").value || "0.00";
    const coorteOverride = el("emp-coorte").value || null;
    const sim = simulateBolsaFamiliaJobTransition(
      paramsBundle,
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

function renderSeguroResults() {
  const target = el("seguro-results");
  if (!target) return;
  try {
    const res = evaluateSeguroDesemprego(
      paramsBundle,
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

function renderAbonoResults() {
  const target = el("abono-results");
  if (!target) return;
  try {
    const res = evaluateAbonoSalarial(
      paramsBundle,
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

function syncInssGroupVisibility(mode) {
  document.querySelectorAll("[data-inss-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.inssGroup !== mode;
  });
}

function renderInssResults() {
  const target = el("inss-results");
  if (!target) return;
  const modeEl = el("inss-mode");
  const mode = modeEl ? modeEl.value || "aposentadoria" : "aposentadoria";
  syncInssGroupVisibility(mode);

  try {
    if (mode === "aposentadoria") {
      const t19 = el("inss-tempo-2019").value.trim();
      const mediaRaw = el("inss-media").value.trim();
      const res = evaluateInssRetirement(
        paramsBundle,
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
      const res = evaluateIncapacidadeTemporaria(
        paramsBundle,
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
      const res = evaluateSalarioMaternidade(
        paramsBundle,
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
      const res = evaluatePensaoMorte(
        paramsBundle,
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

function syncCampoGroupVisibility(mode) {
  document.querySelectorAll("[data-campo-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.campoGroup !== mode;
  });
}

function renderPronafOnlyResults(target) {
  try {
    const res = evaluatePronaf(
      paramsBundle,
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

function renderPaaResults(target) {
  try {
    const res = evaluatePaa(
      paramsBundle,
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

function renderPronafResults() {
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

function syncCreditoGroupVisibility(mode) {
  document.querySelectorAll("[data-credito-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.creditoGroup !== mode;
  });
}

function syncMovePerfilCompatibility() {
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

function renderCreditoResults() {
  const target = el("credito-results");
  const modeEl = el("credito-mode");
  if (!target || !modeEl) return;

  const mode = modeEl.value || "acredita";
  syncCreditoGroupVisibility(mode);

  try {
    if (mode === "acredita") {
      const selicRaw = (el("acr-selic").value || "").trim();
      const res = evaluateAcredita(
        paramsBundle,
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
      const res = evaluateMoveBrasil(
        paramsBundle,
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

function syncMoradiaGroupVisibility(mode) {
  document.querySelectorAll("[data-moradia-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.moradiaGroup !== mode;
  });
}

function renderReformaCasaBrasilResults(target) {
  try {
    const res = evaluateReformaCasaBrasil(
      paramsBundle,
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

function renderInquilinatoResults(target) {
  try {
    const { evaluateInquilinato } = getDomainEngine("contratos_trabalho.js");
    const res = evaluateInquilinato(
      paramsBundle,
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

function renderDistratoResults(target) {
  try {
    const { evaluateDistratoImovel } = getDomainEngine("contratos_trabalho.js");
    const res = evaluateDistratoImovel(
      paramsBundle,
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

function renderMcmvResults() {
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

    const res = evaluateMcmv(paramsBundle, inputPayload, getSelectedRefDate());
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

function renderIrrfResults() {
  const target = el("irrf-results");
  if (!target) return;

  try {
    const depsSf = Number(el("irrf-dependentes-sf")?.value || 0);
    const res = evaluateSalarioLiquido(
      paramsBundle,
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

function syncCltGroupVisibility(mode) {
  document.querySelectorAll("[data-clt-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.cltGroup !== mode;
  });
}

function renderEmpregadoDomesticoResults(target) {
  try {
    const { evaluateEmpregadoDomestico } = getDomainEngine("contratos_trabalho.js");
    const res = evaluateEmpregadoDomestico(
      paramsBundle,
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

function renderAdicionaisCltResults(target) {
  try {
    const { evaluateAdicionaisClt } = getDomainEngine("contratos_trabalho.js");
    const res = evaluateAdicionaisClt(
      paramsBundle,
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

function renderCltResults() {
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
      const res = evaluateRescisaoClt(
        paramsBundle,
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
      const res = evaluateFerias(
        paramsBundle,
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
      const res = evaluateDecimoTerceiro(
        paramsBundle,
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
      const res = evaluateFgtsSaqueAniversario(
        paramsBundle,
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

function syncMeiGroupVisibility(mode) {
  document.querySelectorAll("[data-mei-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.meiGroup !== mode;
  });
}

function renderMeiPjResults() {
  const target = el("mei-results");
  const modeEl = el("mei-mode");
  if (!target || !modeEl) return;

  const mode = modeEl.value || "mei";
  syncMeiGroupVisibility(mode);

  try {
    if (mode === "mei") {
      const res = evaluateMei(
        paramsBundle,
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
      const res = evaluateComparadorCltPj(
        paramsBundle,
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

function syncEduGroupVisibility(mode) {
  document.querySelectorAll("[data-edu-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.eduGroup !== mode;
  });
}

function renderEducacaoResults() {
  const target = el("educacao-results");
  if (!target) return;
  const modeEl = el("edu-mode");
  const mode = modeEl ? modeEl.value || "prouni_fies" : "prouni_fies";
  syncEduGroupVisibility(mode);

  try {
    if (mode === "prouni_fies") {
      const res = evaluateProuniFies(
        paramsBundle,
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
      const res = evaluatePeDeMeiaLicenciaturas(
        paramsBundle,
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

function syncPcdGroupVisibility(mode) {
  document.querySelectorAll("[data-pcd-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.pcdGroup !== mode;
  });
}

function renderPcdResults() {
  const target = el("pcd-results");
  if (!target) return;
  const mode = el("pcd-mode") ? el("pcd-mode").value : "passe_livre";
  syncPcdGroupVisibility(mode);

  try {
    if (mode === "passe_livre") {
      const res = evaluatePasseLivrePcd(
        paramsBundle,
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
      const res = evaluateIsencaoVeiculoPcd(
        paramsBundle,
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
        paramsBundle,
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

function renderMobilidadeCidadaniaCard(target, title, badgeStatus, kpisHtml, res, extraHtml = "") {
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

function syncRegionaisGroupVisibility(mode) {
  document.querySelectorAll("[data-regionais-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.regionaisGroup !== mode;
  });
}

function renderRegionaisResults() {
  const target = el("regionais-results");
  if (!target) return;
  const mode = el("regionais-mode") ? el("regionais-mode").value : "cnh_social";
  syncRegionaisGroupVisibility(mode);

  try {
    if (mode === "cnh_social") {
      const res = evaluateCnhSocial(
        paramsBundle,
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
      const res = evaluateSeguroDefeso(
        paramsBundle,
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
        paramsBundle,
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

const PANEL_RENDERERS = {
  "tab-btn-familia": renderFamiliaResults,
  "tab-btn-emprego": renderEmpregoResults,
  "tab-btn-irrf": renderIrrfResults,
  "tab-btn-clt": renderCltResults,
  "tab-btn-mei": renderMeiPjResults,
  "tab-btn-mcmv": renderMcmvResults,
  "tab-btn-seguro": renderSeguroResults,
  "tab-btn-abono": renderAbonoResults,
  "tab-btn-inss": renderInssResults,
  "tab-btn-pronaf": renderPronafResults,
  "tab-btn-educacao": renderEducacaoResults,
  "tab-btn-credito": renderCreditoResults,
  "tab-btn-pcd": renderPcdResults,
  "tab-btn-regionais": renderRegionaisResults,
  "tab-btn-consumidor": renderConsumidorResults,
  "tab-btn-saude": renderSaudeResults,
  "tab-btn-financeiro": renderFinanceiroResults,
  "tab-btn-tributario": renderTributarioResults,
  "tab-btn-justica": renderJusticaResults,
};

function syncGroupVisibilityForCalc(calcKey, submode) {
  if (calcKey === "tab-btn-inss") syncInssGroupVisibility(submode);
  else if (calcKey === "tab-btn-pronaf") syncCampoGroupVisibility(submode);
  else if (calcKey === "tab-btn-credito") syncCreditoGroupVisibility(submode);
  else if (calcKey === "tab-btn-mcmv") syncMoradiaGroupVisibility(submode);
  else if (calcKey === "tab-btn-clt") syncCltGroupVisibility(submode);
  else if (calcKey === "tab-btn-mei") syncMeiGroupVisibility(submode);
  else if (calcKey === "tab-btn-educacao") syncEduGroupVisibility(submode);
  else if (calcKey === "tab-btn-pcd") syncPcdGroupVisibility(submode);
  else if (calcKey === "tab-btn-regionais") syncRegionaisGroupVisibility(submode);
  else if (calcKey === "tab-btn-consumidor") syncConsumidorGroupVisibility(submode);
  else if (calcKey === "tab-btn-saude") syncSaudeGroupVisibility(submode);
  else if (calcKey === "tab-btn-financeiro") syncFinanceiroGroupVisibility(submode);
  else if (calcKey === "tab-btn-tributario") syncTributarioGroupVisibility(submode);
  else if (calcKey === "tab-btn-justica") syncJusticaGroupVisibility(submode);
}

let recomputeToken = 0;

function recomputeAll() {
  if (!paramsBundle) return;
  renderParamBanner();

  if (!activeCalcKey || !CALC_META[activeCalcKey]) {
    if (typeof refreshActiveReportChrome === "function") {
      refreshActiveReportChrome();
    }
    syncActiveCalcExtensions();
    return;
  }

  const calcKey = activeCalcKey;
  const submode = getSubmodeValueForCalc(calcKey);
  syncGroupVisibilityForCalc(calcKey, submode);

  const req = getRequiredResourcesForCalc(calcKey, submode);
  if (!hasRequiredResources(req)) {
    const token = ++recomputeToken;
    const target = el(CALC_META[calcKey].resultsId);
    if (target && !target.children.length) {
      target.innerHTML = `<p style="color:var(--ink-muted);margin:8px 0">Carregando módulo...</p>`;
    }
    ensureResources(req)
      .then(() => {
        if (
          token === recomputeToken &&
          activeCalcKey === calcKey &&
          getSubmodeValueForCalc(calcKey) === submode
        ) {
          recomputeAll();
        }
      })
      .catch((err) => {
        if (token === recomputeToken) {
          renderErrorBox(el(CALC_META[calcKey]?.resultsId), err);
          if (typeof refreshActiveReportChrome === "function") {
            refreshActiveReportChrome();
          }
        }
      });
    syncActiveCalcExtensions();
    return;
  }

  const renderer = PANEL_RENDERERS[calcKey];
  if (renderer) {
    renderer();
  }
  if (typeof refreshActiveReportChrome === "function") {
    refreshActiveReportChrome();
  }
  syncActiveCalcExtensions();
}

function syncConsumidorGroupVisibility(mode) {
  document.querySelectorAll("[data-cons-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.consGroup !== mode;
  });
}

function formatUnitPt(qtd, unit) {
  const labels = {
    horas: "h",
    dias_corridos: "dias corridos",
    dias_uteis: "dias úteis",
    meses: qtd === 1 ? "mês" : "meses",
    anos: qtd === 1 ? "ano" : "anos",
  };
  return `${qtd} ${labels[unit] || unit}`;
}

function renderConsumidorResultCard(target, title, kpisHtml, res) {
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
      ${esc(res.aviso_legal || domainEngineCache.get("consumidor.js")?.AVISO_LEGAL_CONSUMIDOR || AVISO_LEGAL)}
    </p>
  `;
}

function renderConsumidorResults() {
  const target = el("consumidor-results");
  if (!target || !paramsBundle) return;
  const mode = el("cons-mode") ? el("cons-mode").value : "cdc";
  syncConsumidorGroupVisibility(mode);
  if (mode !== "antt" && !consumidorBundle) return;

  try {
    const refDate = getSelectedRefDate();
    const {
      evaluateCdc,
      evaluateAnacVoo,
      evaluateAneelEnergia,
      evaluateAnatelTelecom,
      evaluateAnsPlanoSaude,
    } = mode === "antt" ? {} : getDomainEngine("consumidor.js");
    if (mode === "cdc") {
      const res = evaluateCdc(
        consumidorBundle,
        paramsBundle,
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
        consumidorBundle,
        paramsBundle,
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
      const res = evaluateAneelEnergia(
        consumidorBundle,
        paramsBundle,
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
        },
        refDate,
      );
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
          <span class="kpi-label">Religação máx.</span>
          <span class="kpi-value">${res.prazo_religacao_horas}h ${res.religacao_gratuita ? "(gratuita)" : ""}</span>
        </div>
      `;
      renderConsumidorResultCard(target, "ANEEL — Energia Elétrica (REN nº 1.000/2021)", kpisHtml, res);
    } else if (mode === "anatel") {
      const res = evaluateAnatelTelecom(
        consumidorBundle,
        paramsBundle,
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
        consumidorBundle,
        paramsBundle,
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
        paramsBundle,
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

function syncSaudeGroupVisibility(mode) {
  document.querySelectorAll("[data-saude-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.saudeGroup !== mode;
  });
}

function renderSaudeResultCard(target, title, kpisHtml, res, extraHtml = "") {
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
      ${esc(res.aviso_legal || domainEngineCache.get("saude.js")?.AVISO_LEGAL_SAUDE || AVISO_LEGAL)}
    </p>
  `;
}

function renderSaudeResults() {
  const target = el("saude-results");
  if (!target || !saudeBundle || !paramsBundle) return;
  const mode = el("saude-mode") ? el("saude-mode").value : "farmacia_popular";
  syncSaudeGroupVisibility(mode);

  try {
    const { evaluateFarmaciaPopularSaude, evaluateRenameComponente, evaluateFaltaSus } =
      getDomainEngine("saude.js");
    const refDate = getSelectedRefDate();
    if (mode === "farmacia_popular") {
      const res = evaluateFarmaciaPopularSaude(
        saudeBundle,
        paramsBundle,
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
        saudeBundle,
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
        saudeBundle,
        paramsBundle,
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

function syncFinanceiroGroupVisibility(mode) {
  document.querySelectorAll("[data-fin-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.finGroup !== mode;
  });
}

function renderFinanceiroResultCard(target, title, kpisHtml, res, extraHtml = "") {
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
      ${esc(res.aviso_legal || domainEngineCache.get("financeiro.js")?.AVISO_LEGAL_FINANCEIRO || AVISO_LEGAL)}
    </p>
  `;
}

function renderFinanceiroResults() {
  const target = el("financeiro-results");
  if (!target || !financeiroBundle || !paramsBundle) return;
  const mode = el("fin-mode") ? el("fin-mode").value : "pix_med";
  syncFinanceiroGroupVisibility(mode);

  try {
    const {
      evaluatePixMedBanco,
      evaluateRotativoConsignado,
      evaluateSuperendividamento,
      evaluateNegativacaoSpcSerasa,
    } = getDomainEngine("financeiro.js");
    const refDate = getSelectedRefDate();
    if (mode === "pix_med") {
      const dataEventoVal = (el("fin-pix-data")?.value || "").trim();
      const res = evaluatePixMedBanco(
        financeiroBundle,
        paramsBundle,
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
        financeiroBundle,
        paramsBundle,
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
        financeiroBundle,
        paramsBundle,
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
        financeiroBundle,
        paramsBundle,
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

function syncTributarioGroupVisibility(mode) {
  document.querySelectorAll("[data-trib-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.tribGroup !== mode;
  });
}

function renderTributarioResultCard(target, title, kpisHtml, res, extraHtml = "") {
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
      ${esc(res.aviso_legal || domainEngineCache.get("tributario.js")?.AVISO_LEGAL_TRIBUTARIO || AVISO_LEGAL)}
    </p>
  `;
}

function renderTributarioResults() {
  const target = el("tributario-results");
  if (!target || !tributarioBundle) return;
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
        tributarioBundle,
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
        tributarioBundle,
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
        tributarioBundle,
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

function syncJusticaGroupVisibility(mode) {
  document.querySelectorAll("[data-just-group]").forEach((groupEl) => {
    groupEl.hidden = groupEl.dataset.justGroup !== mode;
  });
}

function renderJusticaResultCard(target, title, kpisHtml, res, extraHtml = "") {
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
      ${esc(res.aviso_legal || domainEngineCache.get("justica.js")?.AVISO_LEGAL_JUSTICA || AVISO_LEGAL)}
    </p>
  `;
}

function renderJusticaResults() {
  const target = el("justica-results");
  if (!target || !justicaBundle) return;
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
        justicaBundle,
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
        justicaBundle,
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

const CALC_META = {
  "tab-btn-familia": {
    panelId: "panel-familia",
    resultsId: "familia-results",
    category: "Família, Casa e Contas",
    title: "Família (11 Programas Sociais)",
    hash: "familia",
  },
  "tab-btn-emprego": {
    panelId: "panel-emprego",
    resultsId: "emprego-results",
    category: "Família, Casa e Contas",
    title: "Assinar Carteira × Bolsa Família",
    hash: "emprego",
  },
  "tab-btn-mcmv": {
    panelId: "panel-mcmv",
    resultsId: "mcmv-results",
    category: "Família, Casa e Contas",
    title: "Moradia & Imóveis (MCMV, Reforma, Inquilinato e Distrato)",
    hash: "mcmv",
  },
  "tab-btn-irrf": {
    panelId: "panel-irrf",
    resultsId: "irrf-results",
    category: "Trabalho e Salário (CLT)",
    title: "Salário Líquido, IRPF e Salário-Família",
    hash: "irrf",
  },
  "tab-btn-clt": {
    panelId: "panel-clt",
    resultsId: "clt-results",
    category: "Trabalho e Salário (CLT)",
    title: "CLT (Rescisão, Férias, 13º, FGTS, Doméstico e Adicionais)",
    hash: "clt",
  },
  "tab-btn-seguro": {
    panelId: "panel-seguro",
    resultsId: "seguro-results",
    category: "Trabalho e Salário (CLT)",
    title: "Seguro-Desemprego",
    hash: "seguro",
  },
  "tab-btn-abono": {
    panelId: "panel-abono",
    resultsId: "abono-results",
    category: "Trabalho e Salário (CLT)",
    title: "Abono Salarial (PIS/PASEP)",
    hash: "abono",
  },
  "tab-btn-inss": {
    panelId: "panel-inss",
    resultsId: "inss-results",
    category: "INSS e Previdência",
    title: "INSS (Aposentadoria, Auxílios e Pensão)",
    hash: "inss",
  },
  "tab-btn-mei": {
    panelId: "panel-mei",
    resultsId: "mei-results",
    category: "Autônomo, MEI, Crédito e Campo",
    title: "MEI e Comparador CLT × PJ",
    hash: "mei",
  },
  "tab-btn-pronaf": {
    panelId: "panel-pronaf",
    resultsId: "pronaf-results",
    category: "Autônomo, MEI, Crédito e Campo",
    title: "Agricultura Familiar (PRONAF & PAA)",
    hash: "pronaf",
  },
  "tab-btn-credito": {
    panelId: "panel-credito",
    resultsId: "credito-results",
    category: "Autônomo, MEI, Crédito e Campo",
    title: "Programa Acredita & Move Brasil",
    hash: "credito",
  },
  "tab-btn-educacao": {
    panelId: "panel-educacao",
    resultsId: "educacao-results",
    category: "Educação e Faculdade",
    title: "Educação Superior (ProUni, FIES e Licenciaturas)",
    hash: "educacao",
  },
  "tab-btn-pcd": {
    panelId: "panel-pcd",
    resultsId: "pcd-results",
    category: "Direitos PcD, Trânsito e Programas Regionais",
    title: "Direitos PcD & Cidadania (Passe Livre, Veículo PcD e Prioridades/Meia)",
    hash: "pcd",
  },
  "tab-btn-regionais": {
    panelId: "panel-regionais",
    resultsId: "regionais-results",
    category: "Direitos PcD, Trânsito e Programas Regionais",
    title: "Trânsito (CTB) e Programas Regionais (CNH Social e Seguro-Defeso)",
    hash: "regionais",
  },
  "tab-btn-consumidor": {
    panelId: "panel-consumidor",
    resultsId: "consumidor-results",
    category: "Direitos do Consumidor",
    title: "Direitos do Consumidor (CDC, ANAC, ANTT, ANEEL, ANATEL e ANS)",
    hash: "consumidor",
  },
  "tab-btn-saude": {
    panelId: "panel-saude",
    resultsId: "saude-results",
    category: "Saúde e SUS",
    title: "Saúde & SUS (Farmácia Popular, Remédios no SUS e Falta no SUS)",
    hash: "saude",
  },
  "tab-btn-financeiro": {
    panelId: "panel-financeiro",
    resultsId: "financeiro-results",
    category: "Bancos, Dívidas e Golpes",
    title: "Bancos & Dívidas (Pix MED 2.0, Rotativo/Consignado, Superendividamento e SPC/Serasa)",
    hash: "financeiro",
  },
  "tab-btn-tributario": {
    panelId: "panel-tributario",
    resultsId: "tributario-results",
    category: "Impostos & Reforma Tributária",
    title: "Impostos & Reforma (IR Doença Grave, IRPF Anual e Cashback CBS/IBS)",
    hash: "tributario",
  },
  "tab-btn-justica": {
    panelId: "panel-justica",
    resultsId: "justica-results",
    category: "Acesso à Justiça & Pensão",
    title: "Justiça & Pensão (Gratuidade/DPU/JEC e Pensão Alimentícia)",
    hash: "justica",
  },
};

const TAB_HASH_ALIASES = {
  familia: "tab-btn-familia",
  "bolsa-familia": "tab-btn-familia",
  emprego: "tab-btn-emprego",
  irrf: "tab-btn-irrf",
  salario: "tab-btn-irrf",
  "salario-liquido": "tab-btn-irrf",
  "salario-familia": "tab-btn-irrf",
  clt: "tab-btn-clt",
  rescisao: "tab-btn-clt",
  ferias: "tab-btn-clt",
  "decimo-terceiro": "tab-btn-clt",
  fgts: "tab-btn-clt",
  "saque-aniversario": "tab-btn-clt",
  "fgts-saque-aniversario": "tab-btn-clt",
  "empregado-domestico": "tab-btn-clt",
  domestico: "tab-btn-clt",
  dae: "tab-btn-clt",
  "adicionais-clt": "tab-btn-clt",
  "hora-extra": "tab-btn-clt",
  "estabilidade-clt": "tab-btn-clt",
  mei: "tab-btn-mei",
  pj: "tab-btn-mei",
  simples: "tab-btn-mei",
  "clt-vs-pj": "tab-btn-mei",
  mcmv: "tab-btn-mcmv",
  reforma: "tab-btn-mcmv",
  "reforma-casa-brasil": "tab-btn-mcmv",
  inquilinato: "tab-btn-mcmv",
  aluguel: "tab-btn-mcmv",
  distrato: "tab-btn-mcmv",
  "distrato-imovel": "tab-btn-mcmv",
  seguro: "tab-btn-seguro",
  "seguro-desemprego": "tab-btn-seguro",
  abono: "tab-btn-abono",
  pis: "tab-btn-abono",
  inss: "tab-btn-inss",
  incapacidade: "tab-btn-inss",
  "auxilio-doenca": "tab-btn-inss",
  maternidade: "tab-btn-inss",
  "salario-maternidade": "tab-btn-inss",
  "pensao-morte": "tab-btn-inss",
  pronaf: "tab-btn-pronaf",
  paa: "tab-btn-pronaf",
  credito: "tab-btn-credito",
  acredita: "tab-btn-credito",
  "primeiro-passo": "tab-btn-credito",
  procred: "tab-btn-credito",
  procred360: "tab-btn-credito",
  move: "tab-btn-credito",
  "move-brasil": "tab-btn-credito",
  "move-aplicativos": "tab-btn-credito",
  educacao: "tab-btn-educacao",
  prouni: "tab-btn-educacao",
  fies: "tab-btn-educacao",
  "fies-social": "tab-btn-educacao",
  "prouni-fies": "tab-btn-educacao",
  licenciaturas: "tab-btn-educacao",
  "pe-de-meia-licenciaturas": "tab-btn-educacao",
  pcd: "tab-btn-pcd",
  "passe-livre": "tab-btn-pcd",
  "passe-livre-pcd": "tab-btn-pcd",
  "veiculo-pcd": "tab-btn-pcd",
  "isencao-veiculo-pcd": "tab-btn-pcd",
  "ipi-pcd": "tab-btn-pcd",
  "prioridades-meia-entrada": "tab-btn-pcd",
  "meia-entrada": "tab-btn-pcd",
  "atendimento-prioritario": "tab-btn-pcd",
  regionais: "tab-btn-regionais",
  "cnh-social": "tab-btn-regionais",
  "seguro-defeso": "tab-btn-regionais",
  defeso: "tab-btn-regionais",
  "transito-ctb": "tab-btn-regionais",
  transito: "tab-btn-regionais",
  ctb: "tab-btn-regionais",
  multa: "tab-btn-regionais",
  consumidor: "tab-btn-consumidor",
  cdc: "tab-btn-consumidor",
  anac: "tab-btn-consumidor",
  voo: "tab-btn-consumidor",
  aneel: "tab-btn-consumidor",
  energia: "tab-btn-consumidor",
  anatel: "tab-btn-consumidor",
  telecom: "tab-btn-consumidor",
  ans: "tab-btn-consumidor",
  antt: "tab-btn-consumidor",
  "onibus-antt": "tab-btn-consumidor",
  onibus: "tab-btn-consumidor",
  "plano-saude": "tab-btn-consumidor",
  saude: "tab-btn-saude",
  "farmacia-popular": "tab-btn-saude",
  "dignidade-menstrual": "tab-btn-saude",
  rename: "tab-btn-saude",
  "falta-sus": "tab-btn-saude",
  financeiro: "tab-btn-financeiro",
  pix: "tab-btn-financeiro",
  "pix-med": "tab-btn-financeiro",
  med: "tab-btn-financeiro",
  rotativo: "tab-btn-financeiro",
  consignado: "tab-btn-financeiro",
  "rotativo-consignado": "tab-btn-financeiro",
  superendividamento: "tab-btn-financeiro",
  negativacao: "tab-btn-financeiro",
  spc: "tab-btn-financeiro",
  serasa: "tab-btn-financeiro",
  "nome-sujo": "tab-btn-financeiro",
  tributario: "tab-btn-tributario",
  "ir-doenca-grave": "tab-btn-tributario",
  "doenca-grave": "tab-btn-tributario",
  "irpf-anual": "tab-btn-tributario",
  cashback: "tab-btn-tributario",
  "cashback-reforma": "tab-btn-tributario",
  justica: "tab-btn-justica",
  gratuidade: "tab-btn-justica",
  "gratuidade-justica": "tab-btn-justica",
  dpu: "tab-btn-justica",
  dpe: "tab-btn-justica",
  pensao: "tab-btn-justica",
  "pensao-alimenticia": "tab-btn-justica",
};

const TAB_CANONICAL_HASH = {
  "tab-btn-familia": "familia",
  "tab-btn-emprego": "emprego",
  "tab-btn-irrf": "irrf",
  "tab-btn-clt": "clt",
  "tab-btn-mei": "mei",
  "tab-btn-mcmv": "mcmv",
  "tab-btn-seguro": "seguro",
  "tab-btn-abono": "abono",
  "tab-btn-inss": "inss",
  "tab-btn-pronaf": "pronaf",
  "tab-btn-credito": "credito",
  "tab-btn-educacao": "educacao",
  "tab-btn-pcd": "pcd",
  "tab-btn-regionais": "regionais",
  "tab-btn-consumidor": "consumidor",
  "tab-btn-saude": "saude",
  "tab-btn-financeiro": "financeiro",
  "tab-btn-tributario": "tributario",
  "tab-btn-justica": "justica",
};

const HASH_SUBMODE_MAP = {
  mcmv: { selectId: "moradia-mode", value: "mcmv" },
  reforma: { selectId: "moradia-mode", value: "reforma" },
  "reforma-casa-brasil": { selectId: "moradia-mode", value: "reforma" },
  inquilinato: { selectId: "moradia-mode", value: "inquilinato" },
  aluguel: { selectId: "moradia-mode", value: "inquilinato" },
  distrato: { selectId: "moradia-mode", value: "distrato" },
  "distrato-imovel": { selectId: "moradia-mode", value: "distrato" },
  inss: { selectId: "inss-mode", value: "aposentadoria" },
  incapacidade: { selectId: "inss-mode", value: "incapacidade" },
  "auxilio-doenca": { selectId: "inss-mode", value: "incapacidade" },
  maternidade: { selectId: "inss-mode", value: "maternidade" },
  "salario-maternidade": { selectId: "inss-mode", value: "maternidade" },
  "pensao-morte": { selectId: "inss-mode", value: "pensao_morte" },
  rescisao: { selectId: "clt-mode", value: "rescisao" },
  ferias: { selectId: "clt-mode", value: "ferias" },
  "decimo-terceiro": { selectId: "clt-mode", value: "decimo_terceiro" },
  fgts: { selectId: "clt-mode", value: "fgts_saque_aniversario" },
  "saque-aniversario": { selectId: "clt-mode", value: "fgts_saque_aniversario" },
  "fgts-saque-aniversario": { selectId: "clt-mode", value: "fgts_saque_aniversario" },
  "empregado-domestico": { selectId: "clt-mode", value: "empregado_domestico" },
  domestico: { selectId: "clt-mode", value: "empregado_domestico" },
  dae: { selectId: "clt-mode", value: "empregado_domestico" },
  "adicionais-clt": { selectId: "clt-mode", value: "adicionais_clt" },
  "hora-extra": { selectId: "clt-mode", value: "adicionais_clt" },
  "estabilidade-clt": { selectId: "clt-mode", value: "adicionais_clt" },
  "clt-vs-pj": { selectId: "mei-mode", value: "clt_pj" },
  simples: { selectId: "mei-mode", value: "clt_pj" },
  pj: { selectId: "mei-mode", value: "clt_pj" },
  mei: { selectId: "mei-mode", value: "mei" },
  prouni: { selectId: "edu-mode", value: "prouni_fies" },
  fies: { selectId: "edu-mode", value: "prouni_fies" },
  "fies-social": { selectId: "edu-mode", value: "prouni_fies" },
  "prouni-fies": { selectId: "edu-mode", value: "prouni_fies" },
  licenciaturas: { selectId: "edu-mode", value: "pe_de_meia_lic" },
  "pe-de-meia-licenciaturas": { selectId: "edu-mode", value: "pe_de_meia_lic" },
  pronaf: { selectId: "campo-mode", value: "pronaf" },
  paa: { selectId: "campo-mode", value: "paa" },
  acredita: { selectId: "credito-mode", value: "acredita" },
  "primeiro-passo": { selectId: "credito-mode", value: "acredita" },
  procred: { selectId: "credito-mode", value: "acredita" },
  procred360: { selectId: "credito-mode", value: "acredita" },
  move: { selectId: "credito-mode", value: "move_brasil" },
  "move-brasil": { selectId: "credito-mode", value: "move_brasil" },
  "move-aplicativos": { selectId: "credito-mode", value: "move_brasil" },
  pcd: { selectId: "pcd-mode", value: "passe_livre" },
  "passe-livre": { selectId: "pcd-mode", value: "passe_livre" },
  "passe-livre-pcd": { selectId: "pcd-mode", value: "passe_livre" },
  "veiculo-pcd": { selectId: "pcd-mode", value: "veiculo_pcd" },
  "isencao-veiculo-pcd": { selectId: "pcd-mode", value: "veiculo_pcd" },
  "ipi-pcd": { selectId: "pcd-mode", value: "veiculo_pcd" },
  "prioridades-meia-entrada": { selectId: "pcd-mode", value: "prioridades_meia_entrada" },
  "meia-entrada": { selectId: "pcd-mode", value: "prioridades_meia_entrada" },
  "atendimento-prioritario": { selectId: "pcd-mode", value: "prioridades_meia_entrada" },
  regionais: { selectId: "regionais-mode", value: "cnh_social" },
  "cnh-social": { selectId: "regionais-mode", value: "cnh_social" },
  "seguro-defeso": { selectId: "regionais-mode", value: "seguro_defeso" },
  defeso: { selectId: "regionais-mode", value: "seguro_defeso" },
  "transito-ctb": { selectId: "regionais-mode", value: "transito_ctb" },
  transito: { selectId: "regionais-mode", value: "transito_ctb" },
  ctb: { selectId: "regionais-mode", value: "transito_ctb" },
  multa: { selectId: "regionais-mode", value: "transito_ctb" },
  consumidor: { selectId: "cons-mode", value: "cdc" },
  cdc: { selectId: "cons-mode", value: "cdc" },
  anac: { selectId: "cons-mode", value: "anac" },
  voo: { selectId: "cons-mode", value: "anac" },
  aneel: { selectId: "cons-mode", value: "aneel" },
  energia: { selectId: "cons-mode", value: "aneel" },
  anatel: { selectId: "cons-mode", value: "anatel" },
  telecom: { selectId: "cons-mode", value: "anatel" },
  ans: { selectId: "cons-mode", value: "ans" },
  "plano-saude": { selectId: "cons-mode", value: "ans" },
  antt: { selectId: "cons-mode", value: "antt" },
  "onibus-antt": { selectId: "cons-mode", value: "antt" },
  onibus: { selectId: "cons-mode", value: "antt" },
  saude: { selectId: "saude-mode", value: "farmacia_popular" },
  "farmacia-popular": { selectId: "saude-mode", value: "farmacia_popular" },
  "dignidade-menstrual": { selectId: "saude-mode", value: "farmacia_popular" },
  rename: { selectId: "saude-mode", value: "rename" },
  "falta-sus": { selectId: "saude-mode", value: "falta_sus" },
  financeiro: { selectId: "fin-mode", value: "pix_med" },
  pix: { selectId: "fin-mode", value: "pix_med" },
  "pix-med": { selectId: "fin-mode", value: "pix_med" },
  med: { selectId: "fin-mode", value: "pix_med" },
  rotativo: { selectId: "fin-mode", value: "rotativo_consignado" },
  consignado: { selectId: "fin-mode", value: "rotativo_consignado" },
  "rotativo-consignado": { selectId: "fin-mode", value: "rotativo_consignado" },
  superendividamento: { selectId: "fin-mode", value: "superendividamento" },
  negativacao: { selectId: "fin-mode", value: "negativacao" },
  spc: { selectId: "fin-mode", value: "negativacao" },
  serasa: { selectId: "fin-mode", value: "negativacao" },
  "nome-sujo": { selectId: "fin-mode", value: "negativacao" },
  tributario: { selectId: "trib-mode", value: "ir_doenca_grave" },
  "ir-doenca-grave": { selectId: "trib-mode", value: "ir_doenca_grave" },
  "doenca-grave": { selectId: "trib-mode", value: "ir_doenca_grave" },
  "irpf-anual": { selectId: "trib-mode", value: "irpf_anual" },
  cashback: { selectId: "trib-mode", value: "cashback_reforma" },
  "cashback-reforma": { selectId: "trib-mode", value: "cashback_reforma" },
  justica: { selectId: "just-mode", value: "gratuidade_acesso" },
  gratuidade: { selectId: "just-mode", value: "gratuidade_acesso" },
  "gratuidade-justica": { selectId: "just-mode", value: "gratuidade_acesso" },
  dpu: { selectId: "just-mode", value: "gratuidade_acesso" },
  dpe: { selectId: "just-mode", value: "gratuidade_acesso" },
  pensao: { selectId: "just-mode", value: "pensao_alimenticia" },
  "pensao-alimenticia": { selectId: "just-mode", value: "pensao_alimenticia" },
};

let activeCalcKey = null;
let webMcpController = null;

function resolveCanonicalSlugForTarget(calcKey, submodeValue = "") {
  if (!calcKey) return null;
  if (calcKey === "tab-btn-familia") return "bolsa-familia";
  if (calcKey === "tab-btn-emprego") return "emprego";
  if (calcKey === "tab-btn-irrf") return "salario-liquido";
  if (calcKey === "tab-btn-seguro") return "seguro-desemprego";
  if (calcKey === "tab-btn-abono") return "abono";
  if (calcKey === "tab-btn-mei") return "mei";
  if (calcKey === "tab-btn-mcmv") {
    if (submodeValue === "reforma") return "reforma-casa-brasil";
    if (submodeValue === "inquilinato") return "inquilinato";
    if (submodeValue === "distrato") return "distrato-imovel";
    return "mcmv";
  }
  if (calcKey === "tab-btn-clt") {
    if (submodeValue === "fgts_saque_aniversario") return "fgts-saque-aniversario";
    if (submodeValue === "empregado_domestico") return "empregado-domestico";
    if (submodeValue === "adicionais_clt") return "adicionais-clt";
    return "rescisao";
  }
  if (calcKey === "tab-btn-inss") {
    if (
      submodeValue === "incapacidade" ||
      submodeValue === "maternidade" ||
      submodeValue === "pensao_morte"
    ) {
      return "incapacidade";
    }
    return "inss";
  }
  if (calcKey === "tab-btn-credito") {
    return submodeValue === "move_brasil" ? "move-brasil" : "acredita";
  }
  if (calcKey === "tab-btn-pronaf") {
    return submodeValue === "paa" ? "paa" : "pronaf";
  }
  if (calcKey === "tab-btn-educacao") {
    return submodeValue === "pe_de_meia_lic" ? "pe-de-meia-licenciaturas" : "prouni-fies";
  }
  if (calcKey === "tab-btn-pcd") {
    if (submodeValue === "veiculo_pcd") return "isencao-veiculo-pcd";
    if (submodeValue === "prioridades_meia_entrada") return "prioridades-meia-entrada";
    return "passe-livre-pcd";
  }
  if (calcKey === "tab-btn-regionais") {
    if (submodeValue === "seguro_defeso") return "seguro-defeso";
    if (submodeValue === "transito_ctb") return "transito-ctb";
    return "cnh-social";
  }
  if (calcKey === "tab-btn-consumidor") {
    if (submodeValue === "antt") return "onibus-antt";
    if (
      submodeValue === "anac" ||
      submodeValue === "aneel" ||
      submodeValue === "anatel" ||
      submodeValue === "ans"
    ) {
      return submodeValue;
    }
    return "cdc";
  }
  if (calcKey === "tab-btn-saude") {
    if (submodeValue === "rename") return "rename";
    if (submodeValue === "falta_sus") return "falta-sus";
    return "farmacia-popular";
  }
  if (calcKey === "tab-btn-financeiro") {
    if (submodeValue === "rotativo_consignado") return "rotativo-consignado";
    if (submodeValue === "superendividamento") return "superendividamento";
    if (submodeValue === "negativacao") return "negativacao";
    return "pix-med";
  }
  if (calcKey === "tab-btn-tributario") {
    if (submodeValue === "irpf_anual") return "irpf-anual";
    if (submodeValue === "cashback_reforma") return "cashback-reforma";
    return "ir-doenca-grave";
  }
  if (calcKey === "tab-btn-justica") {
    return submodeValue === "pensao_alimenticia" ? "pensao-alimenticia" : "gratuidade-justica";
  }
  return null;
}

function getActiveCanonicalSlug() {
  if (!activeCalcKey) return null;
  return resolveCanonicalSlugForTarget(activeCalcKey, getActiveSubmodeValue());
}

function syncCalcReferenceVisibility(slug) {
  const refCard = el("calc-reference-card");
  if (!refCard) return;
  refCard.hidden = !slug || refCard.dataset.refSlug !== slug;
}

function syncCalcRelatedVisibility(slug) {
  const relatedCard = el("calc-related-card");
  if (!relatedCard) return;
  relatedCard.hidden = !slug || relatedCard.dataset.relatedSlug !== slug;
}

function syncQuickSelectValue(slug) {
  const quickSelect = el("quick-calc-select");
  if (!quickSelect || !slug) return;
  if (
    quickSelect.value !== slug &&
    Array.from(quickSelect.options).some((opt) => opt.value === slug)
  ) {
    quickSelect.value = slug;
  }
}

function syncActiveCalcExtensions() {
  const slug = getActiveCanonicalSlug();
  syncCalcReferenceVisibility(slug);
  syncCalcRelatedVisibility(slug);
  syncQuickSelectValue(slug);
  const activeTitle = el("active-calc-title");
  if (activeTitle && document.body?.dataset?.pageMode === "single" && slug) {
    if (!activeTitle.dataset.initialTitle && activeTitle.textContent.trim()) {
      activeTitle.dataset.initialTitle = activeTitle.textContent.trim();
    }
    if (slug === document.body.dataset.initialCalc && activeTitle.dataset.initialTitle) {
      activeTitle.textContent = activeTitle.dataset.initialTitle;
    } else {
      const quickSelect = el("quick-calc-select");
      const opt = quickSelect
        ? Array.from(quickSelect.options).find((item) => item.value === slug)
        : null;
      const nextTitle = opt?.textContent?.trim() || CALC_META[activeCalcKey]?.title;
      if (nextTitle) activeTitle.textContent = nextTitle;
    }
  }
  if (webMcpController) {
    void webMcpController.syncActiveSlug(slug);
  }
}

function showHub({ updateHash = true, scrollTop = true } = {}) {
  const hub = el("calc-hub");
  if (!hub) {
    if (typeof window !== "undefined" && window.location) {
      window.location.assign(APP_BASE_URL.href);
    }
    return;
  }

  activeCalcKey = null;
  hub.hidden = false;

  const activeBar = el("active-calc-bar");
  if (activeBar) activeBar.hidden = true;

  const hero = el("hero-section");
  if (hero) {
    hero.hidden = false;
    const h1 = hero.querySelector("h1");
    if (h1) h1.textContent = DEFAULT_HERO_H1;
    const sub = hero.querySelector(".hero-subtitle");
    if (sub) sub.textContent = DEFAULT_HERO_SUBTITLE;
  }
  const activeTitle = el("active-calc-title");
  if (activeTitle) activeTitle.hidden = true;
  const paramBar = el("param-bar");
  if (paramBar) paramBar.hidden = true;

  document.title = DEFAULT_PAGE_TITLE;

  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.hidden = true;
  });

  if (typeof refreshActiveReportChrome === "function") {
    refreshActiveReportChrome();
  }
  syncActiveCalcExtensions();

  if (updateHash && window.history && typeof window.history.pushState === "function") {
    if (window.location.hash || window.location.pathname !== APP_BASE_URL.pathname) {
      window.history.pushState(null, "", APP_BASE_URL.pathname + window.location.search);
    }
  }
  if (scrollTop) {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
}

function activateTab(
  tabKeyOrBtnId,
  {
    updateHash = true,
    submodeSelect = null,
    submodeValue = null,
    scrollTop = false,
    skipPrefill = false,
  } = {},
) {
  const normalized = String(tabKeyOrBtnId || "")
    .replace(/^#/, "")
    .trim()
    .toLowerCase();

  if (!normalized || normalized === "inicio" || normalized === "hub") {
    showHub({ updateHash, scrollTop });
    return;
  }

  const targetKey = TAB_HASH_ALIASES[normalized] || tabKeyOrBtnId;
  const meta = CALC_META[targetKey];
  if (!meta) return;

  const submode =
    submodeSelect && submodeValue
      ? { selectId: submodeSelect, value: submodeValue }
      : HASH_SUBMODE_MAP[normalized];
  const effectiveSubmode = submode?.value || submodeValue || "";

  const canonicalTargetSlug = resolveCanonicalSlugForTarget(targetKey, effectiveSubmode);
  const singleModeDiffSlug =
    document.body?.dataset?.pageMode === "single" &&
    canonicalTargetSlug &&
    canonicalTargetSlug !== document.body.dataset.initialCalc;
  if (!el(meta.panelId) || singleModeDiffSlug) {
    if (canonicalTargetSlug && typeof window !== "undefined" && window.location) {
      window.location.assign(new URL(`${canonicalTargetSlug}/`, APP_BASE_URL).href);
    }
    return;
  }

  if (submode) {
    const modeNode = el(submode.selectId);
    if (modeNode) {
      modeNode.value = submode.value;
    }
  }

  activeCalcKey = targetKey;
  const hub = el("calc-hub");
  if (hub) hub.hidden = true;

  const hero = el("hero-section");
  if (hero) {
    hero.hidden = true;
  }

  const paramBar = el("param-bar");
  if (paramBar) {
    paramBar.hidden = !PARAM_BAR_PANELS.has(meta.panelId);
  }

  const activeTitle = el("active-calc-title");
  if (activeTitle) {
    const isSameSingleSubpage =
      document.body?.dataset?.pageMode === "single" &&
      canonicalTargetSlug &&
      canonicalTargetSlug === document.body.dataset.initialCalc &&
      activeTitle.textContent.trim().length > 0;
    if (!isSameSingleSubpage) {
      activeTitle.textContent = meta.title;
    }
    activeTitle.hidden = false;
  }

  const activeBar = el("active-calc-bar");
  if (activeBar) activeBar.hidden = false;

  const breadcrumb = el("active-calc-breadcrumb");
  if (breadcrumb) {
    const homeLink = document.createElement("a");
    homeLink.href = APP_BASE_URL.href;
    homeLink.className = "breadcrumb-home";
    homeLink.textContent = "Início";
    homeLink.addEventListener("click", (event) => {
      if (el("calc-hub")) {
        event.preventDefault();
        showHub({ updateHash: true, scrollTop: true });
      }
    });
    const strongTitle = document.createElement("strong");
    strongTitle.textContent = meta.title;
    breadcrumb.replaceChildren(
      homeLink,
      document.createTextNode(` › ${meta.category} › `),
      strongTitle,
    );
  }

  syncQuickSelectValue(canonicalTargetSlug);

  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.hidden = panel.id !== meta.panelId;
  });

  if (!skipPrefill && typeof applySharedPrefillForPanel === "function") {
    applySharedPrefillForPanel(meta.panelId);
  }

  if (paramsBundle) {
    recomputeAll();
  } else {
    syncActiveCalcExtensions();
  }

  if (updateHash) {
    document.title = `${meta.title} — direitos-br`;
  }

  if (updateHash && window.history && typeof window.history.pushState === "function") {
    let canonical = TAB_CANONICAL_HASH[targetKey];
    if (effectiveSubmode === "incapacidade") canonical = "incapacidade";
    if (effectiveSubmode === "reforma") canonical = "reforma-casa-brasil";
    if (effectiveSubmode === "inquilinato") canonical = "inquilinato";
    if (effectiveSubmode === "distrato") canonical = "distrato-imovel";
    if (effectiveSubmode === "fgts_saque_aniversario") canonical = "fgts-saque-aniversario";
    if (effectiveSubmode === "empregado_domestico") canonical = "empregado-domestico";
    if (effectiveSubmode === "adicionais_clt") canonical = "adicionais-clt";
    if (effectiveSubmode === "pe_de_meia_lic") canonical = "licenciaturas";
    if (effectiveSubmode === "paa") canonical = "paa";
    if (effectiveSubmode === "acredita") canonical = "acredita";
    if (effectiveSubmode === "move_brasil") canonical = "move-brasil";
    if (effectiveSubmode === "passe_livre") canonical = "passe-livre-pcd";
    if (effectiveSubmode === "veiculo_pcd") canonical = "veiculo-pcd";
    if (effectiveSubmode === "prioridades_meia_entrada") canonical = "prioridades-meia-entrada";
    if (effectiveSubmode === "cnh_social") canonical = "cnh-social";
    if (effectiveSubmode === "seguro_defeso") canonical = "seguro-defeso";
    if (effectiveSubmode === "transito_ctb") canonical = "transito-ctb";
    if (targetKey === "tab-btn-consumidor" && effectiveSubmode) {
      if (effectiveSubmode === "cdc") canonical = "cdc";
      else if (effectiveSubmode === "antt") canonical = "onibus-antt";
      else canonical = effectiveSubmode;
    }
    if (targetKey === "tab-btn-saude" && effectiveSubmode) {
      canonical =
        effectiveSubmode === "rename"
          ? "rename"
          : effectiveSubmode === "falta_sus"
            ? "falta-sus"
            : "farmacia-popular";
    }
    if (targetKey === "tab-btn-financeiro" && effectiveSubmode) {
      canonical =
        effectiveSubmode === "rotativo_consignado"
          ? "rotativo-consignado"
          : effectiveSubmode === "superendividamento"
            ? "superendividamento"
            : effectiveSubmode === "negativacao"
              ? "negativacao"
              : "pix-med";
    }
    if (targetKey === "tab-btn-tributario" && effectiveSubmode) {
      canonical =
        effectiveSubmode === "irpf_anual"
          ? "irpf-anual"
          : effectiveSubmode === "cashback_reforma"
            ? "cashback-reforma"
            : "ir-doenca-grave";
    }
    if (targetKey === "tab-btn-justica" && effectiveSubmode) {
      canonical =
        effectiveSubmode === "pensao_alimenticia" ? "pensao-alimenticia" : "gratuidade-justica";
    }
    if (
      canonical &&
      (window.location.pathname !== APP_BASE_URL.pathname ||
        window.location.hash !== `#${canonical}`)
    ) {
      window.history.pushState(null, "", `${APP_BASE_URL.pathname}#${canonical}`);
    }
  }
  if (scrollTop) {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
}

const TAB_PRESETS = {
  "emprego-1sm": { "emp-salario": "1621.00", "emp-coorte": "" },
  "emprego-2sm": { "emp-salario": "3242.00", "emp-coorte": "post_2025_07" },
  "irrf-isento": {
    "irrf-bruto": "5000.00",
    "irrf-dependentes": "0",
    "irrf-dependentes-sf": "0",
    "irrf-pensao": "0.00",
    "irrf-outras-deducoes": "0.00",
    "irrf-outros-descontos": "0.00",
  },
  "irrf-reducao": {
    "irrf-bruto": "6500.00",
    "irrf-dependentes": "1",
    "irrf-dependentes-sf": "0",
    "irrf-pensao": "0.00",
    "irrf-outras-deducoes": "0.00",
    "irrf-outros-descontos": "0.00",
  },
  "irrf-teto": {
    "irrf-bruto": "10000.00",
    "irrf-dependentes": "2",
    "irrf-dependentes-sf": "0",
    "irrf-pensao": "0.00",
    "irrf-outras-deducoes": "0.00",
    "irrf-outros-descontos": "0.00",
  },
  "irrf-salario-familia": {
    "irrf-bruto": "1800.00",
    "irrf-dependentes": "0",
    "irrf-dependentes-sf": "2",
    "irrf-pensao": "0.00",
    "irrf-outras-deducoes": "0.00",
    "irrf-outros-descontos": "0.00",
  },
  "clt-rescisao-sjc": {
    "clt-mode": "rescisao",
    "clt-r-bruto": "6000.00",
    "clt-r-tipo": "sem_justa_causa",
    "clt-r-aviso": "indenizado",
    "clt-r-dias": "15",
    "clt-r-anos": "5",
    "clt-r-meses-13": "6",
    "clt-r-ferias-vencidas": "1",
    "clt-r-meses-ferias": "4",
    "clt-r-fgts": "20000.00",
    "clt-r-deps": "0",
    "clt-r-pensao": "0.00",
    "clt-r-adiant13": "1000.00",
    "clt-r-projecao": true,
  },
  "clt-rescisao-acordo": {
    "clt-mode": "rescisao",
    "clt-r-bruto": "4500.00",
    "clt-r-tipo": "acordo_mutuo",
    "clt-r-aviso": "indenizado",
    "clt-r-dias": "20",
    "clt-r-anos": "4",
    "clt-r-meses-13": "6",
    "clt-r-ferias-vencidas": "0",
    "clt-r-meses-ferias": "6",
    "clt-r-fgts": "12000.00",
    "clt-r-deps": "0",
    "clt-r-pensao": "0.00",
    "clt-r-adiant13": "0.00",
    "clt-r-projecao": true,
  },
  "clt-ferias-abono": {
    "clt-mode": "ferias",
    "clt-f-bruto": "3000.00",
    "clt-f-variaveis": "0.00",
    "clt-f-dias": "20",
    "clt-f-abono": "10",
    "clt-f-deps": "0",
    "clt-f-pensao": "0.00",
    "clt-f-outras": "0.00",
    "clt-f-adiantar13": false,
  },
  "clt-13-5k": {
    "clt-mode": "decimo_terceiro",
    "clt-13-bruto": "5000.00",
    "clt-13-variaveis": "0.00",
    "clt-13-meses": "12",
    "clt-13-deps": "0",
    "clt-13-pensao": "0.00",
    "clt-13-outras": "0.00",
    "clt-13-adiant": "",
  },
  "fgts-10k-sjc": {
    "clt-mode": "fgts_saque_aniversario",
    "fgts-saldo": "10000.00",
    "fgts-mes": "6",
    "fgts-modalidade": "saque_aniversario",
    "fgts-cenario": "sem_justa_causa",
    "fgts-bloqueado": "0.00",
    "fgts-dias-adesao": "120",
    "fgts-antecipacao-ativa": false,
    "fgts-simular-retorno": true,
  },
  "fgts-25k-antecipado": {
    "clt-mode": "fgts_saque_aniversario",
    "fgts-saldo": "25000.00",
    "fgts-mes": "11",
    "fgts-modalidade": "saque_aniversario",
    "fgts-cenario": "acordo_mutuo",
    "fgts-bloqueado": "8000.00",
    "fgts-dias-adesao": "60",
    "fgts-antecipacao-ativa": true,
    "fgts-simular-retorno": true,
  },
  "mei-servicos-2026": {
    "mei-mode": "mei",
    "mei-categoria": "servicos",
    "mei-faturamento": "80000.00",
    "mei-meses": "12",
    "mei-despesas": "15000.00",
  },
  "mei-caminhoneiro": {
    "mei-mode": "mei",
    "mei-categoria": "caminhoneiro_ambos",
    "mei-faturamento": "240000.00",
    "mei-meses": "12",
    "mei-despesas": "90000.00",
  },
  "pj-fator-r-15k": {
    "mei-mode": "clt_pj",
    "pj-clt-bruto": "12000.00",
    "pj-clt-beneficios": "1000.00",
    "pj-faturamento": "25000.00",
    "pj-regime": "simples_fator_r",
    "pj-custos": "300.00",
    "pj-deps": "0",
    "pj-pensao": "0.00",
    "pj-prolabore": "",
    "pj-fgts": true,
  },
  "pj-anexo-5-15k": {
    "mei-mode": "clt_pj",
    "pj-clt-bruto": "12000.00",
    "pj-clt-beneficios": "1000.00",
    "pj-faturamento": "25000.00",
    "pj-regime": "simples_anexo_5",
    "pj-custos": "300.00",
    "pj-deps": "0",
    "pj-pensao": "0.00",
    "pj-prolabore": "",
    "pj-fgts": true,
  },
  "mcmv-f1": {
    "moradia-mode": "mcmv",
    "mcmv-area": "urbana",
    "mcmv-regiao": "nordeste",
    "mcmv-renda": "2800.00",
    "mcmv-excluidos": "0.00",
    "mcmv-imovel": "220000.00",
    "mcmv-entrada": "22000.00",
    "mcmv-prazo": "360",
    "mcmv-primeiro-imovel": true,
    "mcmv-cotista": true,
    "mcmv-bf-bpc": false,
  },
  "mcmv-f1-bf": {
    "moradia-mode": "mcmv",
    "mcmv-area": "urbana",
    "mcmv-regiao": "norte",
    "mcmv-renda": "1800.00",
    "mcmv-excluidos": "691.00",
    "mcmv-imovel": "170000.00",
    "mcmv-entrada": "5000.00",
    "mcmv-prazo": "360",
    "mcmv-primeiro-imovel": true,
    "mcmv-cotista": false,
    "mcmv-bf-bpc": true,
  },
  "mcmv-f3": {
    "moradia-mode": "mcmv",
    "mcmv-area": "urbana",
    "mcmv-regiao": "sudeste",
    "mcmv-renda": "7500.00",
    "mcmv-excluidos": "0.00",
    "mcmv-imovel": "350000.00",
    "mcmv-entrada": "70000.00",
    "mcmv-prazo": "360",
    "mcmv-primeiro-imovel": true,
    "mcmv-cotista": false,
    "mcmv-bf-bpc": false,
  },
  "reforma-20k-72m": {
    "moradia-mode": "reforma",
    "rcb-renda": "4500.00",
    "rcb-credito": "20000.00",
    "rcb-prazo": "72",
    "rcb-idade": "38",
    "rcb-amortizacao": "price",
    "rcb-servicos": "2",
    "rcb-canal": "digital_caixa_tem",
    "rcb-urbana": true,
    "rcb-residencia": true,
    "rcb-matricula": true,
    "rcb-govbr": true,
    "rcb-composicao": false,
    "rcb-inquilino": false,
    "rcb-alugado-terceiros": false,
    "rcb-risco": false,
    "rcb-contrato-ativo": false,
  },
  "reforma-50k-renda-alta": {
    "moradia-mode": "reforma",
    "rcb-renda": "12000.00",
    "rcb-credito": "50000.00",
    "rcb-prazo": "72",
    "rcb-idade": "45",
    "rcb-amortizacao": "price",
    "rcb-servicos": "3",
    "rcb-canal": "agencia_caixa",
    "rcb-urbana": true,
    "rcb-residencia": true,
    "rcb-matricula": false,
    "rcb-govbr": true,
    "rcb-composicao": true,
    "rcb-inquilino": false,
    "rcb-alugado-terceiros": false,
    "rcb-risco": false,
    "rcb-contrato-ativo": false,
  },
  "seguro-1sol": {
    "sd-modalidade": "clt_formal",
    "sd-media": "2500.00",
    "sd-meses": "24",
    "sd-solicitacao": "1",
    "sd-sem-justa-causa": true,
    "sd-outra-renda": false,
    "sd-beneficio-inss": false,
  },
  "seguro-dom": {
    "sd-modalidade": "domestico",
    "sd-media": "1621.00",
    "sd-meses": "18",
    "sd-solicitacao": "1",
    "sd-sem-justa-causa": true,
    "sd-outra-renda": false,
    "sd-beneficio-inss": false,
  },
  "abono-6m": {
    "ab-anos-pis": "6",
    "ab-meses": "6",
    "ab-dias": "180",
    "ab-remuneracao": "2200.00",
    "ab-emp-pj": true,
    "ab-rais": true,
  },
  "abono-12m": {
    "ab-anos-pis": "8",
    "ab-meses": "12",
    "ab-dias": "360",
    "ab-remuneracao": "2600.00",
    "ab-emp-pj": true,
    "ab-rais": true,
  },
  "inss-prog": {
    "inss-mode": "aposentadoria",
    "inss-sexo": "F",
    "inss-carencia": "180",
    "inss-idade-anos": "59",
    "inss-idade-meses": "6",
    "inss-tempo": "33.5",
    "inss-tempo-2019": "28.5",
    "inss-media": "4200.00",
    "inss-pre-reforma": true,
    "inss-prof": false,
    "inss-rural": false,
  },
  "inss-pontos": {
    "inss-mode": "aposentadoria",
    "inss-sexo": "M",
    "inss-carencia": "492",
    "inss-idade-anos": "62",
    "inss-idade-meses": "0",
    "inss-tempo": "41",
    "inss-tempo-2019": "34",
    "inss-media": "6000.00",
    "inss-pre-reforma": true,
    "inss-prof": false,
    "inss-rural": false,
  },
  "inss-incapacidade": {
    "inss-mode": "incapacidade",
    "inc-categoria": "empregado_clt",
    "inc-media": "4000.00",
    "inc-media-12": "",
    "inc-carencia": "12",
    "inc-dias": "45",
    "inc-qualidade": true,
    "inc-acidente": false,
  },
  "inss-maternidade-mei": {
    "inss-mode": "maternidade",
    "mat-categoria": "mei",
    "mat-evento": "parto",
    "mat-remuneracao": "1621.00",
    "mat-contribuicoes": "1",
    "mat-qualidade": true,
    "mat-empresa-cidada": false,
  },
  "inss-pensao-conjuge": {
    "inss-mode": "pensao_morte",
    "pen-base": "5000.00",
    "pen-deps": "1",
    "pen-idade": "45",
    "pen-uniao": "36",
    "pen-contribs": "60",
    "pen-qualidade": true,
    "pen-conjuge": true,
    "pen-unica": true,
    "pen-pcd": false,
    "pen-acidente": false,
  },
  "pronaf-b": {
    "campo-mode": "pronaf",
    "pr-rbaf": "45000.00",
    "pr-modulos": "1.5",
    "pr-perc-rural": "80.0",
    "pr-empregados": "0",
    "pr-idade": "35",
    "pr-caf": true,
    "pr-mao-familiar": true,
    "pr-alimentos": true,
    "pr-maquinas": false,
    "pr-mulher": false,
    "pr-reforma": false,
    "pr-indigena": false,
  },
  "pronaf-maquinas": {
    "campo-mode": "pronaf",
    "pr-rbaf": "220000.00",
    "pr-modulos": "3.0",
    "pr-perc-rural": "75.0",
    "pr-empregados": "1",
    "pr-idade": "40",
    "pr-caf": true,
    "pr-mao-familiar": true,
    "pr-alimentos": true,
    "pr-maquinas": true,
    "pr-mulher": false,
    "pr-reforma": false,
    "pr-indigena": false,
  },
  "edu-prouni-100": {
    "edu-mode": "prouni_fies",
    "edu-renda": "1500.00",
    "edu-membros": "3",
    "edu-enem": "680.00",
    "edu-redacao": "760.00",
    "edu-ano-enem": "2025",
    "edu-perfil-prouni": "escola_publica_integral",
    "edu-cadunico": true,
    "edu-licenciatura": true,
    "edu-treineiro": false,
    "edu-diploma": false,
    "edu-fies-aberto": false,
  },
  "edu-fies-social": {
    "edu-mode": "prouni_fies",
    "edu-renda": "1200.00",
    "edu-membros": "2",
    "edu-enem": "520.00",
    "edu-redacao": "540.00",
    "edu-ano-enem": "2025",
    "edu-perfil-prouni": "escola_publica_integral",
    "edu-cadunico": false,
    "edu-licenciatura": false,
    "edu-treineiro": false,
    "edu-diploma": false,
    "edu-fies-aberto": false,
  },
  "edu-prouni-parcial-fies": {
    "edu-mode": "prouni_fies",
    "edu-renda": "6000.00",
    "edu-membros": "2",
    "edu-enem": "590.00",
    "edu-redacao": "600.00",
    "edu-ano-enem": "2024",
    "edu-perfil-prouni": "particular_bolsa_integral",
    "edu-cadunico": false,
    "edu-licenciatura": false,
    "edu-treineiro": false,
    "edu-diploma": false,
    "edu-fies-aberto": false,
  },
  "edu-pdm-lic-ok": {
    "edu-mode": "pe_de_meia_lic",
    "pdm-lic-enem": "690.00",
    "pdm-lic-redacao": "780.00",
    "pdm-lic-ingresso": "sisu",
    "pdm-lic-duracao": "48",
    "pdm-lic-presencial": true,
    "pdm-lic-ies": true,
    "pdm-lic-treineiro": false,
  },
  "paa-cds-duplo": {
    "campo-mode": "paa",
    "paa-modalidade": "compra_doacao_simultanea",
    "paa-perfil": "unidade_familiar",
    "paa-orgaos": "1",
    "paa-vendido": "0.00",
    "paa-caf": true,
    "paa-dap": false,
    "paa-lei11326": true,
    "paa-dupla-cds": true,
    "paa-emergencial": false,
    "paa-primeira-estoques": false,
    "paa-organico": true,
    "paa-mulher": true,
    "paa-jovem": false,
    "paa-indigena": false,
    "paa-assentado": false,
    "paa-cadunico": true,
    "paa-cozinha": true,
  },
  "paa-institucional": {
    "campo-mode": "paa",
    "paa-modalidade": "compra_institucional",
    "paa-perfil": "organizacao_fornecedora",
    "paa-orgaos": "2",
    "paa-vendido": "0.00",
    "paa-caf": true,
    "paa-dap": false,
    "paa-lei11326": true,
    "paa-dupla-cds": false,
    "paa-emergencial": false,
    "paa-primeira-estoques": false,
    "paa-organico": false,
    "paa-mulher": false,
    "paa-jovem": false,
    "paa-indigena": false,
    "paa-assentado": false,
    "paa-cadunico": false,
    "paa-cozinha": false,
  },
  "acredita-primeiro-passo": {
    "credito-mode": "acredita",
    "acr-perfil": "informal_pf",
    "acr-idade": "29",
    "acr-faturamento": "0.00",
    "acr-selic": "",
    "acr-cadunico": true,
    "acr-cadunico-24m": true,
    "acr-bolsa-familia": true,
    "acr-mulher-lider": false,
    "acr-mulher-emp": true,
    "acr-rural-trad": false,
    "acr-pcd": false,
    "acr-cnpj-reg": false,
  },
  "acredita-procred-mulher": {
    "credito-mode": "acredita",
    "acr-perfil": "microempresa",
    "acr-idade": "38",
    "acr-faturamento": "240000.00",
    "acr-selic": "14.75",
    "acr-cadunico": false,
    "acr-cadunico-24m": false,
    "acr-bolsa-familia": false,
    "acr-mulher-lider": true,
    "acr-mulher-emp": true,
    "acr-rural-trad": false,
    "acr-pcd": false,
    "acr-cnpj-reg": true,
  },
  "move-app-mulher": {
    "credito-mode": "move_brasil",
    "move-modalidade": "aplicativos_taxistas",
    "move-perfil": "motorista_aplicativo",
    "move-meses": "6",
    "move-viagens": "120",
    "move-valor": "180000.00",
    "move-mulher": true,
    "move-govbr": true,
    "move-plataforma": true,
    "move-licenca": true,
    "move-cnh": true,
    "move-novo": true,
    "move-lista-mdic": true,
    "move-propulsao": true,
    "move-bike": false,
  },
  "move-entregador-moto": {
    "credito-mode": "move_brasil",
    "move-modalidade": "entregadores_motoapps",
    "move-perfil": "entregador_aplicativo",
    "move-meses": "6",
    "move-viagens": "120",
    "move-valor": "18000.00",
    "move-mulher": false,
    "move-govbr": true,
    "move-plataforma": true,
    "move-licenca": true,
    "move-cnh": true,
    "move-novo": true,
    "move-lista-mdic": true,
    "move-propulsao": true,
    "move-bike": false,
  },
  "pcd-passe-elegivel": {
    "pcd-mode": "passe_livre",
    "pcd-pl-renda": "1400.00",
    "pcd-pl-membros": "2",
    "pcd-pl-modal": "rodoviario",
    "pcd-pl-qtd-acomp": "1",
    "pcd-pl-possui": true,
    "pcd-pl-registro": true,
    "pcd-pl-cadunico": true,
    "pcd-pl-api-inss": false,
    "pcd-pl-acompanhante": false,
    "pcd-pl-atestado-cfm": false,
    "pcd-pl-ja-possui": false,
  },
  "pcd-passe-acompanhante": {
    "pcd-mode": "passe_livre",
    "pcd-pl-renda": "1621.00",
    "pcd-pl-membros": "1",
    "pcd-pl-modal": "ferroviario",
    "pcd-pl-qtd-acomp": "2",
    "pcd-pl-possui": true,
    "pcd-pl-registro": true,
    "pcd-pl-cadunico": false,
    "pcd-pl-api-inss": true,
    "pcd-pl-acompanhante": true,
    "pcd-pl-atestado-cfm": true,
    "pcd-pl-ja-possui": false,
  },
  "pcd-veiculo-ipi-2026": {
    "pcd-mode": "veiculo_pcd",
    "pcd-veh-deficiencia": "fisica",
    "pcd-veh-condutor": "condutor",
    "pcd-veh-preco": "140000.00",
    "pcd-veh-adaptacao": "0.00",
    "pcd-veh-portas": "4",
    "pcd-veh-cv": "116",
    "pcd-veh-meses-ultima": "",
    "pcd-veh-grau-leve": false,
    "pcd-veh-laudo": true,
    "pcd-veh-nacional": true,
    "pcd-veh-financ": true,
    "pcd-veh-iof-usado": false,
    "pcd-veh-perda-total": false,
  },
  "pcd-veiculo-lc214-2027": {
    "pcd-mode": "veiculo_pcd",
    "pcd-veh-deficiencia": "tea",
    "pcd-veh-condutor": "nao_condutor",
    "pcd-veh-preco": "210000.00",
    "pcd-veh-adaptacao": "15000.00",
    "pcd-veh-portas": "4",
    "pcd-veh-cv": "130",
    "pcd-veh-meses-ultima": "40",
    "pcd-veh-grau-leve": true,
    "pcd-veh-laudo": true,
    "pcd-veh-nacional": true,
    "pcd-veh-financ": true,
    "pcd-veh-iof-usado": false,
    "pcd-veh-perda-total": false,
  },
  "cnh-social-edital-pendente": {
    "regionais-mode": "cnh_social",
    "cnh-idade": "21",
    "cnh-renda": "1500.00",
    "cnh-membros": "3",
    "cnh-modalidade": "primeira_habilitacao_a_b",
    "cnh-alfabetizado": true,
    "cnh-cadunico": true,
    "cnh-cpf-regular": true,
    "cnh-toxicologico": true,
    "cnh-edital-uf": false,
  },
  "cnh-social-edital-aberto": {
    "regionais-mode": "cnh_social",
    "cnh-idade": "26",
    "cnh-renda": "2400.00",
    "cnh-membros": "4",
    "cnh-modalidade": "adicao_ou_mudanca_categoria",
    "cnh-alfabetizado": true,
    "cnh-cadunico": true,
    "cnh-cpf-regular": true,
    "cnh-toxicologico": true,
    "cnh-edital-uf": true,
  },
  "defeso-elegivel-mte": {
    "regionais-mode": "seguro_defeso",
    "defeso-rgp-meses": "24",
    "defeso-vendas-meses": "8",
    "defeso-duracao": "4",
    "defeso-dias-rel": "10",
    "defeso-exclusivo": true,
    "defeso-cadunico": true,
    "defeso-biometria": true,
    "defeso-reap": true,
    "defeso-municipio": true,
    "defeso-calendario-uf": true,
    "defeso-outro-ben": false,
    "defeso-ben-cumulavel": false,
    "defeso-outra-renda": false,
  },
  "defeso-sem-calendario-uf": {
    "regionais-mode": "seguro_defeso",
    "defeso-rgp-meses": "18",
    "defeso-vendas-meses": "6",
    "defeso-duracao": "6",
    "defeso-dias-rel": "-15",
    "defeso-exclusivo": true,
    "defeso-cadunico": true,
    "defeso-biometria": true,
    "defeso-reap": true,
    "defeso-municipio": true,
    "defeso-calendario-uf": false,
    "defeso-outro-ben": false,
    "defeso-ben-cumulavel": false,
    "defeso-outra-renda": false,
  },
  "cons-cdc-arrependimento": {
    "cons-mode": "cdc",
    "cons-cdc-tipo": "arrependimento",
    "cons-cdc-dias-compra": "4",
    "cons-cdc-valor-pago": "1200.00",
    "cons-cdc-valor-frete": "45.50",
    "cons-cdc-fora-loja": true,
    "cons-cdc-duravel": true,
    "cons-cdc-oculto": false,
    "cons-cdc-essencial": false,
    "cons-cdc-pago-indevido": false,
    "cons-cdc-engano": false,
    "cons-cdc-nao-solicitado": false,
  },
  "cons-cdc-vicio-produto": {
    "cons-mode": "cdc",
    "cons-cdc-tipo": "vicio_produto",
    "cons-cdc-dias-compra": "45",
    "cons-cdc-garantia-contratual": "275",
    "cons-cdc-dias-reparo": "35",
    "cons-cdc-valor-pago": "3500.00",
    "cons-cdc-fora-loja": false,
    "cons-cdc-duravel": true,
    "cons-cdc-oculto": false,
    "cons-cdc-essencial": false,
  },
  "cons-cdc-cobranca-dobro": {
    "cons-mode": "cdc",
    "cons-cdc-tipo": "cobranca_indevida",
    "cons-cdc-valor-indevido": "350.00",
    "cons-cdc-pago-indevido": true,
    "cons-cdc-engano": false,
    "cons-cdc-nao-solicitado": true,
  },
  "cons-anac-atraso": {
    "cons-mode": "anac",
    "cons-anac-tipo": "atraso",
    "cons-anac-voo": "domestico",
    "cons-anac-espera": "5.0",
    "cons-anac-passagem": "1500.00",
    "cons-anac-des-brl": "",
    "cons-anac-pernoite": true,
    "cons-anac-domicilio": false,
    "cons-anac-clima": false,
    "cons-anac-fronteira": false,
  },
  "cons-anac-pretericao": {
    "cons-mode": "anac",
    "cons-anac-tipo": "pretericao",
    "cons-anac-voo": "domestico",
    "cons-anac-espera": "4.0",
    "cons-anac-passagem": "1200.00",
    "cons-anac-des-brl": "7.50",
    "cons-anac-pernoite": false,
    "cons-anac-domicilio": false,
  },
  "cons-anac-bagagem": {
    "cons-mode": "anac",
    "cons-anac-tipo": "bagagem_extraviada",
    "cons-anac-voo": "internacional",
    "cons-anac-des-brl": "7.40",
    "cons-anac-bag-dias": "25",
    "cons-anac-bag-gastos": "850.00",
    "cons-anac-decl-valor": false,
  },
  "cons-aneel-pid": {
    "cons-mode": "aneel",
    "cons-aneel-tipo": "dano_eletrico_pid",
    "cons-aneel-zona": "urbana",
    "cons-aneel-dias-dano": "15",
    "cons-aneel-valor-dano": "2800.00",
    "cons-aneel-geladeira": true,
  },
  "cons-aneel-apagao": {
    "cons-mode": "aneel",
    "cons-aneel-tipo": "interrupcao_continuidade",
    "cons-aneel-zona": "urbana",
    "cons-aneel-horas-sem-luz": "30.0",
    "cons-aneel-externa": false,
    "cons-aneel-dic-fic": true,
  },
  "cons-anatel-contestacao": {
    "cons-mode": "anatel",
    "cons-anatel-tipo": "contestacao_fatura",
    "cons-anatel-servico": "combo",
    "cons-anatel-dias-cob": "45",
    "cons-anatel-valor-cont": "180.00",
    "cons-anatel-dias-sem-resp": "35",
    "cons-anatel-pagou": true,
    "cons-anatel-engano": false,
  },
  "cons-anatel-cancelamento": {
    "cons-mode": "anatel",
    "cons-anatel-tipo": "cancelamento",
    "cons-anatel-servico": "banda_larga",
    "cons-anatel-canal": "sem_atendente_digital",
    "cons-anatel-fidelidade": true,
    "cons-anatel-fid-total": "12",
    "cons-anatel-fid-rest": "4",
    "cons-anatel-multa-base": "600.00",
    "cons-anatel-descumprimento": false,
  },
  "cons-ans-prazo": {
    "cons-mode": "ans",
    "cons-ans-demanda": "prazo_atendimento",
    "cons-ans-categoria": "consulta_especialidade",
    "cons-ans-espera-du": "18",
    "cons-ans-resp-du": "7",
    "cons-ans-valor": "600.00",
    "cons-ans-carencia": true,
    "cons-ans-segmentacao": true,
  },
  "saude-fp-hipertensao": {
    "saude-mode": "farmacia_popular",
    "saude-fp-tipo": "medicamento_continuo",
    "saude-fp-indicacao": "hipertensao",
    "saude-fp-idade": "58",
    "saude-fp-origem": "sus",
    "saude-fp-dias-receita": "20",
    "saude-fp-renda-total": "0.00",
    "saude-fp-membros": "1",
    "saude-fp-dias-aut": "0",
    "saude-fp-cpf": true,
    "saude-fp-receita": true,
    "saude-fp-pcd": false,
    "saude-fp-terceiro": false,
    "saude-fp-procuracao": false,
    "saude-fp-menstrua": false,
    "saude-fp-cadunico": false,
    "saude-fp-estudante": false,
    "saude-fp-rua": false,
    "saude-fp-autorizacao": false,
  },
  "saude-fp-fralda": {
    "saude-mode": "farmacia_popular",
    "saude-fp-tipo": "fralda_geriatrica",
    "saude-fp-indicacao": "incontinencia_fraldas",
    "saude-fp-idade": "72",
    "saude-fp-origem": "particular",
    "saude-fp-dias-receita": "30",
    "saude-fp-renda-total": "0.00",
    "saude-fp-membros": "1",
    "saude-fp-dias-aut": "0",
    "saude-fp-cpf": true,
    "saude-fp-receita": true,
    "saude-fp-pcd": false,
    "saude-fp-terceiro": true,
    "saude-fp-procuracao": true,
    "saude-fp-menstrua": false,
    "saude-fp-cadunico": false,
    "saude-fp-estudante": false,
    "saude-fp-rua": false,
    "saude-fp-autorizacao": false,
  },
  "saude-fp-dignidade": {
    "saude-mode": "farmacia_popular",
    "saude-fp-tipo": "dignidade_menstrual",
    "saude-fp-indicacao": "dignidade_menstrual",
    "saude-fp-idade": "17",
    "saude-fp-origem": "sem_receita",
    "saude-fp-dias-receita": "0",
    "saude-fp-renda-total": "1400.00",
    "saude-fp-membros": "3",
    "saude-fp-dias-aut": "10",
    "saude-fp-cpf": true,
    "saude-fp-receita": false,
    "saude-fp-pcd": false,
    "saude-fp-terceiro": false,
    "saude-fp-procuracao": false,
    "saude-fp-menstrua": true,
    "saude-fp-cadunico": true,
    "saude-fp-estudante": true,
    "saude-fp-rua": false,
    "saude-fp-autorizacao": true,
  },
  "saude-rename-cbaf": {
    "saude-mode": "rename",
    "saude-ren-comp": "nao_sei",
    "saude-ren-perfil": "atencao_primaria_comum",
    "saude-ren-grupo": "nao_informado",
    "saude-ren-dias-lme": "0",
    "saude-ren-consta": true,
    "saude-ren-anvisa": true,
    "saude-ren-pfpb": true,
    "saude-ren-dcb": true,
    "saude-ren-lme": false,
    "saude-ren-exames": false,
    "saude-ren-tcle": false,
    "saude-ren-particular": false,
  },
  "saude-rename-ceaf": {
    "saude-mode": "rename",
    "saude-ren-comp": "ceaf_especializado",
    "saude-ren-perfil": "doenca_rara_cronica_alto_custo",
    "saude-ren-grupo": "grupo_1a",
    "saude-ren-dias-lme": "15",
    "saude-ren-consta": true,
    "saude-ren-anvisa": true,
    "saude-ren-pfpb": false,
    "saude-ren-dcb": true,
    "saude-ren-lme": true,
    "saude-ren-exames": true,
    "saude-ren-tcle": true,
    "saude-ren-particular": false,
  },
  "saude-falta-incorporado": {
    "saude-mode": "falta_sus",
    "saude-fal-sit": "incorporado_em_falta",
    "saude-fal-comp": "cbaf_municipal",
    "saude-fal-custo": "2400.00",
    "saude-fal-dias": "18",
    "saude-fal-renda": "1621.00",
    "saude-fal-onco": false,
    "saude-fal-urgencia": true,
    "saude-fal-negativa": true,
    "saude-fal-ouv136": true,
    "saude-fal-conitec": false,
    "saude-fal-sem-subst": false,
    "saude-fal-evidencia": false,
    "saude-fal-laudo": true,
    "saude-fal-incap-fin": true,
    "saude-fal-anvisa-mora": false,
    "saude-fal-ag-estrang": false,
  },
  "saude-falta-tema6": {
    "saude-mode": "falta_sus",
    "saude-fal-sit": "nao_incorporado_com_anvisa",
    "saude-fal-comp": "nao_aplica",
    "saude-fal-custo": "420000.00",
    "saude-fal-dias": "30",
    "saude-fal-renda": "1800.00",
    "saude-fal-onco": false,
    "saude-fal-urgencia": true,
    "saude-fal-negativa": true,
    "saude-fal-ouv136": false,
    "saude-fal-conitec": true,
    "saude-fal-sem-subst": true,
    "saude-fal-evidencia": true,
    "saude-fal-laudo": true,
    "saude-fal-incap-fin": true,
    "saude-fal-anvisa-mora": false,
    "saude-fal-ag-estrang": false,
  },
  "fin-pix-golpe": {
    "fin-mode": "pix_med",
    "fin-pix-tipo": "golpe_pix_vitima",
    "fin-pix-dias": "2",
    "fin-pix-valor": "1800.00",
    "fin-pix-data": "",
    "fin-pix-contestou": false,
    "fin-pix-bo": true,
    "fin-pix-falha": true,
    "fin-pix-tarifa": false,
    "fin-pix-engano": false,
  },
  "fin-pix-tarifa": {
    "fin-mode": "pix_med",
    "fin-pix-tipo": "tarifa_pacote_essencial",
    "fin-pix-dias": "15",
    "fin-pix-valor": "180.00",
    "fin-pix-data": "",
    "fin-pix-contestou": false,
    "fin-pix-bo": false,
    "fin-pix-falha": false,
    "fin-pix-tarifa": true,
    "fin-pix-engano": false,
  },
  "fin-rotativo-teto": {
    "fin-mode": "rotativo_consignado",
    "fin-rc-modalidade": "rotativo_cartao",
    "fin-rot-orig": "1000.00",
    "fin-rot-cobrado": "2600.00",
    "fin-rot-pago": true,
    "fin-consig-nao-aut": false,
    "fin-rc-engano": false,
  },
  "fin-consig-inss": {
    "fin-mode": "rotativo_consignado",
    "fin-rc-modalidade": "margem_consignavel",
    "fin-consig-perfil": "inss_aposentado_pensionista",
    "fin-consig-renda": "2000.00",
    "fin-consig-emp": "780.00",
    "fin-consig-cart": "150.00",
    "fin-consig-taxa": "2.10",
    "fin-consig-dias": "120",
    "fin-consig-nao-aut": false,
    "fin-rc-engano": false,
  },
  "fin-superendiv": {
    "fin-mode": "superendividamento",
    "fin-sup-renda": "2500.00",
    "fin-sup-parcelas": "2100.00",
    "fin-sup-excluidas": "0.00",
    "fin-sup-total": "24000.00",
    "fin-sup-consignado": true,
    "fin-sup-repactuou": false,
  },
  "fin-negativacao-paga": {
    "fin-mode": "negativacao",
    "fin-neg-tipo": "divida_paga_nao_baixada",
    "fin-neg-dias-uteis": "10",
    "fin-neg-anos": "1.0",
    "fin-neg-valor": "450.00",
    "fin-neg-notif": true,
    "fin-neg-outra": false,
    "fin-neg-pago": false,
    "fin-neg-engano": false,
  },
  "trib-dg-aposentado": {
    "trib-mode": "ir_doenca_grave",
    "trib-ir-condicao": "neoplasia_maligna",
    "trib-ir-rend": "aposentadoria_inss_rpps",
    "trib-ir-retido": "650.00",
    "trib-ir-meses": "24",
    "trib-ir-laudo-of": true,
    "trib-ir-laudo-part": true,
    "trib-ir-remissao": false,
  },
  "trib-dg-ativa": {
    "trib-mode": "ir_doenca_grave",
    "trib-ir-condicao": "neoplasia_maligna",
    "trib-ir-rend": "salario_ativa",
    "trib-ir-retido": "800.00",
    "trib-ir-meses": "12",
    "trib-ir-laudo-of": false,
    "trib-ir-laudo-part": true,
    "trib-ir-remissao": false,
  },
  "trib-irpf-comp": {
    "trib-mode": "irpf_anual",
    "trib-irpf-rend": "120000.00",
    "trib-irpf-prev": "12000.00",
    "trib-irpf-dep": "2",
    "trib-irpf-med": "18000.00",
    "trib-irpf-edu": "7123.00",
    "trib-irpf-edu-qtd": "2",
    "trib-irpf-pgbl": "10000.00",
    "trib-irpf-pensao": "0.00",
    "trib-irpf-retido": "9500.00",
    "trib-irpf-outros": "0.00",
    "trib-irpf-65": false,
  },
  "trib-irpf-isento": {
    "trib-mode": "irpf_anual",
    "trib-irpf-rend": "58000.00",
    "trib-irpf-prev": "6200.00",
    "trib-irpf-dep": "0",
    "trib-irpf-med": "0.00",
    "trib-irpf-edu": "0.00",
    "trib-irpf-edu-qtd": "1",
    "trib-irpf-pgbl": "0.00",
    "trib-irpf-pensao": "0.00",
    "trib-irpf-retido": "0.00",
    "trib-irpf-outros": "0.00",
    "trib-irpf-65": false,
  },
  "trib-cb-cadunico": {
    "trib-mode": "cashback_reforma",
    "trib-cb-renda": "1621.00",
    "trib-cb-membros": "3",
    "trib-cb-energia": "150.00",
    "trib-cb-agua": "90.00",
    "trib-cb-gas": "110.00",
    "trib-cb-telecom": "80.00",
    "trib-cb-demais": "400.00",
    "trib-cb-cadunico": true,
    "trib-cb-cpf": true,
    "trib-cb-brasil": true,
  },
  "trib-cb-fora": {
    "trib-mode": "cashback_reforma",
    "trib-cb-renda": "4500.00",
    "trib-cb-membros": "2",
    "trib-cb-energia": "200.00",
    "trib-cb-agua": "110.00",
    "trib-cb-gas": "110.00",
    "trib-cb-telecom": "100.00",
    "trib-cb-demais": "600.00",
    "trib-cb-cadunico": false,
    "trib-cb-cpf": true,
    "trib-cb-brasil": true,
  },
  "just-grat-dpu": {
    "just-mode": "gratuidade_acesso",
    "just-grat-causa": "federal_inss_caixa_rfb",
    "just-grat-valor": "45000.00",
    "just-grat-renda": "2800.00",
    "just-grat-gastos": "300.00",
    "just-grat-membros": "3",
    "just-grat-bf-bpc": false,
    "just-grat-idoso": false,
    "just-grat-pericia": false,
  },
  "just-grat-jec": {
    "just-mode": "gratuidade_acesso",
    "just-grat-causa": "civel_consumidor_particular",
    "just-grat-valor": "18000.00",
    "just-grat-renda": "2200.00",
    "just-grat-gastos": "0.00",
    "just-grat-membros": "2",
    "just-grat-bf-bpc": false,
    "just-grat-idoso": false,
    "just-grat-pericia": false,
  },
  "just-pen-3m": {
    "just-mode": "pensao_alimenticia",
    "just-pen-cenario": "execucao_atraso",
    "just-pen-parcela": "600.00",
    "just-pen-atrasadas": "3",
    "just-pen-renda-liq": "3000.00",
    "just-pen-base-reaj": "salario_minimo",
    "just-pen-pct-sm": "37.00",
    "just-pen-indice": "0.00",
    "just-pen-idade": "9",
    "just-pen-titulo": true,
    "just-pen-estudante": false,
    "just-pen-renda-prop": false,
  },
  "just-pen-6m": {
    "just-mode": "pensao_alimenticia",
    "just-pen-cenario": "execucao_atraso",
    "just-pen-parcela": "500.00",
    "just-pen-atrasadas": "6",
    "just-pen-renda-liq": "2000.00",
    "just-pen-base-reaj": "salario_minimo",
    "just-pen-pct-sm": "30.00",
    "just-pen-indice": "0.00",
    "just-pen-idade": "11",
    "just-pen-titulo": true,
    "just-pen-estudante": false,
    "just-pen-renda-prop": false,
  },
  "just-pen-18a": {
    "just-mode": "pensao_alimenticia",
    "just-pen-cenario": "maioridade_exoneracao",
    "just-pen-parcela": "700.00",
    "just-pen-atrasadas": "0",
    "just-pen-renda-liq": "3500.00",
    "just-pen-base-reaj": "salario_minimo",
    "just-pen-pct-sm": "43.00",
    "just-pen-indice": "0.00",
    "just-pen-idade": "19",
    "just-pen-titulo": true,
    "just-pen-estudante": true,
    "just-pen-renda-prop": false,
  },
  "inq-multa-prop": {
    "moradia-mode": "inquilinato",
    "inq-cenario": "rescisao_multa_proporcional",
    "inq-aluguel": "2500.00",
    "inq-prazo": "30",
    "inq-cumpridos": "12",
    "inq-multa-alugueis": "3.00",
    "inq-indeterminado": false,
    "inq-transferencia": false,
  },
  "inq-dupla-garantia": {
    "moradia-mode": "inquilinato",
    "inq-cenario": "garantia_caucao",
    "inq-aluguel": "2200.00",
    "inq-num-garantias": "2",
    "inq-caucao-meses": "4.00",
  },
  "dist-afetacao-50": {
    "moradia-mode": "distrato",
    "dist-tipo": "incorporacao_com_afetacao",
    "dist-motivo": "desistencia_comprador",
    "dist-valor-total": "450000.00",
    "dist-valor-pago": "120000.00",
    "dist-corretagem": "18000.00",
    "dist-pct-multa": "50.00",
    "dist-dias-atraso": "0",
    "dist-houve-fruicao": false,
    "dist-meses-fruicao": "0",
    "dist-unidade-revendida": false,
  },
  "dist-atraso-obra": {
    "moradia-mode": "distrato",
    "dist-tipo": "incorporacao_com_afetacao",
    "dist-motivo": "atraso_obra_construtora",
    "dist-valor-total": "500000.00",
    "dist-valor-pago": "180000.00",
    "dist-corretagem": "20000.00",
    "dist-dias-atraso": "240",
    "dist-opcao-atraso": "desfazer_contrato",
    "dist-houve-fruicao": false,
    "dist-meses-fruicao": "0",
  },
  "dist-loteamento": {
    "moradia-mode": "distrato",
    "dist-tipo": "loteamento",
    "dist-motivo": "desistencia_comprador",
    "dist-valor-total": "150000.00",
    "dist-valor-pago": "45000.00",
    "dist-corretagem": "0.00",
    "dist-pct-multa": "10.00",
    "dist-houve-fruicao": true,
    "dist-meses-fruicao": "6",
    "dist-unidade-revendida": false,
  },
  "clt-dom-sm": {
    "clt-mode": "empregado_domestico",
    "clt-dom-bruto": "1621.00",
    "clt-dom-dias": "5",
    "clt-dom-deps": "0",
    "clt-dom-deps-sf": "1",
    "clt-dom-pensao": "0.00",
    "clt-dom-outras-ded": "0.00",
    "clt-dom-vt": false,
    "clt-dom-vt-valor": "0.00",
    "clt-dom-provisao": true,
  },
  "clt-dom-3500": {
    "clt-mode": "empregado_domestico",
    "clt-dom-bruto": "3500.00",
    "clt-dom-dias": "5",
    "clt-dom-deps": "1",
    "clt-dom-deps-sf": "0",
    "clt-dom-pensao": "0.00",
    "clt-dom-outras-ded": "0.00",
    "clt-dom-vt": true,
    "clt-dom-vt-valor": "320.00",
    "clt-dom-provisao": true,
  },
  "clt-adic-he-noturno": {
    "clt-mode": "adicionais_clt",
    "clt-adic-bruto": "3300.00",
    "clt-adic-divisor": "220",
    "clt-adic-he50": "15.00",
    "clt-adic-he100": "6.00",
    "clt-adic-not-horas": "21.00",
    "clt-adic-not-regime": "urbano_22h_5h",
    "clt-adic-insal": "nenhum",
    "clt-adic-peric": false,
    "clt-adic-dias-uteis": "25",
    "clt-adic-dom-fer": "5",
    "clt-adic-estabilidade": "nenhuma",
    "clt-adic-estab-meses": "0",
  },
  "clt-adic-risco-gestante": {
    "clt-mode": "adicionais_clt",
    "clt-adic-bruto": "4000.00",
    "clt-adic-divisor": "220",
    "clt-adic-he50": "10.00",
    "clt-adic-he100": "0.00",
    "clt-adic-not-horas": "0.00",
    "clt-adic-not-regime": "urbano_22h_5h",
    "clt-adic-insal": "maximo_40",
    "clt-adic-peric": true,
    "clt-adic-dias-uteis": "25",
    "clt-adic-dom-fer": "5",
    "clt-adic-estabilidade": "gestante",
    "clt-adic-estab-meses": "7",
  },
  "cons-antt-idoso": {
    "cons-mode": "antt",
    "antt-cenario": "gratuidade_desconto",
    "antt-perfil": "idoso_60_mais",
    "antt-tarifa": "220.00",
    "antt-idade": "67",
    "antt-renda": "1621.00",
    "antt-horas-antes": "8.0",
    "antt-horas-atraso": "0.0",
    "antt-peso-bagageiro": "20.0",
    "antt-peso-mao": "4.0",
    "antt-ocorrencia-bagagem": "nenhuma",
    "antt-valor-declarado": "0.00",
    "antt-cadunico": true,
    "antt-convencional": true,
    "antt-vagas-esgotadas": false,
    "antt-compra-online-7d": false,
    "antt-pernoite": false,
    "antt-equip-pcd": false,
  },
  "cons-antt-cancelamento": {
    "cons-mode": "antt",
    "antt-cenario": "cancelamento_remarcacao",
    "antt-perfil": "geral",
    "antt-tarifa": "300.00",
    "antt-idade": "34",
    "antt-renda": "3500.00",
    "antt-horas-antes": "5.0",
    "antt-horas-atraso": "0.0",
    "antt-peso-bagageiro": "18.0",
    "antt-peso-mao": "3.0",
    "antt-ocorrencia-bagagem": "nenhuma",
    "antt-valor-declarado": "0.00",
    "antt-cadunico": false,
    "antt-convencional": true,
    "antt-vagas-esgotadas": false,
    "antt-compra-online-7d": false,
    "antt-pernoite": false,
    "antt-equip-pcd": false,
  },
  "cons-antt-bagagem": {
    "cons-mode": "antt",
    "antt-cenario": "bagagem",
    "antt-perfil": "geral",
    "antt-tarifa": "200.00",
    "antt-idade": "30",
    "antt-renda": "3000.00",
    "antt-horas-antes": "6.0",
    "antt-horas-atraso": "0.0",
    "antt-peso-bagageiro": "36.0",
    "antt-peso-mao": "5.0",
    "antt-ocorrencia-bagagem": "dano_integral_extravio",
    "antt-valor-declarado": "0.00",
    "antt-cadunico": false,
    "antt-convencional": true,
    "antt-vagas-esgotadas": false,
    "antt-compra-online-7d": false,
    "antt-pernoite": false,
    "antt-equip-pcd": false,
  },
  "reg-ctb-sne-alerta": {
    "regionais-mode": "transito_ctb",
    "ctb-gravidade": "gravissima",
    "ctb-fator": "1",
    "ctb-pontos-12m": "14",
    "ctb-qtd-gravissimas": "1",
    "ctb-qtd-medias": "0",
    "ctb-dias-na": "15",
    "ctb-dias-np": "",
    "ctb-autossuspensiva": false,
    "ctb-ear": false,
    "ctb-ppd": false,
    "ctb-sem-outras": false,
    "ctb-sne-cdt": true,
    "ctb-orgao-sne": true,
    "ctb-defesa-previa": false,
  },
  "reg-ctb-art267": {
    "regionais-mode": "transito_ctb",
    "ctb-gravidade": "media",
    "ctb-fator": "1",
    "ctb-pontos-12m": "0",
    "ctb-qtd-gravissimas": "0",
    "ctb-qtd-medias": "0",
    "ctb-dias-na": "12",
    "ctb-dias-np": "",
    "ctb-autossuspensiva": false,
    "ctb-ear": false,
    "ctb-ppd": false,
    "ctb-sem-outras": true,
    "ctb-sne-cdt": true,
    "ctb-orgao-sne": true,
    "ctb-defesa-previa": false,
  },
  "reg-ctb-decadencia": {
    "regionais-mode": "transito_ctb",
    "ctb-gravidade": "grave",
    "ctb-fator": "1",
    "ctb-pontos-12m": "10",
    "ctb-qtd-gravissimas": "0",
    "ctb-qtd-medias": "0",
    "ctb-dias-na": "45",
    "ctb-dias-np": "210",
    "ctb-autossuspensiva": false,
    "ctb-ear": false,
    "ctb-ppd": false,
    "ctb-sem-outras": false,
    "ctb-sne-cdt": true,
    "ctb-orgao-sne": true,
    "ctb-defesa-previa": false,
  },
  "pcd-prio-80-super": {
    "pcd-mode": "prioridades_meia_entrada",
    "prio-idade": "82",
    "prio-dias-doacao": "30",
    "prio-renda": "2000.00",
    "prio-ingresso": "120.00",
    "prio-pcd": false,
    "prio-tea": false,
    "prio-gestante": false,
    "prio-lactante": false,
    "prio-colo": false,
    "prio-obesidade": false,
    "prio-mob-red": false,
    "prio-doador": false,
    "prio-doenca-grave": true,
    "prio-violencia": false,
    "prio-estudante": false,
    "prio-cadunico": false,
    "prio-acompanhante": false,
  },
  "pcd-prio-tea-acomp": {
    "pcd-mode": "prioridades_meia_entrada",
    "prio-idade": "12",
    "prio-dias-doacao": "30",
    "prio-renda": "2500.00",
    "prio-ingresso": "100.00",
    "prio-pcd": true,
    "prio-tea": true,
    "prio-gestante": false,
    "prio-lactante": false,
    "prio-colo": false,
    "prio-obesidade": false,
    "prio-mob-red": false,
    "prio-doador": false,
    "prio-doenca-grave": false,
    "prio-violencia": false,
    "prio-estudante": false,
    "prio-cadunico": false,
    "prio-acompanhante": true,
  },
  "pcd-prio-estudante-doador": {
    "pcd-mode": "prioridades_meia_entrada",
    "prio-idade": "23",
    "prio-dias-doacao": "40",
    "prio-renda": "1800.00",
    "prio-ingresso": "80.00",
    "prio-pcd": false,
    "prio-tea": false,
    "prio-gestante": false,
    "prio-lactante": false,
    "prio-colo": false,
    "prio-obesidade": false,
    "prio-mob-red": false,
    "prio-doador": true,
    "prio-doenca-grave": false,
    "prio-violencia": false,
    "prio-estudante": true,
    "prio-cadunico": true,
    "prio-acompanhante": false,
  },
};

function applyTabPreset(presetId) {
  const fields = TAB_PRESETS[presetId];
  if (!fields) return;
  isProgrammaticUpdate = true;
  try {
    Object.entries(fields).forEach(([id, val]) => {
      const node = el(id);
      if (!node) return;
      if (typeof val === "boolean") {
        node.checked = val;
      } else {
        node.value = val;
      }
      sharedStore.markEdited(id);
    });
  } finally {
    isProgrammaticUpdate = false;
  }
  renderSessionSyncBar();
  recomputeAll();
}

const TRIAGE_SITUATIONS = {
  demissao: [
    {
      title: "Rescisão, Férias e 13º",
      desc: "Calcule saldo, aviso prévio, multa 40% e líquidos.",
      tab: "tab-btn-clt",
      submodeSelect: "clt-mode",
      submodeValue: "rescisao",
    },
    {
      title: "Seguro-Desemprego",
      desc: "Consulte número de parcelas e valor estimado.",
      tab: "tab-btn-seguro",
    },
    {
      title: "FGTS Saque-Aniversário × Rescisão",
      desc: "Veja saldo retido e impacto na demissão.",
      tab: "tab-btn-clt",
      submodeSelect: "clt-mode",
      submodeValue: "fgts_saque_aniversario",
    },
    {
      title: "CadÚnico & Bolsa Família",
      desc: "Simule 11 benefícios sociais para perda de renda.",
      tab: "tab-btn-familia",
    },
  ],
  renda: [
    {
      title: "Assinar Carteira × Bolsa Família",
      desc: "Veja a Regra de Proteção e ganho real ao aceitar vaga.",
      tab: "tab-btn-emprego",
    },
    {
      title: "Família (11 Programas Sociais)",
      desc: "Bolsa Família, BPC/LOAS, Pé-de-Meia, Gás e Tarifas.",
      tab: "tab-btn-familia",
    },
    {
      title: "Salário Líquido, IRPF e Salário-Família",
      desc: "Descontos de INSS, isenção IR e cota por dependente.",
      tab: "tab-btn-irrf",
    },
    {
      title: "Educação (ProUni, FIES e Pé-de-Meia)",
      desc: "Bolsas, financiamento social e licenciaturas.",
      tab: "tab-btn-educacao",
      submodeSelect: "edu-mode",
      submodeValue: "prouni_fies",
    },
  ],
  saude: [
    {
      title: "Farmácia Popular",
      desc: "41 itens gratuitos/copagamento e Dignidade Menstrual.",
      tab: "tab-btn-saude",
      submodeSelect: "saude-mode",
      submodeValue: "farmacia_popular",
    },
    {
      title: "Lista de Remédios do SUS",
      desc: "Descubra se o medicamento sai no posto (UBS) ou na Farmácia de Alto Custo.",
      tab: "tab-btn-saude",
      submodeSelect: "saude-mode",
      submodeValue: "rename",
    },
    {
      title: "Falta de Medicamento no SUS",
      desc: "Temas 6/500/1234 do STF, Ouvidoria 136 e Defensoria.",
      tab: "tab-btn-saude",
      submodeSelect: "saude-mode",
      submodeValue: "falta_sus",
    },
    {
      title: "Plano de Saúde (ANS)",
      desc: "Prazos máximos de consulta/exame e negativa de cobertura.",
      tab: "tab-btn-consumidor",
      submodeSelect: "cons-mode",
      submodeValue: "ans",
    },
  ],
  consumidor: [
    {
      title: "Compras, Cobrança & CDC",
      desc: "Arrependimento 7 dias, garantia e cobrança indevida.",
      tab: "tab-btn-consumidor",
      submodeSelect: "cons-mode",
      submodeValue: "cdc",
    },
    {
      title: "Voo Atrasado ou Cancelado (ANAC)",
      desc: "Assistência material, reacomodação e reembolso.",
      tab: "tab-btn-consumidor",
      submodeSelect: "cons-mode",
      submodeValue: "anac",
    },
    {
      title: "Conta de Luz e Queda (ANEEL)",
      desc: "Falta de energia, dano elétrico e devolução.",
      tab: "tab-btn-consumidor",
      submodeSelect: "cons-mode",
      submodeValue: "aneel",
    },
    {
      title: "Celular e Internet (Anatel)",
      desc: "Cancelamento automático, cobrança e reparo.",
      tab: "tab-btn-consumidor",
      submodeSelect: "cons-mode",
      submodeValue: "anatel",
    },
  ],
  financeiro: [
    {
      title: "Golpe Pix (MED 2.0) & Conta Gratuita",
      desc: "Prazo de 80 dias no MED, Súmula 479 STJ e Pacote Essencial.",
      tab: "tab-btn-financeiro",
      submodeSelect: "fin-mode",
      submodeValue: "pix_med",
    },
    {
      title: "Rotativo 100% & Margem Consignável",
      desc: "Teto de 2x no cartão e margens INSS (45%), BPC (35%) e CLT (40%).",
      tab: "tab-btn-financeiro",
      submodeSelect: "fin-mode",
      submodeValue: "rotativo_consignado",
    },
    {
      title: "Superendividamento (Lei 14.181/2021)",
      desc: "Mínimo existencial e plano de repactuação em até 5 anos.",
      tab: "tab-btn-financeiro",
      submodeSelect: "fin-mode",
      submodeValue: "superendividamento",
    },
    {
      title: "Nome Sujo & Prescrição SPC/Serasa",
      desc: "Baixa em 5 dias úteis, falta de notificação e dívida +5 anos.",
      tab: "tab-btn-financeiro",
      submodeSelect: "fin-mode",
      submodeValue: "negativacao",
    },
  ],
  tributario_justica: [
    {
      title: "Isenção IRPF por Doença Grave (Lei 7.713/88)",
      desc: "Rol das 18 doenças, aposentadoria/pensão, Súmulas 598/627 STJ e até 60 meses.",
      tab: "tab-btn-tributario",
      submodeSelect: "trib-mode",
      submodeValue: "ir_doenca_grave",
    },
    {
      title: "Comparativo IRPF Anual (Lei 15.270/2025)",
      desc: "Simplificado R$ 17.640 × Completa + redutor até R$ 60 mil / R$ 88,2 mil.",
      tab: "tab-btn-tributario",
      submodeSelect: "trib-mode",
      submodeValue: "irpf_anual",
    },
    {
      title: "Cashback Reforma Tributária (CBS/IBS)",
      desc: "Devolução 100% CBS / 20% IBS em luz, água, gás e compras no CadÚnico.",
      tab: "tab-btn-tributario",
      submodeSelect: "trib-mode",
      submodeValue: "cashback_reforma",
    },
    {
      title: "Gratuidade de Justiça, DPU/DPE & Juizados",
      desc: "DPU (2 SM / 5 SM saúde), DPE, isenção de custas e teto JEC/JEF.",
      tab: "tab-btn-justica",
      submodeSelect: "just-mode",
      submodeValue: "gratuidade_acesso",
    },
    {
      title: "Pensão Alimentícia (Atraso, 50% e 18 Anos)",
      desc: "Prisão 3 últimas × penhora, teto 50% em folha, reajuste e Súmula 358 STJ.",
      tab: "tab-btn-justica",
      submodeSelect: "just-mode",
      submodeValue: "pensao_alimenticia",
    },
  ],
};

let cachedAllowedFieldsByTab = null;
function getAllowedFieldIdsByTab() {
  if (cachedAllowedFieldsByTab) return cachedAllowedFieldsByTab;
  const byBtn = {};
  for (const [btnId, meta] of Object.entries(CALC_META)) {
    const panel = el(meta.panelId);
    const ids = [];
    if (panel) {
      panel.querySelectorAll("input, select, textarea").forEach((node) => {
        if (node.id && !node.closest("#members-container")) {
          ids.push(node.id);
        }
      });
    }
    byBtn[btnId] = ids;
  }
  const map = {};
  for (const [btnId, canonical] of Object.entries(TAB_CANONICAL_HASH)) {
    map[canonical] = byBtn[btnId] || [];
  }
  for (const [alias, btnId] of Object.entries(TAB_HASH_ALIASES)) {
    map[alias] = byBtn[btnId] || [];
  }
  cachedAllowedFieldsByTab = map;
  return map;
}

function snapshotDefaultFormValues() {
  defaultFormSnapshot.clear();
  document.querySelectorAll("main input, main select, main textarea").forEach((node) => {
    if (
      !node.id ||
      node.id === "hub-search" ||
      node.id === "chk-session-sync" ||
      node.id === "chk-print-qr" ||
      node.closest("#members-container") ||
      node.closest("[data-report-toolbar]")
    ) {
      return;
    }
    if (node.type === "checkbox" || node.type === "radio") {
      defaultFormSnapshot.set(node.id, { kind: "checked", value: Boolean(node.checked) });
    } else {
      defaultFormSnapshot.set(node.id, { kind: "value", value: String(node.value ?? "") });
    }
  });
}

function getDefaultFieldsMap() {
  const map = {};
  for (const [id, spec] of defaultFormSnapshot.entries()) {
    map[id] = spec.value;
  }
  return map;
}

function resetPanelFieldsToDefaults(panelEl) {
  if (!panelEl) return;
  panelEl.querySelectorAll("input, select, textarea").forEach((node) => {
    if (!node.id || !defaultFormSnapshot.has(node.id)) return;
    const spec = defaultFormSnapshot.get(node.id);
    if (spec.kind === "checked") {
      node.checked = spec.value;
    } else {
      node.value = spec.value;
    }
  });
}

function captureHouseholdFromMembers() {
  if (isProgrammaticUpdate) return;
  let totalIncome = 0;
  for (const m of membersState) {
    const num = Number(String(m.renda_mensal ?? "0").replace(",", "."));
    if (Number.isFinite(num) && num > 0) totalIncome += num;
  }
  const totalStr = totalIncome > 0 ? totalIncome.toFixed(2) : "";
  sharedStore.captureHousehold(totalStr, membersState.length, { isUserEdit: true });
  renderSessionSyncBar();
}

function renderSessionSyncBar(customStatus = "") {
  const bar = el("session-sync-bar");
  const chipsContainer = el("session-sync-chips");
  const statusEl = el("session-sync-status");
  const chkSync = el("chk-session-sync");
  if (chkSync) {
    chkSync.checked = sharedStore.isSyncEnabled();
  }
  const chips = sharedStore.getSummaryChips();
  if (chipsContainer) {
    const chipNodes = chips.map((txt) => {
      const span = document.createElement("span");
      span.className = "session-chip";
      span.textContent = txt;
      return span;
    });
    chipsContainer.replaceChildren(...chipNodes);
  }
  if (statusEl) {
    if (customStatus) {
      statusEl.textContent = customStatus;
    } else if (!sharedStore.isSyncEnabled()) {
      statusEl.textContent = "Reaproveitamento pausado nesta sessão.";
    } else if (chips.length > 0) {
      statusEl.textContent = "Reaproveitando dados desta sessão:";
    } else {
      statusEl.textContent =
        "Dados comuns preenchidos aqui são reaproveitados nas outras calculadoras.";
    }
  }
  if (bar) {
    bar.hidden = !customStatus && chips.length === 0 && sharedStore.isSyncEnabled();
  }
}

function applySharedPrefillForPanel(panelId) {
  const panelEl = el(panelId);
  if (!panelEl) return;
  const controlIds = [];
  panelEl.querySelectorAll("input, select, textarea").forEach((node) => {
    if (node.id && !node.closest("#members-container")) {
      controlIds.push(node.id);
    }
  });
  const { updates } = sharedStore.computePanelPrefill(controlIds);
  if (!updates.length) return;

  isProgrammaticUpdate = true;
  try {
    for (const upd of updates) {
      const node = el(upd.id);
      if (!node) continue;
      if (upd.type === "bool") {
        node.checked = Boolean(upd.value);
      } else {
        node.value = String(upd.value);
      }
    }
  } finally {
    isProgrammaticUpdate = false;
  }
  renderSessionSyncBar();
}

function resetAllSessionState() {
  sharedStore.clear();
  pinnedScenario = null;
  isProgrammaticUpdate = true;
  try {
    for (const [id, spec] of defaultFormSnapshot.entries()) {
      const node = el(id);
      if (!node) continue;
      if (spec.kind === "checked") {
        node.checked = spec.value;
      } else {
        node.value = spec.value;
      }
    }
    if (paramsBundle) {
      loadDemoCase("caso1");
    } else {
      membersState = [createDefaultMember()];
      renderMembersEditor();
    }
  } finally {
    isProgrammaticUpdate = false;
  }
  renderSessionSyncBar("Atendimento limpo. Nenhum dado mantido na sessão.");
  if (paramsBundle) {
    recomputeAll();
  }
}

function getCurrentCanonicalTabHash() {
  if (!activeCalcKey || !CALC_META[activeCalcKey]) return "";
  const canonicalBase = TAB_CANONICAL_HASH[activeCalcKey] || CALC_META[activeCalcKey].hash;
  if (activeCalcKey === "tab-btn-clt") {
    const mode = el("clt-mode")?.value;
    if (mode === "fgts_saque_aniversario") return "fgts-saque-aniversario";
    if (mode === "ferias") return "ferias";
    if (mode === "decimo_terceiro") return "decimo-terceiro";
    if (mode === "empregado_domestico") return "empregado-domestico";
    if (mode === "adicionais_clt") return "adicionais-clt";
    return "rescisao";
  }
  if (activeCalcKey === "tab-btn-mcmv") {
    const mode = el("moradia-mode")?.value;
    if (mode === "reforma") return "reforma-casa-brasil";
    if (mode === "inquilinato") return "inquilinato";
    if (mode === "distrato") return "distrato-imovel";
    return "mcmv";
  }
  if (activeCalcKey === "tab-btn-inss") {
    const mode = el("inss-mode")?.value;
    if (mode === "incapacidade") return "incapacidade";
    if (mode === "maternidade") return "maternidade";
    if (mode === "pensao_morte") return "pensao-morte";
    return "inss";
  }
  if (activeCalcKey === "tab-btn-mei") {
    return el("mei-mode")?.value === "clt_pj" ? "clt-vs-pj" : "mei";
  }
  if (activeCalcKey === "tab-btn-pronaf") {
    return el("campo-mode")?.value === "paa" ? "paa" : "pronaf";
  }
  if (activeCalcKey === "tab-btn-credito") {
    return el("credito-mode")?.value === "move_brasil" ? "move-brasil" : "acredita";
  }
  if (activeCalcKey === "tab-btn-educacao") {
    return el("edu-mode")?.value === "pe_de_meia_lic" ? "licenciaturas" : "prouni-fies";
  }
  if (activeCalcKey === "tab-btn-pcd") {
    const pcdMode = el("pcd-mode")?.value;
    if (pcdMode === "veiculo_pcd") return "veiculo-pcd";
    if (pcdMode === "prioridades_meia_entrada") return "prioridades-meia-entrada";
    return "passe-livre-pcd";
  }
  if (activeCalcKey === "tab-btn-regionais") {
    const regMode = el("regionais-mode")?.value;
    if (regMode === "seguro_defeso") return "seguro-defeso";
    if (regMode === "transito_ctb") return "transito-ctb";
    return "cnh-social";
  }
  if (activeCalcKey === "tab-btn-consumidor") {
    const consMode = el("cons-mode")?.value || "cdc";
    return consMode === "antt" ? "onibus-antt" : consMode;
  }
  if (activeCalcKey === "tab-btn-saude") {
    const mode = el("saude-mode")?.value;
    if (mode === "rename") return "rename";
    if (mode === "falta_sus") return "falta-sus";
    return "farmacia-popular";
  }
  if (activeCalcKey === "tab-btn-financeiro") {
    const mode = el("fin-mode")?.value;
    if (mode === "rotativo_consignado") return "rotativo-consignado";
    if (mode === "superendividamento") return "superendividamento";
    if (mode === "negativacao") return "negativacao";
    return "pix-med";
  }
  if (activeCalcKey === "tab-btn-tributario") {
    const mode = el("trib-mode")?.value;
    if (mode === "irpf_anual") return "irpf-anual";
    if (mode === "cashback_reforma") return "cashback-reforma";
    return "ir-doenca-grave";
  }
  if (activeCalcKey === "tab-btn-justica") {
    const mode = el("just-mode")?.value;
    if (mode === "pensao_alimenticia") return "pensao-alimenticia";
    return "gratuidade-justica";
  }
  return canonicalBase;
}

function getSubmodeValueForCalc(calcKey) {
  if (calcKey === "tab-btn-consumidor") return el("cons-mode")?.value || "cdc";
  if (calcKey === "tab-btn-saude") return el("saude-mode")?.value || "farmacia_popular";
  if (calcKey === "tab-btn-financeiro") return el("fin-mode")?.value || "pix_med";
  if (calcKey === "tab-btn-tributario") return el("trib-mode")?.value || "ir_doenca_grave";
  if (calcKey === "tab-btn-justica") return el("just-mode")?.value || "gratuidade_acesso";
  if (calcKey === "tab-btn-clt") return el("clt-mode")?.value || "rescisao";
  if (calcKey === "tab-btn-mcmv") return el("moradia-mode")?.value || "mcmv";
  if (calcKey === "tab-btn-pcd") return el("pcd-mode")?.value || "passe_livre";
  if (calcKey === "tab-btn-regionais") return el("regionais-mode")?.value || "cnh_social";
  if (calcKey === "tab-btn-mei") return el("mei-mode")?.value || "mei";
  if (calcKey === "tab-btn-credito") return el("credito-mode")?.value || "acredita";
  if (calcKey === "tab-btn-pronaf") return el("campo-mode")?.value || "pronaf";
  if (calcKey === "tab-btn-inss") return el("inss-mode")?.value || "aposentadoria";
  if (calcKey === "tab-btn-educacao") return el("edu-mode")?.value || "prouni_fies";
  return "";
}

function getActiveSubmodeValue() {
  return getSubmodeValueForCalc(activeCalcKey);
}

function isControlHiddenInside(node, stopAt) {
  let cur = node;
  while (cur && cur !== stopAt) {
    if (cur.hasAttribute && cur.hasAttribute("hidden")) return true;
    if (cur.style && cur.style.display === "none") return true;
    cur = cur.parentElement;
  }
  return false;
}

function collectActiveFieldsMap(panelEl) {
  const fields = {};
  if (!panelEl) return fields;
  panelEl.querySelectorAll("input, select, textarea").forEach((node) => {
    if (
      !node.id ||
      node.closest("#members-container") ||
      node.closest("[data-report-toolbar]") ||
      node.type === "button" ||
      node.type === "submit" ||
      node.type === "reset" ||
      node.type === "hidden" ||
      isControlHiddenInside(node, panelEl)
    ) {
      return;
    }
    fields[node.id] =
      node.type === "checkbox" || node.type === "radio" ? Boolean(node.checked) : node.value;
  });
  return fields;
}

function getActiveCalcContext() {
  if (!activeCalcKey || !CALC_META[activeCalcKey]) return null;
  const meta = CALC_META[activeCalcKey];
  const panelEl = el(meta.panelId);
  const resultEl = el(meta.resultsId);
  const refSelect = el("ref-date-select");
  const refDateLabel =
    refSelect && refSelect.selectedOptions?.[0]
      ? refSelect.selectedOptions[0].textContent
      : getSelectedRefDate();

  const paramsList = collectPanelParameters(panelEl);
  if (activeCalcKey === "tab-btn-familia" || activeCalcKey === "tab-btn-emprego") {
    paramsList.push({
      id: "_membros_count",
      label: "Membros da família",
      value: String(membersState.length),
    });
    membersState.slice(0, 6).forEach((m, idx) => {
      paramsList.push({
        id: `_m_${idx}`,
        label: `Integrante #${idx + 1}`,
        value: `${m.idade} anos · renda R$ ${m.renda_mensal || "0.00"}`,
      });
    });
  }

  const submode = getActiveSubmodeValue();
  let legalNotice = AVISO_LEGAL;
  if (activeCalcKey === "tab-btn-consumidor") {
    legalNotice = domainEngineCache.get("consumidor.js")?.AVISO_LEGAL_CONSUMIDOR || AVISO_LEGAL;
  }
  if (activeCalcKey === "tab-btn-saude") {
    legalNotice = domainEngineCache.get("saude.js")?.AVISO_LEGAL_SAUDE || AVISO_LEGAL;
  }
  if (activeCalcKey === "tab-btn-financeiro") {
    legalNotice = domainEngineCache.get("financeiro.js")?.AVISO_LEGAL_FINANCEIRO || AVISO_LEGAL;
  }
  if (activeCalcKey === "tab-btn-tributario") {
    legalNotice = domainEngineCache.get("tributario.js")?.AVISO_LEGAL_TRIBUTARIO || AVISO_LEGAL;
  }
  if (activeCalcKey === "tab-btn-justica") {
    legalNotice = domainEngineCache.get("justica.js")?.AVISO_LEGAL_JUSTICA || AVISO_LEGAL;
  }
  if (
    activeCalcKey === "tab-btn-mcmv" &&
    (submode === "inquilinato" || submode === "distrato")
  ) {
    legalNotice =
      domainEngineCache.get("contratos_trabalho.js")?.AVISO_LEGAL_IMOBILIARIO || AVISO_LEGAL;
  }
  if (
    activeCalcKey === "tab-btn-clt" &&
    (submode === "empregado_domestico" || submode === "adicionais_clt")
  ) {
    legalNotice =
      domainEngineCache.get("contratos_trabalho.js")?.AVISO_LEGAL_TRABALHO_COMPLEMENTAR ||
      AVISO_LEGAL;
  }
  if (
    submode === "antt" ||
    submode === "transito_ctb" ||
    submode === "prioridades_meia_entrada"
  ) {
    legalNotice =
      domainEngineCache.get("mobilidade_cidadania.js")?.AVISO_LEGAL_MOBILIDADE_CIDADANIA ||
      AVISO_LEGAL;
  }

  return {
    calcKey: TAB_CANONICAL_HASH[activeCalcKey] || meta.hash,
    submode,
    canonicalHash: getCurrentCanonicalTabHash(),
    meta,
    panelEl,
    resultEl,
    refDateLabel,
    paramsList,
    legalNotice,
    generatedAtLabel: new Date().toLocaleDateString("pt-BR"),
  };
}

function buildCurrentShareUrl() {
  const ctx = getActiveCalcContext();
  if (!ctx) return "";
  const fields = collectActiveFieldsMap(ctx.panelEl);
  const includeMembers =
    activeCalcKey === "tab-btn-familia" || activeCalcKey === "tab-btn-emprego";
  const fragment = encodeShareFragment({
    tabHash: ctx.canonicalHash || ctx.meta.hash,
    refDate: getSelectedRefDate(),
    fields,
    members: includeMembers ? membersState : null,
    allowedFieldIds: Object.keys(fields),
    defaultFields: getDefaultFieldsMap(),
  });
  const base = APP_BASE_URL.href;
  return `${base}${fragment}`;
}

function refreshPrintDossierOnly() {
  const headerEl = el("print-dossier-header");
  const footerEl = el("print-dossier-footer");
  const ctx = getActiveCalcContext();
  if (!ctx) {
    if (headerEl) headerEl.replaceChildren();
    if (footerEl) footerEl.replaceChildren();
    return;
  }
  let shareUrl = "";
  if (includeQrOnPrint) {
    try {
      shareUrl = buildCurrentShareUrl();
    } catch {
      shareUrl = "";
    }
  }
  populatePrintDossier({
    headerEl,
    footerEl,
    calcTitle: ctx.meta.title,
    calcCategory: ctx.meta.category,
    refDateLabel: ctx.refDateLabel,
    paramsSummary: ctx.paramsList,
    shareUrl,
    includeQr: includeQrOnPrint,
    legalNotice: ctx.legalNotice,
    generatedAtLabel: ctx.generatedAtLabel,
  });
}

async function copyTextToClipboard(text, btn = null, successLabel = "Copiado!") {
  let ok = false;
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(text);
      ok = true;
    }
  } catch {
    ok = false;
  }
  if (!ok) {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      ok = document.execCommand("copy");
      ta.remove();
    } catch {
      ok = false;
    }
  }
  if (ok && btn) {
    const orig = btn.textContent;
    btn.textContent = successLabel;
    setTimeout(() => {
      btn.textContent = orig;
    }, 2000);
  }
  return ok;
}

async function copyCurrentSummary() {
  const ctx = getActiveCalcContext();
  if (!ctx || !ctx.resultEl) return false;
  const text = buildPlainTextSummary({
    calcTitle: ctx.meta.title,
    refDateLabel: ctx.refDateLabel,
    paramsSummary: ctx.paramsList,
    resultEl: ctx.resultEl,
    disclaimer: ctx.legalNotice,
    generatedAtLabel: ctx.generatedAtLabel,
  });
  return copyTextToClipboard(text);
}

function showModalDialog(dialogEl) {
  if (!dialogEl) return;
  if (typeof dialogEl.showModal === "function") {
    if (!dialogEl.open) dialogEl.showModal();
  } else {
    dialogEl.setAttribute("open", "");
  }
}

function closeModalDialog(dialogEl) {
  if (!dialogEl) return;
  if (typeof dialogEl.close === "function" && dialogEl.open) {
    dialogEl.close();
  } else {
    dialogEl.removeAttribute("open");
  }
}

function openShareModal() {
  const modal = el("share-modal");
  const urlInput = el("share-url-input");
  const qrContainer = el("share-qr-container");
  const qrNote = el("share-qr-note");
  if (!modal) return;

  try {
    const url = buildCurrentShareUrl();
    if (urlInput) urlInput.value = url;
    if (qrContainer) {
      qrContainer.replaceChildren();
      try {
        const svg = createQrSvgElement(document, url, {
          size: 196,
          label: "QR Code offline com os parâmetros da simulação",
        });
        qrContainer.appendChild(svg);
        if (qrNote) {
          qrNote.textContent =
            "Escaneie em outro aparelho ou compartilhe o link. Tudo vai salvo direto no endereço da página.";
        }
      } catch {
        const msg = document.createElement("p");
        msg.className = "share-qr-note";
        msg.textContent =
          "Configuração muito grande para QR Code; utilize o botão Copiar link abaixo.";
        qrContainer.appendChild(msg);
        if (qrNote) qrNote.textContent = "";
      }
    }
  } catch (err) {
    if (urlInput) urlInput.value = "";
    if (qrContainer) qrContainer.replaceChildren();
    if (qrNote) {
      qrNote.textContent =
        err instanceof Error ? err.message : "Não foi possível gerar o link.";
    }
  }
  showModalDialog(modal);
}

function openProtocolModal() {
  const ctx = getActiveCalcContext();
  const modal = el("protocol-modal");
  const textarea = el("protocol-draft-text");
  if (!ctx || !modal || !textarea) return;
  textarea.value = buildProtocolDraft({
    calcKey: ctx.calcKey,
    submode: ctx.submode,
    calcTitle: ctx.meta.title,
    refDateLabel: ctx.refDateLabel,
    paramsSummary: ctx.paramsList,
    resultEl: ctx.resultEl,
  });
  showModalDialog(modal);
}

function triggerPrintDossier() {
  refreshPrintDossierOnly();
  window.print();
}

let activeReportToolbarEl = null;
let pinnedScenario = null;

function getActiveReportToolbarEl() {
  if (!activeReportToolbarEl) {
    activeReportToolbarEl = el("active-report-toolbar");
  }
  return activeReportToolbarEl;
}

function getCompareScopeKey(ctx) {
  if (!ctx) return "";
  return `${ctx.calcKey || ""}:${ctx.submode || ""}`;
}

function extractKpiSnapshot(ctx) {
  if (!ctx || !ctx.resultEl) return null;
  const boxes = Array.from(ctx.resultEl.querySelectorAll(".kpi-box"));
  const metrics = [];
  const usedKeys = new Set();
  for (const box of boxes) {
    const label = String(box.querySelector(".kpi-label")?.textContent || "")
      .replace(/\s+/g, " ")
      .trim();
    const rawVal = String(box.querySelector(".kpi-value")?.textContent || "")
      .replace(/\s+/g, " ")
      .trim();
    if (!label || !rawVal) continue;
    const baseKey =
      label
        .toLowerCase()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_|_$/g, "") || `kpi_${metrics.length + 1}`;
    let key = baseKey;
    let suffix = 2;
    while (usedKeys.has(key)) {
      key = `${baseKey}_${suffix++}`;
    }
    usedKeys.add(key);

    const moneyMatch = rawVal.match(/^([+-])?\s*R\$\s*([+-])?\s*([\d.]+,\d{2})/);
    if (moneyMatch) {
      const sign = moneyMatch[1] === "-" || moneyMatch[2] === "-" ? "-" : "";
      const valStr = `${sign}${moneyMatch[3].replaceAll(".", "").replace(",", ".")}`;
      metrics.push({ key, label, kind: "money", value: valStr, better: "neutral" });
      continue;
    }
    const pctMatch = rawVal.match(/^([+-]?(?:\d{1,3}(?:\.\d{3})*,\d+|\d+(?:[.,]\d+)?))\s*%$/);
    if (pctMatch) {
      const rawNum = pctMatch[1].replace(/^\+/, "");
      const valStr = rawNum.includes(",")
        ? rawNum.replaceAll(".", "").replace(",", ".")
        : rawNum;
      metrics.push({ key, label, kind: "pct", value: valStr, better: "neutral" });
      continue;
    }
    const intMatch = rawVal.match(/^([+-]?\d+)$/);
    if (intMatch) {
      metrics.push({
        key,
        label,
        kind: "int",
        value: intMatch[1].replace(/^\+/, ""),
        better: "neutral",
      });
    }
  }
  return createScenarioSnapshot({
    id: getCompareScopeKey(ctx),
    label: ctx.meta?.title || "Simulação",
    summary: ctx.refDateLabel || "",
    metrics,
  });
}

function renderCompareSlot(ctx = getActiveCalcContext()) {
  const slotEl = el("eco-compare-slot");
  const mainHost = el("main-content");
  if (!slotEl) return;
  const scopeKey = getCompareScopeKey(ctx);
  if (!pinnedScenario || !ctx || !ctx.resultEl || pinnedScenario.scopeKey !== scopeKey) {
    slotEl.hidden = true;
    slotEl.innerHTML = "";
    if (mainHost && slotEl.parentElement !== mainHost) {
      mainHost.appendChild(slotEl);
    }
    return;
  }
  const currentSnapshot = extractKpiSnapshot(ctx);
  if (!currentSnapshot) {
    slotEl.hidden = true;
    slotEl.innerHTML = "";
    return;
  }
  const comparison = compareScenarios(pinnedScenario.snapshot, currentSnapshot);
  if (!comparison.rows.length) {
    slotEl.hidden = true;
    slotEl.innerHTML = "";
    return;
  }
  const anchor = ctx.resultEl.closest?.(".split-grid") || ctx.resultEl;
  if (anchor.parentElement && slotEl.previousElementSibling !== anchor) {
    anchor.after(slotEl);
  }
  renderCompareTable(slotEl, comparison, {
    titleA: `Cenário A (${pinnedScenario.label})`,
    titleB: `Cenário B (Atual · ${ctx.refDateLabel || "vigente"})`,
    heading: `Comparação A×B · ${ctx.meta?.title || ""}`,
    doc: document,
  });
  slotEl.hidden = false;
}

function mountActiveReportToolbar(ctx = getActiveCalcContext()) {
  const hostEl = getActiveReportToolbarEl();
  const scopeKey = getCompareScopeKey(ctx);
  const hasPin = Boolean(pinnedScenario && scopeKey && pinnedScenario.scopeKey === scopeKey);
  const canCompare = Boolean(ctx && extractKpiSnapshot(ctx)?.metrics?.length);
  const existingBar = hostEl?.querySelector?.("[data-report-toolbar]");
  if (existingBar) {
    const btnCompare = hostEl.querySelector("#btn-report-compare");
    if (btnCompare) {
      btnCompare.classList?.toggle?.("is-active", hasPin);
      btnCompare.textContent = hasPin ? "Atualizar Cenário A" : "Comparar A×B";
      btnCompare.disabled = !canCompare;
      btnCompare.title = !canCompare
        ? "Sem métricas numéricas comparáveis neste resultado"
        : "";
    }
    const btnClear = hostEl.querySelector("#btn-report-clear-compare");
    if (btnClear) {
      btnClear.hidden = !hasPin;
    }
    const chkPrintQr = hostEl.querySelector("#chk-print-qr");
    if (chkPrintQr) {
      chkPrintQr.checked = Boolean(includeQrOnPrint);
    }
    return;
  }
  mountReportToolbar(hostEl, {
    includeQrOnPrint,
    hasPinnedScenario: hasPin,
    canCompare,
    onPrint: triggerPrintDossier,
    onCopySummary: copyCurrentSummary,
    onOpenProtocol: openProtocolModal,
    onOpenShare: openShareModal,
    onPinCompare: () => {
      const curCtx = getActiveCalcContext();
      const snapshot = extractKpiSnapshot(curCtx);
      if (!curCtx || !snapshot || !snapshot.metrics.length) return;
      pinnedScenario = {
        scopeKey: getCompareScopeKey(curCtx),
        label: curCtx.refDateLabel || "A",
        snapshot,
      };
      refreshActiveReportChrome();
    },
    onClearCompare: () => {
      pinnedScenario = null;
      refreshActiveReportChrome();
    },
    onTogglePrintQr: (checked) => {
      includeQrOnPrint = checked;
      refreshPrintDossierOnly();
    },
  });
}

function refreshActiveReportChrome() {
  const toolbarHost = getActiveReportToolbarEl();
  const mainHost = el("main-content");
  if (!activeCalcKey || !CALC_META[activeCalcKey]) {
    if (toolbarHost) {
      toolbarHost.hidden = true;
      if (mainHost && toolbarHost.parentElement !== mainHost) {
        mainHost.prepend(toolbarHost);
      }
    }
    renderCompareSlot(null);
    refreshPrintDossierOnly();
    return;
  }
  const meta = CALC_META[activeCalcKey];
  const resultEl = el(meta.resultsId);
  const contentChildren = resultEl
    ? Array.from(resultEl.children).filter((child) => child.id !== "active-report-toolbar")
    : [];
  const hasOnlyError =
    contentChildren.length === 1 && contentChildren[0]?.classList?.contains("error-box");
  const shouldShow = Boolean(resultEl && contentChildren.length > 0 && !hasOnlyError);
  if (toolbarHost) {
    if (shouldShow && resultEl) {
      mountActiveReportToolbar(getActiveCalcContext());
      if (toolbarHost.parentElement !== resultEl || resultEl.firstElementChild !== toolbarHost) {
        resultEl.prepend(toolbarHost);
      }
      toolbarHost.hidden = false;
    } else {
      toolbarHost.hidden = true;
      if (mainHost && toolbarHost.parentElement !== mainHost) {
        mainHost.prepend(toolbarHost);
      }
    }
  }
  renderCompareSlot(shouldShow ? getActiveCalcContext() : null);
  refreshPrintDossierOnly();
}

function applyHashOrShareState(rawHash, { updateHash = false, scrollTop = false } = {}) {
  const hashClean = String(rawHash || "").trim();
  const rawMatch = hashClean.match(/^#?([a-z0-9-]+)&s=/i);
  if (rawMatch) {
    const rawSlug = rawMatch[1].toLowerCase();
    const mappedKey = CALC_META[rawSlug] ? rawSlug : TAB_HASH_ALIASES[rawSlug] || null;
    const mappedMeta = mappedKey ? CALC_META[mappedKey] : null;
    if (mappedMeta && typeof window !== "undefined") {
      const targetSlug = resolveCanonicalSlugForTarget(
        mappedKey,
        HASH_SUBMODE_MAP[rawSlug]?.value || "",
      );
      const isSingleDiff =
        document.body?.dataset?.pageMode === "single" &&
        targetSlug &&
        targetSlug !== document.body.dataset.initialCalc;
      if ((!el(mappedMeta.panelId) || isSingleDiff) && targetSlug) {
        const frag = hashClean.startsWith("#") ? hashClean : `#${hashClean}`;
        window.location.assign(new URL(`${targetSlug}/${frag}`, APP_BASE_URL).href);
        return;
      }
    }
  }

  const parsed = parseShareFragment(hashClean, {
    allowedFieldIdsByTab: getAllowedFieldIdsByTab(),
  });
  if (!parsed) {
    activateTab(hashClean, { updateHash, scrollTop });
    return;
  }
  if (!parsed.ok) {
    renderSessionSyncBar(parsed.error);
    showHub({ updateHash: false, scrollTop });
    return;
  }

  const targetKey = TAB_HASH_ALIASES[parsed.tabHash] || parsed.tabHash;
  const targetMeta = CALC_META[targetKey];
  if (targetMeta) {
    isProgrammaticUpdate = true;
    try {
      resetPanelFieldsToDefaults(el(targetMeta.panelId));
    } finally {
      isProgrammaticUpdate = false;
    }
  }

  activateTab(parsed.tabHash, {
    updateHash: false,
    scrollTop,
    skipPrefill: true,
  });

  isProgrammaticUpdate = true;
  try {
    if (parsed.refDate) {
      const refSel = el("ref-date-select");
      if (refSel && Array.from(refSel.options).some((opt) => opt.value === parsed.refDate)) {
        refSel.value = parsed.refDate;
      }
    }
    if (Array.isArray(parsed.members) && parsed.members.length > 0) {
      membersState = parsed.members.map((m) => ({ ...createDefaultMember(), ...m }));
      renderMembersEditor();
    }
    for (const [id, val] of Object.entries(parsed.fields || {})) {
      const node = el(id);
      if (!node) continue;
      if (typeof val === "boolean") {
        node.checked = val;
      } else {
        node.value = String(val);
      }
      sharedStore.markEdited(id);
    }
  } finally {
    isProgrammaticUpdate = false;
  }

  if (paramsBundle) {
    recomputeAll();
  }
  renderSessionSyncBar("Configuração carregada via link/QR no seu aparelho.");
}

function bindCitizenUxControls() {
  const syncToggle = el("chk-session-sync");
  if (syncToggle) {
    syncToggle.checked = sharedStore.isSyncEnabled();
    syncToggle.addEventListener("change", () => {
      sharedStore.setSyncEnabled(Boolean(syncToggle.checked));
      renderSessionSyncBar();
    });
  }

  const resetBtn = el("btn-new-session");
  if (resetBtn) {
    resetBtn.addEventListener("click", resetAllSessionState);
  }

  const triagePanel = el("hub-triage-panel");
  const triageBtns = Array.from(document.querySelectorAll(".triage-btn[data-triage]"));
  if (triagePanel && triageBtns.length) {
    triageBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.triage;
        const alreadyOpen = btn.classList.contains("is-active") && !triagePanel.hidden;
        triageBtns.forEach((other) => {
          other.classList.remove("is-active");
          other.setAttribute("aria-expanded", "false");
        });
        if (alreadyOpen) {
          triagePanel.hidden = true;
          triagePanel.replaceChildren();
          return;
        }
        const items = TRIAGE_SITUATIONS[key];
        if (!items) return;

        btn.classList.add("is-active");
        btn.setAttribute("aria-expanded", "true");

        const grid = document.createElement("div");
        grid.className = "triage-shortcuts-grid";
        for (const item of items) {
          const sBtn = document.createElement("button");
          sBtn.type = "button";
          sBtn.className = "triage-shortcut";
          const sTitle = document.createElement("span");
          sTitle.className = "triage-shortcut-title";
          sTitle.textContent = item.title;
          const sDesc = document.createElement("span");
          sDesc.className = "triage-shortcut-desc";
          sDesc.textContent = item.desc;
          sBtn.append(sTitle, sDesc);
          sBtn.addEventListener("click", () => {
            activateTab(item.tab, {
              updateHash: true,
              submodeSelect: item.submodeSelect || null,
              submodeValue: item.submodeValue || null,
              scrollTop: true,
            });
          });
          grid.appendChild(sBtn);
        }
        triagePanel.replaceChildren(grid);
        triagePanel.hidden = false;
      });
    });
  }

  const shareModal = el("share-modal");
  const closeShare = el("btn-close-share-modal");
  const copyShare = el("btn-copy-share-url");
  const downloadCardBtn = el("btn-download-share-card");
  if (closeShare) {
    closeShare.addEventListener("click", () => closeModalDialog(shareModal));
  }
  if (shareModal) {
    shareModal.addEventListener("click", (ev) => {
      if (ev.target === shareModal) closeModalDialog(shareModal);
    });
  }
  if (copyShare) {
    copyShare.addEventListener("click", async () => {
      const val = el("share-url-input")?.value || "";
      if (val) await copyTextToClipboard(val, copyShare, "Link copiado ✓");
    });
  }
  if (downloadCardBtn) {
    downloadCardBtn.addEventListener("click", () => {
      const ctx = getActiveCalcContext();
      if (!ctx) return;
      const slug = getActiveCanonicalSlug() || ctx.canonicalHash || "resumo";
      let shareUrl = "";
      try {
        shareUrl = buildCurrentShareUrl();
      } catch {
        shareUrl = "";
      }
      const shareNoteEl = el("share-qr-note");
      try {
        const res = downloadDireitosShareCardPng({
          doc: document,
          calcTitle: ctx.meta.title,
          calcCategory: ctx.meta.category,
          refDateLabel: ctx.refDateLabel,
          resultEl: ctx.resultEl,
          legalNotice: ctx.legalNotice,
          slug,
          shareUrl,
        });
        if (res?.ok) {
          downloadCardBtn.textContent = "Imagem baixada ✓";
          setTimeout(() => {
            downloadCardBtn.textContent = "Baixar imagem resumo (PNG)";
          }, 2200);
        } else {
          const msg = res?.error || "Não foi possível gerar a imagem resumo.";
          downloadCardBtn.textContent = "Erro ao gerar PNG";
          if (shareNoteEl) shareNoteEl.textContent = msg;
          setTimeout(() => {
            downloadCardBtn.textContent = "Baixar imagem resumo (PNG)";
          }, 2200);
        }
      } catch (err) {
        downloadCardBtn.textContent = "Erro ao gerar PNG";
        if (shareNoteEl) {
          shareNoteEl.textContent =
            err?.message || "Não foi possível gerar a imagem resumo neste navegador.";
        }
        setTimeout(() => {
          downloadCardBtn.textContent = "Baixar imagem resumo (PNG)";
        }, 2200);
      }
    });
  }

  const protocolModal = el("protocol-modal");
  const closeProtocol = el("btn-close-protocol-modal");
  const copyProtocol = el("btn-copy-protocol");
  if (closeProtocol) {
    closeProtocol.addEventListener("click", () => closeModalDialog(protocolModal));
  }
  if (protocolModal) {
    protocolModal.addEventListener("click", (ev) => {
      if (ev.target === protocolModal) closeModalDialog(protocolModal);
    });
  }
  if (copyProtocol) {
    copyProtocol.addEventListener("click", async () => {
      const val = el("protocol-draft-text")?.value || "";
      if (val) await copyTextToClipboard(val, copyProtocol, "Texto copiado ✓");
    });
  }

  mountActiveReportToolbar(getActiveCalcContext());

  window.addEventListener("beforeprint", refreshPrintDossierOnly);
}

function bindFontScale() {
  initEcoPrefs({
    cycle: "tri",
    legacyFontKey: "direitos-br:font-scale",
    themeButton: el("btn-theme-toggle"),
    fontDecBtn: el("btn-font-dec"),
    fontResetBtn: el("btn-font-reset"),
    fontIncBtn: el("btn-font-inc"),
  });
}

function normalizeSearchText(value) {
  return String(value || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function bindHubAndNavigation() {
  document.querySelectorAll(".hub-card[data-open-calc]").forEach((card) => {
    card.addEventListener("click", () => {
      const target = card.dataset.openCalc;
      const submodeSelect = card.dataset.submodeSelect || null;
      const submodeValue = card.dataset.submodeValue || null;
      activateTab(target, { updateHash: true, submodeSelect, submodeValue, scrollTop: true });
    });
  });

  const backBtn = el("btn-back-hub");
  if (backBtn) {
    backBtn.addEventListener("click", () => {
      showHub({ updateHash: true, scrollTop: true });
    });
  }

  const brandHomeLink = el("brand-home-link");
  if (brandHomeLink) {
    brandHomeLink.addEventListener("click", (event) => {
      event.preventDefault();
      showHub({ updateHash: true, scrollTop: true });
    });
  }

  document.querySelectorAll(".footer-directory a[data-open-slug]").forEach((link) => {
    link.addEventListener("click", (event) => {
      if (
        event.defaultPrevented ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey ||
        event.button !== 0
      ) {
        return;
      }
      const slug = link.dataset.openSlug;
      if (!slug) return;
      event.preventDefault();
      activateTab(slug, { updateHash: true, scrollTop: true });
    });
  });

  const quickSelect = el("quick-calc-select");
  if (quickSelect) {
    quickSelect.addEventListener("change", () => {
      if (quickSelect.value) {
        activateTab(quickSelect.value, { updateHash: true, scrollTop: true });
      }
    });

    const PALETTE_FALLBACK_KEYWORDS = {
      "bolsa-familia": "familia bolsa familia bpc loas auxilio inclusao energia luz agua gas pe de meia farmacia popular id jovem carteira idoso enem cadunico baixa renda",
      emprego: "emprego carteira assinada bolsa familia regra protecao perder beneficio trabalho salario clt",
      mcmv: "minha casa minha vida mcmv casa imovel financiamento subsidio parcela fgts moradia",
      "reforma-casa-brasil": "reforma casa brasil mcid caixa fundo social reforma telhado piso eletrica hidraulica acessibilidade fghab moradia",
      inquilinato: "aluguel locacao inquilinato lei 8245 multa proporcional caucao garantia condominio iptu despejo denuncia vazia jec",
      "distrato-imovel": "distrato imovel na planta loteamento atraso obra 180 dias tolerancia patrimonio afetacao 50 por cento arrependimento 7 dias corretagem fruicao",
      "salario-liquido": "salario liquido irrf irpf imposto renda inss fgts salario familia filhos isencao 5000 clt holerite",
      rescisao: "rescisao demissao acerto trct ferias abono pecuniario decimo terceiro 13 salario fgts multa acordo aviso previo",
      "seguro-desemprego": "seguro desemprego demitido parcelas valor domestico resgatado trabalho",
      abono: "abono salarial pis pasep abono caixa banco brasil trabalho",
      "fgts-saque-aniversario": "fgts saque aniversario saque rescisao multa 40 acordo 80 carencia 25 meses antecipacao emprestimo caixa",
      "empregado-domestico": "empregado domestico domestica guia dae esocial simples domestico lc 150 diarista inss gilrat fgts reserva 3.2 provisao ferias 13",
      "adicionais-clt": "hora extra 50 100 adicional noturno insalubridade periculosidade dsr estabilidade gestante acidente trabalho b91 cipa dirigente sindical pre aposentadoria",
      inss: "aposentadoria inss idade pontos pedagio rural professor contribuicao previdencia rgps",
      incapacidade: "auxilio doenca incapacidade temporaria salario maternidade licenca gestante pensao por morte inss beneficios",
      mei: "mei microempreendedor das boleto caminhoneiro pj clt comparador simples nacional fator r autonomo",
      acredita: "acredita primeiro passo procred 360 microcredito cadunico mei fgo credito selic mulher empreendedora",
      "move-brasil": "move brasil aplicativos uber 99 taxista entregador motoapp bicicleta caminhao onibus bndes carro financiamento",
      pronaf: "pronaf agricultura familiar rural campo caf credito financiamento jovem mulher",
      paa: "paa programa aquisicao alimentos venda governo conab caf organico cozinha solidaria leite compra institucional",
      "prouni-fies": "educacao faculdade universidade prouni bolsa 100 50 fies fies social financiamento estudantil enem cadunico",
      "pe-de-meia-licenciaturas": "pe de meia licenciaturas capes professor pedagogia enem 650 bolsa 1050 poupanca sisu prouni fies",
      "passe-livre-pcd": "pcd deficiencia passe livre interestadual onibus trem barco antt cadunico inss acompanhante",
      "isencao-veiculo-pcd": "pcd carro veiculo isencao ipi iof cbs ibs imposto seletivo lc 214 2027 tea icms ipva sisen",
      "cnh-social": "cnh social carteira motorista gratuita habilitacao lei 15153 detran cadunico toxicologico",
      "seguro-defeso": "seguro defeso pescador artesanal piracema rgp mte carteira trabalho digital cadunico 5 parcelas",
      "transito-ctb": "trânsito multa cnh pontos sne 40 advertencia 267 decadencia ppd ear ctb",
      "prioridades-meia-entrada": "atendimento prioritario superprioridade 80 meia entrada cie id jovem tea autismo doador sangue tramitacao",
      cdc: "consumidor cdc compra online arrependimento 7 dias defeito vicio 30 dias cobranca indevida dobro juizado especial jec",
      anac: "voo aviao atraso cancelamento overbooking pretericao bagagem extraviada avariada anac resolucao 400 813 des passagem aerea",
      aneel: "energia eletrica luz queimou geladeira aparelho dano eletrico pid falta luz apagao aneel 24h corte indevido religacao",
      anatel: "internet celular telefone tv anatel novo rgc fatura cobranca cancelamento multa fidelidade interrupcao corte",
      ans: "plano saude ans negativa cobertura cirurgia exame consulta urgencia prazo rn 566 rn 623 fora do rol adi 7265 stf",
      "onibus-antt": "ônibus antt interestadual passagem gratuidade idoso id jovem passe livre cancelamento 5 atraso 1h 3h bagagem 30 kg extravio",
      "farmacia-popular": "saude farmacia popular 41 itens gratuitos remedio hipertensao diabetes asma dapagliflozina fralda geriatrica dignidade menstrual absorvente meu sus digital",
      rename: "saude rename remedio sus cbaf cesaf ceaf alto custo grupo 1a 1b 2 3 lme pcdt cacon oncologia ubs farmacia estadual",
      "falta-sus": "saude falta remedio medicamento sus desabastecimento ouvidoria 136 defensoria dpe dpu juizado stf tema 6 tema 1234 sumula vinculante 60 61 210 salarios",
      "pix-med": "pix med golpe fraude banco central bc bloqueio recebedor sumula 479 pacote essencial tarifa conta gratuita cmn 3919 80 dias",
      "rotativo-consignado": "cartao credito rotativo teto 100 juros lei 14690 consignado inss bpc loas clt margem 45 35 40 desconto nao autorizado",
      superendividamento: "superendividamento dividas lei 14181 minimo existencial decreto 11567 600 plano 5 anos procon cejusc defensoria",
      negativacao: "nome sujo negativacao indevida spc serasa boa vista baixa 5 dias uteis prescricao 5 anos notificacao previa sumula 323 359 385 548",
      "ir-doenca-grave": "irpf imposto renda isencao doenca grave cancer cardiopatia lei 7713 aposentado pensao laudo oficial sumula 598 627 restituicao 5 anos",
      "irpf-anual": "irpf anual declaracao ajuste simplificado 17640 completo deducao dependente medico educacao pgbl lei 15270 isencao 5000 altas rendas",
      "cashback-reforma": "cashback reforma tributaria cbs ibs cadunico energia agua gas botijao telecom lc 214 lc 227 imposto devolucao",
      "gratuidade-justica": "gratuidade justica defensoria publica dpu dpe jec jef juizado especial sem advogado custas cpc 98 clt 40 rgps res 240",
      "pensao-alimenticia": "pensao alimenticia alimentos atraso prisao 3 parcelas penhora desconto folha 50 reajuste salario minimo maioridade 18 anos sumula 358 309 621",
    };
    const hubKwBySlug = new Map();
    document.querySelectorAll(".hub-card[data-open-calc]").forEach((card) => {
      const target =
        resolveCanonicalSlugForTarget(
          card.dataset.openCalc || "",
          card.dataset.submodeValue || "",
        ) || card.dataset.openCalc || "";
      const prev = hubKwBySlug.get(target) || "";
      hubKwBySlug.set(
        target,
        `${prev} ${card.dataset.searchTerms || ""} ${card.textContent || ""}`,
      );
    });
    const paletteItems = Array.from(quickSelect.querySelectorAll("option"))
      .filter((opt) => Boolean(opt.value))
      .map((opt) => ({
        id: opt.value,
        title: String(opt.textContent || "").replace(/\s+/g, " ").trim(),
        category: opt.closest("optgroup")?.getAttribute("label") || "Calculadoras",
        keywords: [
          opt.value,
          hubKwBySlug.get(opt.value) || "",
          PALETTE_FALLBACK_KEYWORDS[opt.value] || "",
        ]
          .filter(Boolean)
          .join(" "),
      }));
    if (paletteItems.length > 0) {
      createCommandPalette({
        items: paletteItems,
        triggerEl: el("btn-cmd-palette"),
        placeholder: "Buscar entre as 46 calculadoras (ex.: Bolsa Família, IRPF, INSS)...",
        onSelect: (item) => {
          if (item?.id) {
            activateTab(item.id, { updateHash: true, scrollTop: true });
          }
        },
      });
    }
  }

  const jumpResultBtn = el("btn-jump-result");
  if (jumpResultBtn) {
    jumpResultBtn.addEventListener("click", () => {
      const meta = activeCalcKey ? CALC_META[activeCalcKey] : null;
      const targetEl = meta ? el(meta.resultsId) : null;
      if (targetEl) {
        targetEl.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });
  }

  const searchInput = el("hub-search");
  const searchStatus = el("hub-search-status");
  const clearSearchBtn = el("btn-clear-search");
  const resetSearchBtn = el("btn-reset-search");
  const emptyState = el("hub-empty");
  const groups = Array.from(document.querySelectorAll(".hub-group"));
  const filterChips = Array.from(document.querySelectorAll(".hub-filter-chip[data-hub-filter]"));
  const totalHubCards = groups.reduce(
    (sum, group) => sum + group.querySelectorAll(".hub-card").length,
    0,
  );
  let activeHubCategory = "all";

  function syncCategoryChipState() {
    filterChips.forEach((chip) => {
      const isSelected = (chip.dataset.hubFilter || "all") === activeHubCategory;
      chip.classList.toggle("is-active", isSelected);
      chip.setAttribute("aria-pressed", isSelected ? "true" : "false");
    });
  }

  function filterHubCards() {
    const query = normalizeSearchText(searchInput ? searchInput.value : "");
    const tokens = query ? query.split(" ").filter(Boolean) : [];
    let visibleCount = 0;

    groups.forEach((group) => {
      const groupCat = group.dataset.hubCat || "";
      const categoryMatched = activeHubCategory === "all" || groupCat === activeHubCategory;
      const cards = Array.from(group.querySelectorAll(".hub-card"));
      let groupVisible = 0;
      cards.forEach((card) => {
        const haystack = normalizeSearchText(
          `${card.textContent || ""} ${card.dataset.searchTerms || ""}`,
        );
        const matched = categoryMatched && tokens.every((tok) => haystack.includes(tok));
        card.hidden = !matched;
        if (matched) {
          groupVisible += 1;
          visibleCount += 1;
        }
      });
      group.hidden = groupVisible === 0;
    });

    if (emptyState) {
      emptyState.hidden = visibleCount > 0;
    }
    if (clearSearchBtn) {
      clearSearchBtn.hidden = !query;
    }
    if (searchStatus && totalHubCards > 0) {
      if (!query && activeHubCategory === "all") {
        searchStatus.textContent = `Exibindo ${visibleCount} de ${totalHubCards} calculadoras · Pressione / para buscar`;
      } else {
        searchStatus.textContent = `Exibindo ${visibleCount} de ${totalHubCards} calculadoras`;
      }
    }
  }

  function resetSearch() {
    if (searchInput) {
      searchInput.value = "";
    }
    activeHubCategory = "all";
    syncCategoryChipState();
    filterHubCards();
    if (searchInput) {
      searchInput.focus();
    }
  }

  filterChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      activeHubCategory = chip.dataset.hubFilter || "all";
      syncCategoryChipState();
      filterHubCards();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", filterHubCards);
    searchInput.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && searchInput.value) {
        event.preventDefault();
        resetSearch();
      }
    });
    document.addEventListener("keydown", (event) => {
      if (
        event.key !== "/" ||
        event.ctrlKey ||
        event.metaKey ||
        event.altKey ||
        event.shiftKey
      ) {
        return;
      }
      const hubEl = el("calc-hub");
      if (!hubEl || hubEl.hidden) return;
      if (document.querySelector("dialog[open]")) return;
      const target = event.target;
      if (
        target instanceof HTMLElement &&
        (target.isContentEditable ||
          target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT")
      ) {
        return;
      }
      event.preventDefault();
      searchInput.focus();
    });
    filterHubCards();
  }
  if (clearSearchBtn) {
    clearSearchBtn.addEventListener("click", resetSearch);
  }
  if (resetSearchBtn) {
    resetSearchBtn.addEventListener("click", resetSearch);
  }

  function syncFromHash() {
    const h = String(window.location.hash || "").trim();
    const low = h.replace(/^#/, "").trim().toLowerCase();
    if (!low || low === "inicio" || low === "hub") {
      const pathSlug = getPathnameSlug();
      if (pathSlug && TAB_HASH_ALIASES[pathSlug]) {
        activateTab(pathSlug, { updateHash: false, scrollTop: true });
      } else {
        showHub({ updateHash: false, scrollTop: true });
      }
    } else {
      applyHashOrShareState(h, { updateHash: false, scrollTop: true });
    }
  }

  window.addEventListener("hashchange", syncFromHash);
  window.addEventListener("popstate", syncFromHash);
}

function inferInitialTarget(initialHash, initialRoute) {
  const hashClean = String(initialHash || "").trim();
  if (
    hashClean &&
    hashClean.toLowerCase() !== "#inicio" &&
    hashClean.toLowerCase() !== "#hub"
  ) {
    const firstPart = hashClean.replace(/^#/, "").split("&", 1)[0].trim().toLowerCase();
    const targetKey = CALC_META[firstPart] ? firstPart : TAB_HASH_ALIASES[firstPart] || null;
    if (targetKey && CALC_META[targetKey]) {
      const sub = HASH_SUBMODE_MAP[firstPart];
      const submodeVal = sub ? sub.value : getSubmodeValueForCalc(targetKey);
      return { calcKey: targetKey, submode: submodeVal };
    }
  }
  if (initialRoute && TAB_HASH_ALIASES[initialRoute]) {
    const targetKey = TAB_HASH_ALIASES[initialRoute];
    const sub = HASH_SUBMODE_MAP[initialRoute];
    const submodeVal = sub ? sub.value : getSubmodeValueForCalc(targetKey);
    return { calcKey: targetKey, submode: submodeVal };
  }
  return { calcKey: null, submode: "" };
}

function bindEvents() {
  const refSelectEl = el("ref-date-select");
  if (refSelectEl) {
    refSelectEl.addEventListener("change", recomputeAll);
  }
  const topPrintBtn = el("btn-print-report");
  if (topPrintBtn) {
    topPrintBtn.addEventListener("click", triggerPrintDossier);
  }

  el("preset-caso-1")?.addEventListener("click", () => loadDemoCase("caso1"));
  el("preset-caso-2")?.addEventListener("click", () => loadDemoCase("caso2"));
  el("preset-caso-3")?.addEventListener("click", () => loadDemoCase("caso3"));

  document.querySelectorAll("[data-tab-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      applyTabPreset(btn.dataset.tabPreset);
    });
  });

  el("btn-add-member")?.addEventListener("click", () => {
    membersState.push(createDefaultMember());
    renderMembersEditor();
    captureHouseholdFromMembers();
    recomputeAll();
  });

  const membersContainer = el("members-container");
  if (membersContainer) {
    membersContainer.addEventListener("click", (event) => {
      const removeBtn = event.target.closest("[data-remove-member]");
      if (!removeBtn) return;
      const idx = Number(removeBtn.dataset.removeMember);
      if (membersState.length > 1) {
        membersState.splice(idx, 1);
        renderMembersEditor();
        captureHouseholdFromMembers();
        recomputeAll();
      }
    });

    membersContainer.addEventListener("input", (event) => {
      const target = event.target;
      const idx = Number(target.dataset.idx);
      if (Number.isNaN(idx) || !membersState[idx]) return;
      if (target.dataset.mfield) {
        const key = target.dataset.mfield;
        membersState[idx][key] = target.value;
        captureHouseholdFromMembers();
        renderFamiliaResults();
        renderEmpregoResults();
        refreshActiveReportChrome();
      } else if (target.dataset.mcheck) {
        const key = target.dataset.mcheck;
        membersState[idx][key] = target.checked;
        captureHouseholdFromMembers();
        renderFamiliaResults();
        renderEmpregoResults();
        refreshActiveReportChrome();
      }
    });

    membersContainer.addEventListener("change", (event) => {
      const target = event.target;
      const idx = Number(target.dataset.idx);
      if (Number.isNaN(idx) || !membersState[idx]) return;
      if (target.dataset.mfield) {
        membersState[idx][target.dataset.mfield] = target.value;
        captureHouseholdFromMembers();
        renderFamiliaResults();
        renderEmpregoResults();
        refreshActiveReportChrome();
      } else if (target.dataset.mcheck) {
        membersState[idx][target.dataset.mcheck] = target.checked;
        captureHouseholdFromMembers();
        renderFamiliaResults();
        renderEmpregoResults();
        refreshActiveReportChrome();
      }
    });
  }

  document.querySelectorAll("main input, main select").forEach((inputEl) => {
    if (
      inputEl.id === "hub-search" ||
      inputEl.id === "chk-session-sync" ||
      inputEl.id === "chk-print-qr" ||
      inputEl.closest("#members-container") ||
      inputEl.closest("#active-report-toolbar") ||
      inputEl.closest("[data-report-toolbar]")
    ) {
      return;
    }
    const handleFieldChange = () => {
      if (!isProgrammaticUpdate && inputEl.id) {
        const val = inputEl.type === "checkbox" ? inputEl.checked : inputEl.value;
        sharedStore.capture(inputEl.id, val, { isUserEdit: true });
        renderSessionSyncBar();
      }
      recomputeAll();
    };
    inputEl.addEventListener("input", handleFieldChange);
    inputEl.addEventListener("change", handleFieldChange);
  });
}

function registerServiceWorker() {
  if (
    "serviceWorker" in navigator &&
    window.location.protocol.startsWith("http")
  ) {
    navigator.serviceWorker
      .register(new URL("sw.js", APP_BASE_URL).href, {
        scope: APP_BASE_URL.pathname,
        updateViaCache: "none",
      })
      .catch(() => {});
  }
}

async function init() {
  const footerDisclaimer = el("footer-disclaimer");
  if (footerDisclaimer) {
    footerDisclaimer.textContent = AVISO_LEGAL;
  }
  registerServiceWorker();

  snapshotDefaultFormValues();
  bindFontScale();
  bindHubAndNavigation();
  bindEvents();
  bindCitizenUxControls();

  const initialHash = String(window.location.hash || "").trim();
  const initialRoute = document.body?.dataset?.initialCalc || getPathnameSlug();
  const initialTarget = inferInitialTarget(initialHash, initialRoute);
  const initialReq = initialTarget.calcKey
    ? getRequiredResourcesForCalc(initialTarget.calcKey, initialTarget.submode)
    : { engines: [], bundles: [] };

  const [socialData] = await Promise.all([
    fetch(new URL("data/params.json", APP_BASE_URL)).then((resp) => {
      if (!resp.ok) {
        throw new Error(`Falha ao carregar parâmetros normativos (HTTP ${resp.status}).`);
      }
      return resp.json();
    }),
    ensureResources(initialReq),
  ]);
  paramsBundle = socialData;

  loadDemoCase("caso1");
  renderSessionSyncBar();

  if (
    initialHash &&
    initialHash.toLowerCase() !== "#inicio" &&
    initialHash.toLowerCase() !== "#hub"
  ) {
    applyHashOrShareState(initialHash, { updateHash: false, scrollTop: false });
  } else if (initialRoute && TAB_HASH_ALIASES[initialRoute]) {
    activateTab(initialRoute, { updateHash: false, scrollTop: false });
  } else {
    showHub({ updateHash: false, scrollTop: false });
  }

  const webMcpContext =
    (typeof document !== "undefined" && document.modelContext) ||
    (typeof navigator !== "undefined" && navigator.modelContext) ||
    null;
  if (webMcpContext && typeof webMcpContext.registerTool === "function") {
    Promise.all([
      import(new URL("webmcp.js?v=0.25.0", APP_BASE_URL)),
      ...["consumidor", "saude", "financeiro", "tributario", "justica"].map(loadDomainBundle),
    ])
      .then(([{ createWebMcpController }, consData, sauData, finData, tribData, justData]) => {
        webMcpController = createWebMcpController({
          modelContext: webMcpContext,
          bundles: {
            social: paramsBundle,
            consumidor: consData,
            saude: sauData,
            financeiro: finData,
            tributario: tribData,
            justica: justData,
          },
          openCalculator: (slug) => {
            activateTab(slug, { updateHash: true, scrollTop: true });
          },
          getActiveSlug: getActiveCanonicalSlug,
          baseUrl: APP_BASE_URL.href,
        });
        return webMcpController.init(getActiveCanonicalSlug());
      })
      .catch(() => {});
  }
}

init().catch((err) => {
  renderErrorBox(el("familia-results"), err);
  renderErrorBox(el("consumidor-results"), err);
  renderErrorBox(el("saude-results"), err);
  renderErrorBox(el("financeiro-results"), err);
  renderErrorBox(el("tributario-results"), err);
  renderErrorBox(el("justica-results"), err);
});
