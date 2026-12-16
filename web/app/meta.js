/**
 * Metadados das 46 calculadoras, mapeamento de rotas canônicas, aliases de hash e palavras-chave da paleta.
 */

import { appState, el } from "./state.js";

export const DEFAULT_PAGE_TITLE = "direitos-br — Calculadora de Direitos Sociais";
export const DEFAULT_HERO_H1 = "Calcule seus direitos sociais, trabalhistas e do consumidor";
export const DEFAULT_HERO_SUBTITLE =
  "46 simuladores gratuitos com regras federais 2026/2027 para família, trabalho, moradia, SUS, bancos, impostos e justiça — sem cadastro.";

export const PARAM_BAR_PANELS = new Set([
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

export const CALC_META = {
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

export const TAB_HASH_ALIASES = {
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

export const TAB_CANONICAL_HASH = {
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

export const HASH_SUBMODE_MAP = {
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

export function resolveCanonicalSlugForTarget(calcKey, submodeValue = "") {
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
    if (submodeValue === "incapacidade" || submodeValue === "maternidade" || submodeValue === "pensao_morte") {
      return "incapacidade";
    }
    return "inss";
  }
  if (calcKey === "tab-btn-credito") return submodeValue === "move_brasil" ? "move-brasil" : "acredita";
  if (calcKey === "tab-btn-pronaf") return submodeValue === "paa" ? "paa" : "pronaf";
  if (calcKey === "tab-btn-educacao") return submodeValue === "pe_de_meia_lic" ? "pe-de-meia-licenciaturas" : "prouni-fies";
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
    if (submodeValue === "anac" || submodeValue === "aneel" || submodeValue === "anatel" || submodeValue === "ans") {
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

export function getSubmodeValueForCalc(calcKey) {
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

export function getActiveSubmodeValue() {
  return getSubmodeValueForCalc(appState.activeCalcKey);
}
