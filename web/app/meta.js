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

export const DISPATCH = {
  "tab-btn-familia": ["render-familia-social.js", "renderFamiliaResults", null],
  "tab-btn-emprego": ["render-familia-social.js", "renderEmpregoResults", null],
  "tab-btn-seguro": ["render-trabalho-inss.js", "renderSeguroResults", null],
  "tab-btn-abono": ["render-trabalho-inss.js", "renderAbonoResults", null],
  "tab-btn-inss": ["render-trabalho-inss.js", "renderInssResults", "syncInssGroupVisibility"],
  "tab-btn-irrf": ["render-trabalho-inss.js", "renderIrrfResults", null],
  "tab-btn-clt": ["render-trabalho-inss.js", "renderCltResults", "syncCltGroupVisibility"],
  "tab-btn-mei": ["render-trabalho-inss.js", "renderMeiPjResults", "syncMeiGroupVisibility"],
  "tab-btn-pronaf": ["render-moradia-campo-credito.js", "renderPronafResults", "syncCampoGroupVisibility"],
  "tab-btn-credito": ["render-moradia-campo-credito.js", "renderCreditoResults", "syncCreditoGroupVisibility"],
  "tab-btn-mcmv": ["render-moradia-campo-credito.js", "renderMcmvResults", "syncMoradiaGroupVisibility"],
  "tab-btn-educacao": ["render-cidadania-edu-pcd.js", "renderEducacaoResults", "syncEduGroupVisibility"],
  "tab-btn-pcd": ["render-cidadania-edu-pcd.js", "renderPcdResults", "syncPcdGroupVisibility"],
  "tab-btn-regionais": ["render-cidadania-edu-pcd.js", "renderRegionaisResults", "syncRegionaisGroupVisibility"],
  "tab-btn-consumidor": ["render-consumidor-saude.js", "renderConsumidorResults", "syncConsumidorGroupVisibility"],
  "tab-btn-saude": ["render-consumidor-saude.js", "renderSaudeResults", "syncSaudeGroupVisibility"],
  "tab-btn-financeiro": ["render-fin-trib-justica.js", "renderFinanceiroResults", "syncFinanceiroGroupVisibility"],
  "tab-btn-tributario": ["render-fin-trib-justica.js", "renderTributarioResults", "syncTributarioGroupVisibility"],
  "tab-btn-justica": ["render-fin-trib-justica.js", "renderJusticaResults", "syncJusticaGroupVisibility"],
};

export const TAB_CANONICAL_HASH = Object.fromEntries(
  Object.entries(CALC_META).map(([k, v]) => [k, v.hash]),
);

export const TAB_HASH_ALIASES = Object.assign(Object.create(null), {
  paa: "tab-btn-pronaf",
});
for (const [calcKey, aliases] of [
  ["tab-btn-familia", "familia bolsa-familia"],
  ["tab-btn-emprego", "emprego"],
  ["tab-btn-irrf", "irrf salario salario-liquido salario-familia"],
  ["tab-btn-clt", "clt rescisao ferias decimo-terceiro fgts saque-aniversario fgts-saque-aniversario empregado-domestico domestico dae adicionais-clt hora-extra estabilidade-clt"],
  ["tab-btn-mei", "mei pj simples clt-vs-pj"],
  ["tab-btn-mcmv", "mcmv reforma reforma-casa-brasil inquilinato aluguel distrato distrato-imovel"],
  ["tab-btn-seguro", "seguro seguro-desemprego"],
  ["tab-btn-abono", "abono pis"],
  ["tab-btn-inss", "inss incapacidade auxilio-doenca maternidade salario-maternidade pensao-morte"],
  ["tab-btn-pronaf", "pronaf"],
  ["tab-btn-credito", "credito acredita primeiro-passo procred procred360 move move-brasil move-aplicativos"],
  ["tab-btn-educacao", "educacao prouni fies fies-social prouni-fies licenciaturas pe-de-meia-licenciaturas"],
  ["tab-btn-pcd", "pcd passe-livre passe-livre-pcd veiculo-pcd isencao-veiculo-pcd ipi-pcd prioridades-meia-entrada meia-entrada atendimento-prioritario"],
  ["tab-btn-regionais", "regionais cnh-social seguro-defeso defeso transito-ctb transito ctb multa"],
  ["tab-btn-consumidor", "consumidor cdc anac voo aneel energia anatel telecom ans antt onibus-antt onibus plano-saude"],
  ["tab-btn-saude", "saude farmacia-popular dignidade-menstrual rename falta-sus"],
  ["tab-btn-financeiro", "financeiro pix pix-med med rotativo consignado rotativo-consignado superendividamento negativacao spc serasa nome-sujo juros juros-bancarios tema-27 bcb sgs ranking-bancos-bcb bcb-rdr rdr bancos"],
  ["tab-btn-tributario", "tributario ir-doenca-grave doenca-grave irpf-anual cashback cashback-reforma"],
  ["tab-btn-justica", "justica gratuidade gratuidade-justica dpu dpe pensao pensao-alimenticia"],
]) {
  for (const alias of aliases.split(" ")) TAB_HASH_ALIASES[alias] = calcKey;
}

export const HASH_SUBMODE_MAP = Object.create(null);
for (const [selectId, value, aliases] of [
  ["moradia-mode", "mcmv", "mcmv"],
  ["moradia-mode", "reforma", "reforma reforma-casa-brasil"],
  ["moradia-mode", "inquilinato", "inquilinato aluguel"],
  ["moradia-mode", "distrato", "distrato distrato-imovel"],
  ["inss-mode", "aposentadoria", "inss"],
  ["inss-mode", "incapacidade", "incapacidade auxilio-doenca"],
  ["inss-mode", "maternidade", "maternidade salario-maternidade"],
  ["inss-mode", "pensao_morte", "pensao-morte"],
  ["clt-mode", "rescisao", "rescisao"],
  ["clt-mode", "ferias", "ferias"],
  ["clt-mode", "decimo_terceiro", "decimo-terceiro"],
  ["clt-mode", "fgts_saque_aniversario", "fgts saque-aniversario fgts-saque-aniversario"],
  ["clt-mode", "empregado_domestico", "empregado-domestico domestico dae"],
  ["clt-mode", "adicionais_clt", "adicionais-clt hora-extra estabilidade-clt"],
  ["mei-mode", "clt_pj", "clt-vs-pj simples pj"],
  ["mei-mode", "mei", "mei"],
  ["edu-mode", "prouni_fies", "prouni fies fies-social prouni-fies"],
  ["edu-mode", "pe_de_meia_lic", "licenciaturas pe-de-meia-licenciaturas"],
  ["campo-mode", "pronaf", "pronaf"],
  ["campo-mode", "paa", "paa"],
  ["credito-mode", "acredita", "acredita primeiro-passo procred procred360"],
  ["credito-mode", "move_brasil", "move move-brasil move-aplicativos"],
  ["pcd-mode", "passe_livre", "pcd passe-livre passe-livre-pcd"],
  ["pcd-mode", "veiculo_pcd", "veiculo-pcd isencao-veiculo-pcd ipi-pcd"],
  ["pcd-mode", "prioridades_meia_entrada", "prioridades-meia-entrada meia-entrada atendimento-prioritario"],
  ["regionais-mode", "cnh_social", "regionais cnh-social"],
  ["regionais-mode", "seguro_defeso", "seguro-defeso defeso"],
  ["regionais-mode", "transito_ctb", "transito-ctb transito ctb multa"],
  ["cons-mode", "cdc", "consumidor cdc"],
  ["cons-mode", "anac", "anac voo"],
  ["cons-mode", "aneel", "aneel energia"],
  ["cons-mode", "anatel", "anatel telecom"],
  ["cons-mode", "ans", "ans plano-saude"],
  ["cons-mode", "antt", "antt onibus-antt onibus"],
  ["saude-mode", "farmacia_popular", "saude farmacia-popular dignidade-menstrual"],
  ["saude-mode", "rename", "rename"],
  ["saude-mode", "falta_sus", "falta-sus"],
  ["fin-mode", "pix_med", "financeiro pix pix-med med"],
  ["fin-mode", "juros_bancarios", "juros juros-bancarios tema-27 bcb sgs"],
  ["fin-mode", "ranking_bancos_bcb", "ranking-bancos-bcb bcb-rdr rdr bancos"],
  ["fin-mode", "rotativo_consignado", "rotativo consignado rotativo-consignado"],
  ["fin-mode", "superendividamento", "superendividamento"],
  ["fin-mode", "negativacao", "negativacao spc serasa nome-sujo"],
  ["trib-mode", "ir_doenca_grave", "tributario ir-doenca-grave doenca-grave"],
  ["trib-mode", "irpf_anual", "irpf-anual"],
  ["trib-mode", "cashback_reforma", "cashback cashback-reforma"],
  ["just-mode", "gratuidade_acesso", "justica gratuidade gratuidade-justica dpu dpe"],
  ["just-mode", "pensao_alimenticia", "pensao pensao-alimenticia"],
]) {
  for (const alias of aliases.split(" ")) HASH_SUBMODE_MAP[alias] = { selectId, value };
}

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
    if (submodeValue === "juros_bancarios") return "juros-bancarios";
    if (submodeValue === "ranking_bancos_bcb") return "ranking-bancos-bcb";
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
