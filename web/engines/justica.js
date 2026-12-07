/**
 * Motor determinístico, 100% offline e zero-PII para Acesso à Justiça & Pensão:
 * - Gratuidade de Justiça (CPC arts. 98-102), DPU (Res. CSDPU nº 240/2025), DPE e JEC/JEF/JEFP
 * - Pensão Alimentícia (Execução 3 parcelas CPC 528, desconto 50% CPC 529 § 3º, reajuste e Súmulas 309/358/621 STJ)
 *
 * Toda aritmética monetária usa BigInt em centavos / escala decimal exata, sem floats.
 */

import {
  assertZeroPii,
  formatBrlFromCents,
  fromCents,
  loadParams,
  parseDecimalParts,
  toCents,
} from "../engine.js";

export const AVISO_LEGAL_JUSTICA =
  "Resultado informativo baseado exclusivamente no Código de Processo Civil, no Código Civil, " +
  "na Lei nº 9.099/1995, na Resolução CSDPU nº 240/2025 e na jurisprudência vinculante do STJ " +
  "aplicáveis aos dados anônimos declarados. Critérios locais de cada Defensoria Pública " +
  "Estadual (DPE) devem ser confirmados na unidade do domicílio; não substitui atendimento " +
  "jurídico oficial nem constitui parecer advocatício.";

const URL_CPC = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105.htm";
const URL_JEC = "https://www.planalto.gov.br/ccivil_03/leis/l9099.htm";
const URL_JEF = "https://www.planalto.gov.br/ccivil_03/leis/leis_2001/l10259.htm";
const URL_JEFP = "https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2009/lei/l12153.htm";
const URL_DPU = "https://www.gov.br/dpu/pt-br/acesso-a-informacao/atendimento";
const URL_SUMULAS_STJ =
  "https://scon.stj.jus.br/SCON/pesquisar.jsp?b=SUMU&" +
  "livre=%40num%3D%22309%22+ou+%40num%3D%22358%22+ou+%40num%3D%22621%22";

function divHalfUpBigInt(numerator, denominator) {
  if (denominator <= 0n) {
    throw new Error("Divisor deve ser positivo.");
  }
  if (numerator === 0n) {
    return 0n;
  }
  const negative = numerator < 0n;
  const absNum = negative ? -numerator : numerator;
  const q = absNum / denominator;
  const r = absNum % denominator;
  const rounded = r * 2n >= denominator ? q + 1n : q;
  return negative ? -rounded : rounded;
}

function mulScaledHalfUp(cents, rawDecimal) {
  const factor = parseDecimalParts(rawDecimal);
  const denom = 10n ** BigInt(factor.scale);
  return divHalfUpBigInt(cents * factor.intVal, denom);
}

function normalizeNonNegativeMoneyCents(raw, fallback) {
  const s =
    raw === undefined || raw === null || raw === "" ? fallback : String(raw).trim();
  const c = toCents(s);
  return c < 0n ? 0n : c;
}

function normalizeInt(raw, fallback, min = 0, max = 1000000) {
  if (raw === undefined || raw === null || raw === "") {
    return fallback;
  }
  const n = Number(raw);
  if (!Number.isInteger(n) || n < min || n > max) {
    throw new Error(`Valor inteiro inválido: '${raw}'.`);
  }
  return n;
}

// ---------------------------------------------------------------------------
// 1. Gratuidade de Justiça, DPU/DPE e Juizados
// ---------------------------------------------------------------------------

export function evaluateGratuidadeAcesso(input, paramsBundle, referenceDate = null) {
  assertZeroPii(input);
  const { params } = loadParams(paramsBundle, referenceDate);
  const g = params.gratuidade_acesso;

  const tipoCausa = String(input.tipo_causa || "civel_consumidor_particular").trim();
  const valorCausaCents = normalizeNonNegativeMoneyCents(input.valor_causa, "15000.00");
  const rendaBrutaCents = normalizeNonNegativeMoneyCents(
    input.renda_familiar_mensal,
    "2500.00",
  );
  const deducoesCents = normalizeNonNegativeMoneyCents(
    input.gastos_saude_ou_extraordinarios_mensais,
    "0.00",
  );
  const membros = normalizeInt(input.membros_familia, 3, 1, 30);
  const recebeBfBpc = Boolean(input.recebe_bolsa_familia_ou_bpc);
  const idoso1Sm = Boolean(input.idoso_renda_ate_1sm);
  const periciaComplexa = Boolean(input.demanda_pericia_complexa);

  const rendaAferidaCents = rendaBrutaCents > deducoesCents ? rendaBrutaCents - deducoesCents : 0n;
  const rendaPerCapitaCents = divHalfUpBigInt(rendaAferidaCents, BigInt(membros));

  const smCents = toCents(g.salario_minimo);
  const tetoJecSemAdvCents = smCents * BigInt(g.jec_sem_advogado_sm);
  const tetoJecComAdvCents = smCents * BigInt(g.jec_com_advogado_sm);
  const tetoJefCents = smCents * BigInt(g.jef_teto_sm);
  const tetoCltRgpsCents = divHalfUpBigInt(
    toCents(g.teto_rgps) * toCents(g.clt_gratuidade_teto_rgps_pct),
    10000n,
  );

  const direitos = [];
  const ressalvas = [];
  const prazos = [
    {
      descricao: "Suspensão condicional de honorários/custas na gratuidade judicial",
      prazo_quantidade: Number(g.cpc_suspensao_sucumbencia_anos),
      unidade: "anos",
      data_limite: null,
      base_legal: "CPC (Lei nº 13.105/2015), art. 98, § 3º",
    },
  ];

  let defensoria = "DPE";
  let presuncaoDef = false;
  let cltObj = false;

  if (tipoCausa === "federal_inss_caixa_rfb" || tipoCausa === "saude_sus_federal") {
    defensoria = "DPU";
    const isSaude = tipoCausa === "saude_sus_federal";
    const limFamSm = isSaude ? g.dpu_saude_renda_familiar_max_sm : g.dpu_renda_familiar_max_sm;
    const limPcSm = isSaude
      ? g.dpu_saude_renda_per_capita_max_sm
      : g.dpu_renda_per_capita_max_sm;
    const tetoFamCents = mulScaledHalfUp(smCents, limFamSm);
    const tetoPcCents = mulScaledHalfUp(smCents, limPcSm);
    presuncaoDef =
      rendaAferidaCents <= tetoFamCents ||
      rendaPerCapitaCents <= tetoPcCents ||
      recebeBfBpc ||
      idoso1Sm;
    prazos.push(
      {
        descricao: "Prazo para juntar documentação complementar se DPU arquivar pedido",
        prazo_quantidade: Number(g.dpu_prazo_doc_complementar_dias),
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "Resolução CSDPU nº 240/2025, art. 10, § 1º",
      },
      {
        descricao: "Prazo para recurso contra indeferimento de atendimento na DPU",
        prazo_quantidade: Number(g.dpu_prazo_recurso_indeferimento_dias),
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "Resolução CSDPU nº 240/2025, art. 12",
      },
    );
    if (presuncaoDef) {
      direitos.push(
        `Presunção objetiva de hipossuficiência na DPU atendida (Res. CSDPU nº 240/2025: ` +
          `teto ${limFamSm} SM = ${formatBrlFromCents(tetoFamCents)} ou per capita <= ${limPcSm} SM = ` +
          `${formatBrlFromCents(tetoPcCents)}, sem necessidade de motivação adicional).`,
      );
    } else {
      ressalvas.push(
        `Renda aferida (${formatBrlFromCents(rendaAferidaCents)} / per capita ` +
          `${formatBrlFromCents(rendaPerCapitaCents)}) supera a presunção objetiva da DPU ` +
          `(${formatBrlFromCents(tetoFamCents)} / per capita ${formatBrlFromCents(tetoPcCents)}); o defensor ainda ` +
          "pode deferir por vulnerabilidade social, gastos extraordinários ou saúde (arts. 2º § 5º e 7º).",
      );
    }
  } else if (tipoCausa === "trabalhista_clt") {
    defensoria = "sindicato_oab_ou_npjs";
    cltObj = rendaAferidaCents <= tetoCltRgpsCents;
    presuncaoDef = cltObj || recebeBfBpc || idoso1Sm;
    ressalvas.push(
      "A DPU/DPE não atua ordinariamente como advogada em reclamações trabalhistas " +
        "privadas: busque sindicato da categoria, Núcleo de Prática Jurídica (NPJ) de " +
        "universidade ou advogado particular, ou utilize jus postulandi na Vara do Trabalho.",
    );
    if (cltObj) {
      direitos.push(
        `Gratuidade objetiva na Justiça do Trabalho: renda <= 40% do teto RGPS ` +
          `(${formatBrlFromCents(tetoCltRgpsCents)}, CLT art. 790, § 3º).`,
      );
    } else {
      ressalvas.push(
        `Acima de 40% do teto RGPS (${formatBrlFromCents(tetoCltRgpsCents)}), a CLT art. 790, § 4º ` +
          "exige comprovação de insuficiência de recursos para isenção de custas.",
      );
    }
  } else {
    defensoria = "DPE";
    const tetoDpeRefCents = mulScaledHalfUp(smCents, g.dpe_referencia_renda_familiar_sm);
    const tetoDpuPcCents = mulScaledHalfUp(smCents, g.dpu_renda_per_capita_max_sm);
    presuncaoDef =
      rendaAferidaCents <= tetoDpeRefCents ||
      rendaPerCapitaCents <= tetoDpuPcCents ||
      recebeBfBpc ||
      idoso1Sm;
    direitos.push(
      `Referencial nacional comum das Defensorias Estaduais (DPE): renda familiar de até ` +
        `3 SM (${formatBrlFromCents(tetoDpeRefCents)}) após deduções com saúde/extraordinários.`,
    );
    ressalvas.push(
      "Os limites de renda da Defensoria Pública Estadual (DPE) variam por resolução de cada " +
        "Estado/DF (geralmente entre 2 e 3 SM ou faixas de isenção do IR); confirme na DPE local.",
    );
  }

  let cabeSemAdv = false;
  let tetoJuizadoCents = 0n;
  let orgao = "";

  if (tipoCausa === "familia_pensao_guarda") {
    tetoJuizadoCents = 0n;
    orgao =
      "Vara de Família / CEJUSC (JEC é vedado para ações de família — Lei 9.099 art. 3º § 2º)";
    direitos.push(
      "Ações de alimentos têm rito especial (Lei nº 5.478/1968) e atendimento prioritário " +
        "em Varas de Família e Núcleos de Família da DPE/NPJ.",
    );
  } else if (tipoCausa === "federal_inss_caixa_rfb") {
    tetoJuizadoCents = tetoJefCents;
    if (valorCausaCents <= tetoJefCents && !periciaComplexa) {
      orgao = `Juizado Especial Federal (JEF <= 60 SM = ${formatBrlFromCents(tetoJefCents)})`;
      cabeSemAdv = true;
      direitos.push(
        "No JEF (<= 60 SM) não há custas judiciais em 1ª instância nem necessidade " +
          "obrigatória de advogado para ingressar (Lei nº 10.259/2001).",
      );
    } else {
      orgao = "Vara Federal Comum (valor acima de 60 SM ou necessidade de perícia complexa)";
    }
  } else if (tipoCausa === "saude_sus_federal") {
    tetoJuizadoCents = tetoJefCents;
    if (valorCausaCents <= tetoJefCents) {
      orgao = `Juizado Especial Federal (JEF — tutela de urgência saúde <= ${formatBrlFromCents(tetoJefCents)})`;
      cabeSemAdv = true;
    } else {
      orgao = "Vara Federal Comum (saúde > 60 SM / alto custo — STF Tema 1.234)";
    }
    ressalvas.push(
      "Para medicamentos acima de 210 SM ou não incorporados com impacto elevado, observe " +
        "os critérios de competência federal do STF (Temas 6, 500 e 1.234 / SV 60 e 61).",
    );
  } else if (
    tipoCausa === "saude_sus_estadual_municipal" ||
    tipoCausa === "fazenda_estadual_municipal"
  ) {
    tetoJuizadoCents = tetoJefCents;
    if (valorCausaCents <= tetoJefCents) {
      orgao = `Juizado Especial da Fazenda Pública (JEFP <= 60 SM = ${formatBrlFromCents(tetoJefCents)})`;
      cabeSemAdv = true;
      direitos.push(
        "No JEFP (<= 60 SM) há isenção de custas em 1ª instância e trâmite célere contra " +
          "Estados e Municípios (Lei nº 12.153/2009).",
      );
    } else {
      orgao = "Vara da Fazenda Pública Estadual/Municipal (causa acima de 60 SM)";
    }
  } else if (tipoCausa === "trabalhista_clt") {
    tetoJuizadoCents = tetoCltRgpsCents;
    orgao = "Vara do Trabalho (Justiça do Trabalho; rito sumaríssimo até 40 SM)";
    cabeSemAdv = true;
  } else {
    tetoJuizadoCents = tetoJecComAdvCents;
    if (periciaComplexa) {
      orgao = "Vara Cível Comum (necessidade de perícia técnica complexa afasta o JEC)";
      ressalvas.push(
        "No rito cível comum é obrigatória representação por advogado ou Defensor Público.",
      );
    } else if (valorCausaCents <= tetoJecSemAdvCents) {
      orgao = `Juizado Especial Cível (JEC até 20 SM = ${formatBrlFromCents(tetoJecSemAdvCents)} — sem advogado em 1ª instância)`;
      cabeSemAdv = true;
    } else if (valorCausaCents <= tetoJecComAdvCents) {
      orgao = `Juizado Especial Cível (JEC 20–40 SM = ${formatBrlFromCents(tetoJecComAdvCents)} — advogado/DPE obrigatório)`;
    } else {
      orgao =
        "Vara Cível Comum (valor acima de 40 SM; é possível renunciar ao excedente para usar o JEC)";
    }
  }

  direitos.push(
    "Gratuidade de Justiça no processo (CPC art. 99, § 3º): a declaração de hipossuficiência " +
      "da pessoa natural goza de presunção relativa de veracidade; o indeferimento exige intimação " +
      "prévia para comprovação (art. 99, § 2º) e suspende sucumbência por 5 anos (art. 98, § 3º).",
  );

  const status =
    presuncaoDef || cabeSemAdv
      ? presuncaoDef
        ? "direito_configurado"
        : "elegivel_com_ressalvas"
      : "atencao_procedimento";

  const citacoes = [
    {
      norma: "CPC (Lei nº 13.105/2015)",
      dispositivo: "Arts. 98 a 102",
      url_oficial: URL_CPC,
      resumo:
        "Isenta taxas, custas, perícias e depósitos recursais com presunção relativa da " +
        "declaração da pessoa natural e condição suspensiva de 5 anos.",
    },
    {
      norma: "Resolução CSDPU nº 240/2025 & Leis nº 9.099/95, 10.259/01 e 12.153/09",
      dispositivo: "Critérios DPU (2 SM / 5 SM saúde) e Juizados (20/40/60 SM)",
      url_oficial: defensoria === "DPU" ? URL_DPU : URL_JEC,
      resumo:
        "Define atendimento gratuito na DPU e alçadas de JEC (<= 20/40 SM), JEF (<= 60 SM) " +
        "e JEFP (<= 60 SM).",
    },
  ];
  if (tipoCausa === "federal_inss_caixa_rfb" || tipoCausa === "saude_sus_federal") {
    citacoes[1] = {
      norma: "Lei nº 10.259/2001 (JEF) e Resolução CSDPU nº 240/2025",
      dispositivo: "Alçada 60 SM e critérios DPU 2 SM / 0,5 SM per capita (5 SM saúde)",
      url_oficial: URL_JEF,
      resumo: "Fixa competência absoluta do JEF até 60 SM e presunção objetiva da DPU.",
    };
  } else if (
    tipoCausa === "saude_sus_estadual_municipal" ||
    tipoCausa === "fazenda_estadual_municipal"
  ) {
    citacoes[1] = {
      norma: "Lei nº 12.153/2009 (JEFP)",
      dispositivo: "Art. 2º (alçada até 60 SM)",
      url_oficial: URL_JEFP,
      resumo: "Competência do Juizado da Fazenda Pública contra Estados e Municípios até 60 SM.",
    };
  }

  const canalLabel =
    defensoria !== "sindicato_oab_ou_npjs"
      ? defensoria
      : "Sindicato / NPJ / Justiça do Trabalho";
  const passos = [
    {
      ordem: 1,
      canal: `Atendimento prévio (${canalLabel})`,
      acao:
        "Reunir comprovantes de renda/despesas médicas (ou declaração do CadÚnico/BF/BPC) " +
        "e protocolar pedido no órgão indicado.",
      documentos_sugeridos: [
        "Comprovante de renda ou extrato CadÚnico/INSS",
        "Recibos de gastos com saúde/extraordinários e documentos do conflito",
      ],
      url_oficial: defensoria === "DPU" ? URL_DPU : URL_CPC,
    },
    {
      ordem: 2,
      canal: orgao,
      acao:
        "Incluir requerimento expresso de Gratuidade de Justiça (CPC art. 98/99) na " +
        "petição inicial ou atermação do Juizado Especial.",
      documentos_sugeridos: ["Declaração de hipossuficiência", "Provas e valores cobrados"],
      url_oficial: null,
    },
  ];

  const resumo =
    `Via judicial indicada: ${orgao}. Assistência gratuita: ${defensoria} ` +
    `(${presuncaoDef ? "presunção objetiva atendida" : "avaliar vulnerabilidade/documentos"}; ` +
    `renda aferida ${formatBrlFromCents(rendaAferidaCents)}, per capita ${formatBrlFromCents(rendaPerCapitaCents)}). ` +
    "Gratuidade judicial do CPC (arts. 98–99) aplicável mediante declaração.";

  return {
    versao_parametros: params.meta.version,
    status,
    defensoria_competente: defensoria,
    presuncao_defensoria_atendida: presuncaoDef,
    gratuidade_judicial_cpc_aplicavel: true,
    clt_gratuidade_objetiva_40_rgps: cltObj,
    suspensao_sucumbencia_anos: Number(g.cpc_suspensao_sucumbencia_anos),
    orgao_judicial_indicado: orgao,
    cabe_sem_advogado_1a_instancia: cabeSemAdv,
    renda_familiar_aferida: fromCents(rendaAferidaCents),
    renda_per_capita_aferida: fromCents(rendaPerCapitaCents),
    teto_juizado_aplicavel: fromCents(tetoJuizadoCents),
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: passos,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_JUSTICA,
  };
}

// ---------------------------------------------------------------------------
// 2. Pensão Alimentícia (CPC 528/529 & Súmulas 309/358/621 STJ)
// ---------------------------------------------------------------------------

export function evaluatePensaoAlimenticia(input, paramsBundle, referenceDate = null) {
  assertZeroPii(input);
  const { params } = loadParams(paramsBundle, referenceDate);
  const pa = params.pensao_alimenticia;

  const cenario = String(input.cenario || "execucao_atraso").trim();
  const possuiTitulo =
    input.possui_titulo_judicial_ou_acordo_homologado !== undefined
      ? Boolean(input.possui_titulo_judicial_ou_acordo_homologado)
      : true;
  const parcelaCents = normalizeNonNegativeMoneyCents(input.valor_parcela_mensal, "500.00");
  const atrasadasTotal = normalizeInt(input.parcelas_atrasadas_total, 0, 0, 120);
  const ganhosLiqCents = normalizeNonNegativeMoneyCents(
    input.ganhos_liquidos_alimentante,
    "0.00",
  );
  const baseReajuste = String(input.base_reajuste || "salario_minimo").trim();
  const pctSmParts = parseDecimalParts(
    input.percentual_salario_minimo !== undefined && input.percentual_salario_minimo !== ""
      ? String(input.percentual_salario_minimo)
      : "30.00",
  );
  const indiceParts = parseDecimalParts(
    input.indice_reajuste_pct !== undefined && input.indice_reajuste_pct !== ""
      ? String(input.indice_reajuste_pct)
      : "0.00",
  );
  const idadeAlimentando = normalizeInt(input.idade_alimentando, 10, 0, 100);
  const estudante = Boolean(input.alimentando_estudante_tecnico_ou_superior);
  const rendaPropria = Boolean(input.alimentando_tem_renda_propria_suficiente);

  const tetoFolhaCents = divHalfUpBigInt(
    ganhosLiqCents * toCents(pa.limite_desconto_folha_pct_ganhos_liquidos),
    10000n,
  );
  const margemAtrasadosCents =
    tetoFolhaCents > parcelaCents ? tetoFolhaCents - parcelaCents : 0n;

  const pctSmDenom = 100n * 10n ** BigInt(pctSmParts.scale);
  let valorReajustadoCents = 0n;
  let baseAnteriorDifCents = 0n;
  if (baseReajuste === "salario_minimo") {
    const valorAntSmCents = divHalfUpBigInt(
      toCents(pa.salario_minimo_anterior) * pctSmParts.intVal,
      pctSmDenom,
    );
    valorReajustadoCents = divHalfUpBigInt(
      toCents(pa.salario_minimo) * pctSmParts.intVal,
      pctSmDenom,
    );
    baseAnteriorDifCents = parcelaCents > 0n ? parcelaCents : valorAntSmCents;
  } else {
    const idxDenom = 100n * 10n ** BigInt(indiceParts.scale);
    const factor100 = 100n * 10n ** BigInt(indiceParts.scale) + indiceParts.intVal;
    valorReajustadoCents = divHalfUpBigInt(parcelaCents * factor100, idxDenom);
    baseAnteriorDifCents = parcelaCents;
  }
  const difReajusteCents = valorReajustadoCents - baseAnteriorDifCents;

  let parcelasPrisao = 0;
  let parcelasPenhora = 0;
  let valorPrisaoCents = 0n;
  let valorPenhoraCents = 0n;
  let valorTotalAtrasoCents = 0n;
  let ritoPrisaoAplicavel = false;
  const exoneracaoProibida = idadeAlimentando >= Number(pa.idade_maioridade_civil);

  const direitos = [];
  const ressalvas = [];
  const prazos = [];
  const passos = [];
  let status = "direito_configurado";
  let resumo = "";

  if (cenario === "execucao_atraso") {
    const maxPrisao = Number(pa.max_parcelas_anteriores_rito_prisao);
    parcelasPrisao = Math.min(atrasadasTotal, maxPrisao);
    parcelasPenhora = Math.max(0, atrasadasTotal - maxPrisao);
    valorPrisaoCents = parcelaCents * BigInt(parcelasPrisao);
    valorPenhoraCents = parcelaCents * BigInt(parcelasPenhora);
    valorTotalAtrasoCents = valorPrisaoCents + valorPenhoraCents;
    ritoPrisaoAplicavel = possuiTitulo && parcelasPrisao > 0;

    prazos.push(
      {
        descricao:
          "Prazo para o devedor pagar, provar quitação ou justificar impossibilidade absoluta",
        prazo_quantidade: Number(pa.prazo_pagamento_ou_justificativa_dias),
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "CPC, art. 528, caput e §§ 1º–3º (protesto + prisão de 1 a 3 meses)",
      },
      {
        descricao:
          "Prescrição das prestações alimentícias vencidas (não corre contra absolutamente incapaz < 16 anos)",
        prazo_quantidade: Number(pa.prescricao_parcelas_vencidas_anos),
        unidade: "anos",
        data_limite: null,
        base_legal: "Código Civil, art. 206, § 2º e art. 198, I",
      },
    );

    if (!possuiTitulo) {
      status = "atencao_procedimento";
      direitos.push(
        "Sem decisão judicial ou acordo homologado prévio, é necessário primeiro ajuizar " +
          "Ação de Alimentos (com pedido liminar de alimentos provisórios — Lei 5.478/68).",
      );
      ressalvas.push(
        "Acordo apenas verbal não autoriza cumprimento de sentença nem prisão civil no " +
          "art. 528 do CPC.",
      );
      passos.push({
        ordem: 1,
        canal: "DPE / Vara de Família",
        acao: "Ingressar com Ação de Alimentos para constituir título judicial exequível.",
        documentos_sugeridos: ["Certidão do alimentando", "Despesas mensais e renda"],
        url_oficial: null,
      });
      resumo =
        "Atenção procedimental: acordo informal não permite executar sob o rito da prisão " +
        "(CPC art. 528). É necessário fixar alimentos judicialmente.";
    } else if (atrasadasTotal === 0) {
      status = "nao_aplicavel";
      direitos.push(
        "Não há parcelas em atraso declaradas para execução imediata; mantenha comprovantes.",
      );
      resumo = "Nenhuma parcela em atraso informada para execução.";
    } else {
      status = parcelasPenhora > 0 ? "elegivel_com_ressalvas" : "direito_configurado";
      direitos.push(
        `Rito da prisão civil e protesto (CPC art. 528 § 7º + Súmula 309 STJ): abrange as ` +
          `${parcelasPrisao} prestação(ões) mais recente(s) (${formatBrlFromCents(valorPrisaoCents)}) mais ` +
          `as que vencerem no curso do processo (prisão de ${pa.prisao_civil_min_meses} a ` +
          `${pa.prisao_civil_max_meses} meses em regime fechado + protesto).`,
      );
      if (parcelasPenhora > 0) {
        direitos.push(
          `Rito patrimonial / penhora (CPC art. 528 § 8º e art. 523): as ` +
            `${parcelasPenhora} parcela(s) mais antiga(s) (${formatBrlFromCents(valorPenhoraCents)}) devem ` +
            "ser cobradas em petição separada com multa de 10% + honorários de 10% (SISBAJUD, " +
            "RENAJUD e penhora de bens/salário pelo art. 833, § 2º).",
        );
      }
      if (ganhosLiqCents > 0n) {
        direitos.push(
          `Desconto em folha de parcelas vincendas + atrasadas (CPC art. 529, § 3º): ` +
            `teto total de ${formatBrlFromCents(tetoFolhaCents)}/mês (50% dos ganhos líquidos), ` +
            `deixando até ${formatBrlFromCents(margemAtrasadosCents)}/mês para abater atrasados.`,
        );
      }
      ressalvas.push(
        "Valores principais calculados sem juros legais (1% a.m.) e correção monetária " +
          "(IPCA/INPC), que incidem sobre cada parcela desde o vencimento na memória de cálculo.",
      );
      ressalvas.push(
        "Conforme a Súmula 309 STJ / art. 528 § 7º, pagar integralmente apenas parte das 3 " +
          "últimas não quita as que vencerem no curso do processo.",
      );
      passos.push({
        ordem: 1,
        canal: "Vara de Família (via DPE ou Advogado)",
        acao:
          `Protocolar cumprimento de sentença pelo art. 528 (prisão/protesto) ` +
          `para as últimas ${parcelasPrisao} parcela(s)` +
          (parcelasPenhora > 0
            ? ` e pedido separado pelo rito de penhora (art. 528 § 8º) para as ${parcelasPenhora} parcela(s) anteriores.`
            : "."),
        documentos_sugeridos: [
          "Cópia da sentença ou acordo homologado",
          "Planilha discriminada mês a mês + extratos bancários dos pagamentos",
        ],
        url_oficial: null,
      });
      resumo =
        `Atraso de ${atrasadasTotal} parcela(s) (${formatBrlFromCents(valorTotalAtrasoCents)} ` +
        `principal): ${parcelasPrisao} no rito de prisão/protesto (${formatBrlFromCents(valorPrisaoCents)})` +
        (parcelasPenhora > 0
          ? ` e ${parcelasPenhora} no rito patrimonial/penhora (${formatBrlFromCents(valorPenhoraCents)}).`
          : ".");
    }
  } else if (cenario === "reajuste_anual") {
    status = "direito_configurado";
    prazos.push({
      descricao: "Cobrança de diferenças retroativas de reajuste não pago em até 2 anos",
      prazo_quantidade: Number(pa.prescricao_parcelas_vencidas_anos),
      unidade: "anos",
      data_limite: null,
      base_legal: "Código Civil, art. 206, § 2º e art. 198, I",
    });
    if (baseReajuste === "salario_minimo") {
      direitos.push(
        `Quando vinculada a ${fromCents(toCents(input.percentual_salario_minimo || "30.00"))}% do salário mínimo, a pensão ` +
          `passa para ${formatBrlFromCents(valorReajustadoCents)}/mês com o SM de ${formatBrlFromCents(toCents(pa.salario_minimo))} ` +
          `(diferença mensal de ${formatBrlFromCents(difReajusteCents)}).`,
      );
    } else {
      direitos.push(
        `Aplicado reajuste de ${fromCents(toCents(input.indice_reajuste_pct || "0.00"))}% sobre ${formatBrlFromCents(parcelaCents)}, o ` +
          `novo valor mensal é ${formatBrlFromCents(valorReajustadoCents)} ` +
          `(acréscimo de ${formatBrlFromCents(difReajusteCents)}).`,
      );
    }
    ressalvas.push(
      "O reajuste anual segue estritamente o indexador fixado na sentença/acordo (salário " +
        "mínimo, INPC/IPCA ou percentual do salário líquido do alimentante).",
    );
    passos.push({
      ordem: 1,
      canal: "Notificação formal / Ofício ao empregador (desconto em folha)",
      acao:
        "Comunicar formalmente o novo valor atualizado ao pagador ou requerer ofício ao " +
        "RH/INSS nos próprios autos; diferenças não pagas podem ser executadas.",
      documentos_sugeridos: ["Sentença/acordo com cláusula de reajuste", "Comprovantes"],
      url_oficial: null,
    });
    resumo =
      `Valor reajustado da pensão: ${formatBrlFromCents(valorReajustadoCents)}/mês ` +
      `(variação mensal de ${formatBrlFromCents(difReajusteCents)}).`;
  } else if (cenario === "maioridade_exoneracao") {
    if (exoneracaoProibida) {
      status = rendaPropria && !estudante ? "elegivel_com_ressalvas" : "atencao_procedimento";
      direitos.push(
        "Súmula 358 do STJ: o atingimento da maioridade civil (18 anos) NÃO autoriza a " +
          "interrupção automática do pagamento da pensão alimentícia; é obrigatória decisão " +
          "judicial prévia com contraditório.",
      );
      direitos.push(
        "Interromper o pagamento por conta própria após os 18 anos configura inadimplemento " +
          "executável judicialmente (podendo gerar protesto e penhora).",
      );
      if (estudante) {
        direitos.push(
          "Jurisprudência consolidada do STJ estende a obrigação alimentar quando o filho " +
            "maior comprova matrícula e necessidade em curso técnico ou universitário " +
            "(em regra até a conclusão da graduação ou cerca de 24 anos).",
        );
      }
      ressalvas.push(
        "Súmula 621 do STJ: eventual sentença de exoneração retroage à data da citação, " +
          "vedada a devolução (irrepetibilidade) ou compensação das parcelas já pagas.",
      );
      passos.push({
        ordem: 1,
        canal: "Vara de Família (Ação de Exoneração de Alimentos — ou nos próprios autos)",
        acao:
          "O alimentante deve continuar pagando até decisão judicial ou acordo " +
          "homologado e pleitear a exoneração mediante contraditório; o alimentando " +
          "estudante deve juntar comprovante de matrícula e despesas.",
        documentos_sugeridos: [
          "Comprovante de matrícula escolar/universitária (se estudante)",
          "Comprovantes de renda própria ou mudança fática",
        ],
        url_oficial: null,
      });
      resumo =
        `Alimentando com ${idadeAlimentando} anos (>= 18): cancelamento automático é ` +
        "PROIBIDO pela Súmula 358 do STJ — exige decisão judicial com contraditório.";
    } else {
      status = "direito_configurado";
      direitos.push(
        `Alimentando menor de ${pa.idade_maioridade_civil} anos (${idadeAlimentando} anos): ` +
          "presume-se a necessidade alimentar (CC arts. 1.694–1.696).",
      );
      resumo =
        `Menor de 18 anos (${idadeAlimentando} anos): obrigação alimentar mantida com ` +
        "presunção legal de necessidade.";
    }
  } else {
    status = "elegivel_com_ressalvas";
    direitos.push(
      "Binômio necessidade × possibilidade (CC art. 1.694, § 1º): a lei NÃO fixa teto ou " +
        "percentual obrigatório de '30% do salário mínimo' — o juiz pondera as despesas do " +
        "alimentando e a capacidade econômica real de quem paga.",
      "Ação Revisional de Alimentos (CC art. 1.699): cabível a qualquer tempo para " +
        "aumentar ou reduzir o valor quando houver mudança comprovada na situação financeira.",
      "Súmula 621 do STJ: os efeitos da sentença revisional retroagem à citação, vedada a " +
        "compensação ou devolução de valores já pagos.",
    );
    if (ganhosLiqCents > 0n) {
      direitos.push(
        `Limite máximo de desconto direto em folha para alimentos + atrasados parcelados ` +
          `(CPC art. 529, § 3º): 50% dos ganhos líquidos = ${formatBrlFromCents(tetoFolhaCents)}/mês.`,
      );
    }
    ressalvas.push(
      "Desemprego ou redução salarial não autoriza redução unilateral: é necessário requerer " +
        "revisional com pedido de tutela de urgência ou acordo homologado em juízo.",
    );
    passos.push({
      ordem: 1,
      canal: "Vara de Família / CEJUSC / DPE",
      acao:
        "Reunir planilha atualizada de necessidades do alimentando e provas da " +
        "capacidade financeira atual do alimentante para revisão ou homologação de acordo.",
      documentos_sugeridos: [
        "Comprovantes de renda/despesas atuais",
        "Sentença ou acordo anterior",
      ],
      url_oficial: null,
    });
    resumo =
      "Revisão segue o binômio necessidade × possibilidade (CC art. 1.699; não existe regra " +
      "legal fixa de 30%), com efeitos retroativos à citação pela Súmula 621 do STJ.";
  }

  const citacoes = [
    {
      norma: "CPC (Lei nº 13.105/2015)",
      dispositivo: "Arts. 523, 528 (§§ 1º–8º), 529 (§ 3º) e 833 (§ 2º)",
      url_oficial: URL_CPC,
      resumo:
        "Define cumprimento de alimentos sob prisão/protesto (3 parcelas), rito de penhora " +
        "e desconto em folha até o teto de 50% dos ganhos líquidos.",
    },
    {
      norma: "Súmulas 309, 358 e 621 do STJ / Código Civil",
      dispositivo: "CC arts. 198, 206 § 2º, 1.694 e 1.699; Súmulas 309, 358 e 621 STJ",
      url_oficial: URL_SUMULAS_STJ,
      resumo:
        "Prisão pelas 3 últimas prestações (309), exigência de decisão judicial na " +
        "maioridade (358) e retroatividade à citação sem repetibilidade (621).",
    },
  ];

  return {
    versao_parametros: params.meta.version,
    status,
    cenario,
    rito_prisao_aplicavel: ritoPrisaoAplicavel,
    parcelas_rito_prisao: parcelasPrisao,
    parcelas_rito_penhora: parcelasPenhora,
    valor_principal_rito_prisao: fromCents(valorPrisaoCents),
    valor_principal_rito_penhora: fromCents(valorPenhoraCents),
    valor_total_principal_atraso: fromCents(valorTotalAtrasoCents),
    valor_parcela_reajustada: fromCents(valorReajustadoCents),
    diferenca_reajuste_mensal: fromCents(difReajusteCents),
    teto_desconto_folha_mensal: fromCents(tetoFolhaCents),
    margem_adicional_atrasados_folha: fromCents(margemAtrasadosCents),
    exoneracao_automatica_proibida: exoneracaoProibida,
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: passos,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_JUSTICA,
  };
}
