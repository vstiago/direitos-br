/**
 * Motor determinístico, 100% offline e zero-PII para Direitos Tributários Cidadãos:
 * - Isenção de IRPF por Doença Grave (Lei nº 7.713/1988, art. 6º, XIV/XXI; Súmulas 598/627 STJ)
 * - Comparativo IRPF Anual (Simplificado R$ 17.640 × Completa + Redutor Lei nº 15.270/2025)
 * - Cashback da Reforma Tributária (CBS/IBS — LC nº 214/2025, LC nº 227/2026, Decreto nº 12.955/2026)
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
} from "./core.js";

export const AVISO_LEGAL_TRIBUTARIO =
  "Resultado informativo baseado exclusivamente na legislação tributária federal vigente " +
  "(Leis nº 7.713/1988, 9.250/1995, 15.191/2025 e 15.270/2025; LC nº 214/2025 e LC nº " +
  "227/2026) e na jurisprudência sumulada do STJ/STF aplicáveis aos dados anônimos " +
  "declarados. Não substitui declaração oficial no programa da Receita Federal (DIRPF/e-CAC), " +
  "análise contábil ou parecer jurídico.";

const URL_LEI_7713 = "https://www.planalto.gov.br/ccivil_03/leis/l7713.htm";
const URL_LEI_9250 = "https://www.planalto.gov.br/ccivil_03/leis/l9250.htm";
const URL_LEI_15270 = "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm";
const URL_RFB_ISENCAO =
  "https://www.gov.br/receitafederal/pt-br/canais_atendimento/fale-conosco/cidadao/" +
  "irpf/restituicao-do-imposto-de-renda/isencao-do-irpf-por-doenca-grave";
const URL_RFB_TABELAS =
  "https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas/2026";
const URL_MEU_INSS = "https://meu.inss.gov.br/";
const URL_LCP_214 = "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm";
const URL_CADUNICO = "https://cadunico.dataprev.gov.br/";

const CONDICOES_LABELS = Object.freeze({
  acidente_em_servico: "Moléstia ou aposentadoria/reforma por acidente em serviço",
  molestia_profissional: "Moléstia profissional",
  tuberculose_ativa: "Tuberculose ativa",
  alienacao_mental: "Alienação mental",
  esclerose_multipla: "Esclerose múltipla",
  neoplasia_maligna: "Neoplasia maligna (câncer)",
  cegueira: "Cegueira (inclusive monocular conforme jurisprudência)",
  hanseniase: "Hanseníase",
  paralisia_irreversivel: "Paralisia irreversível e incapacitante",
  cardiopatia_grave: "Cardiopatia grave",
  doenca_de_parkinson: "Doença de Parkinson",
  espondiloartrose_anquilosante: "Espondiloartrose anquilosante",
  nefropatia_grave: "Nefropatia grave",
  hepatopatia_grave: "Hepatopatia grave",
  doenca_de_paget: "Estados avançados da doença de Paget (osteíte deformante)",
  contaminacao_radiacao: "Contaminação por radiação",
  sida_aids: "Síndrome da imunodeficiência adquirida (SIDA/AIDS)",
  fibrose_cistica: "Fibrose cística (mucoviscidose — art. 30, § 2º, Lei nº 9.250/1995)",
  outra_nao_listada: "Outra doença fora do rol taxativo da Lei nº 7.713/1988",
});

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

function formatPtPct(rawPctStr) {
  const str = String(rawPctStr);
  return str.replace(".", ",");
}

// ---------------------------------------------------------------------------
// 1. Isenção IRPF por Doença Grave (Lei nº 7.713/1988)
// ---------------------------------------------------------------------------

export function evaluateIrDoencaGrave(input, paramsBundle, referenceDate = null) {
  assertZeroPii(input);
  const { params } = loadParams(paramsBundle, referenceDate);
  const irDg = params.ir_doenca_grave;

  const condicao = String(input.condicao_medica || "neoplasia_maligna").trim();
  const tipoRendimento = String(input.tipo_rendimento || "aposentadoria_inss_rpps").trim();
  const possuiLaudoOficial = Boolean(input.possui_laudo_medico_oficial);
  const possuiLaudoParticular =
    input.possui_laudo_medico_particular !== undefined
      ? Boolean(input.possui_laudo_medico_particular)
      : true;
  const emRemissao = Boolean(input.doenca_em_remissao_sem_sintomas);
  const irMensalCents = normalizeNonNegativeMoneyCents(input.ir_retido_mensal_medio, "0.00");
  const mesesDiag = normalizeInt(input.meses_desde_diagnostico_com_ir, 0, 0, 600);

  const noRolTaxativo =
    condicao !== "outra_nao_listada" && irDg.doencas_rol_taxativo.includes(condicao);
  const ativaPuro = tipoRendimento === "salario_ativa";
  const misto = tipoRendimento === "misto_aposentadoria_e_ativa";
  const isencaoAplicavel = noRolTaxativo && !ativaPuro;
  const isencaoParcial = isencaoAplicavel && misto;

  const mesesRestituiveis = isencaoAplicavel
    ? Math.min(mesesDiag, Number(irDg.prazo_restituicao_meses))
    : 0;
  const economiaAnualCents = isencaoAplicavel ? irMensalCents * 13n : 0n;
  const restituicaoCents = isencaoAplicavel
    ? irMensalCents * BigInt(mesesRestituiveis)
    : 0n;
  const tetoJefCents = toCents(irDg.salario_minimo) * BigInt(irDg.jef_teto_sm);
  const cabeJef = restituicaoCents <= tetoJefCents;

  const viaAdminPronta = isencaoAplicavel && possuiLaudoOficial;
  const viaJudicialDispensa =
    isencaoAplicavel && !possuiLaudoOficial && possuiLaudoParticular;

  const prazos = [
    {
      descricao: "Prazo máximo de restituição retroativa de IR retido após o diagnóstico",
      prazo_quantidade: Number(irDg.prazo_restituicao_anos),
      unidade: "anos",
      data_limite: null,
      base_legal: "CTN, art. 168, I (prescrição quinquenal de 5 anos / 60 meses)",
    },
  ];

  const citacoes = [
    {
      norma: "Lei nº 7.713/1988 e Lei nº 9.250/1995",
      dispositivo: "Art. 6º, XIV e XXI (Lei 7.713/88) e Art. 30, § 2º (Lei 9.250/95)",
      url_oficial: URL_LEI_7713,
      resumo:
        "Isenta proventos de aposentadoria, reforma, pensão e previdência complementar " +
        "para portadores das 18 condições listadas, mantendo tributação sobre salário ativo.",
    },
    {
      norma: "Súmulas 598 e 627 e Temas 250 e 1.037 do STJ / STF ADI 6.025",
      dispositivo: "Jurisprudência vinculante e sumulada",
      url_oficial: URL_LEI_9250,
      resumo:
        "Rol taxativo (Tema 250); inaplicável na ativa (Tema 1.037/ADI 6.025); dispensa " +
        "contemporaneidade dos sintomas (Súmula 627) e laudo oficial em juízo (Súmula 598).",
    },
  ];

  const direitos = [];
  const ressalvas = [];
  const passos = [];
  const condLabel = CONDICOES_LABELS[condicao] || condicao;
  let status = "nao_elegivel";
  let resumo = "";

  if (!noRolTaxativo) {
    status = "nao_elegivel";
    direitos.push(
      "O rol do art. 6º, XIV, da Lei nº 7.713/1988 é taxativo (CTN art. 111 e STJ Tema 250), " +
        "não admitindo isenção por analogia para doenças não listadas.",
    );
    ressalvas.push(
      "Caso a enfermidade tenha causado sequela específica listada (como cardiopatia grave, " +
        "nefropatia grave, cegueira ou paralisia irreversível), o médico pode avaliar laudo " +
        "específico sobre essa condição.",
    );
    passos.push({
      ordem: 1,
      canal: "Médico assistente / Declaração Completa IRPF",
      acao:
        "Embora não haja isenção automática dos proventos, despesas médicas comprovadas " +
        "continuam dedutíveis sem limite na declaração completa.",
      documentos_sugeridos: ["Recibos médicos", "Notas fiscais hospitalares"],
      url_oficial: null,
    });
    resumo =
      `Sem enquadramento no rol taxativo para '${condLabel}': o STJ (Tema 250) veda ` +
      "interpretação extensiva do art. 6º, XIV, da Lei nº 7.713/1988.";
  } else if (ativaPuro) {
    status = "nao_elegivel";
    direitos.push(
      `A condição '${condLabel}' integra o rol legal, mas a isenção do art. 6º, XIV, exige ` +
        "cumulativamente proventos de inatividade (aposentadoria, reforma ou pensão).",
    );
    ressalvas.push(
      "STF (ADI 6.025) e STJ (Tema 1.037) consolidaram que a isenção não alcança salários ou " +
        "pró-labore de trabalhador na ativa.",
    );
    passos.push({
      ordem: 1,
      canal: "INSS / RPPS (quando houver aposentadoria)",
      acao:
        "Preservar laudos e exames com a data do diagnóstico; ao se aposentar, o " +
        "direito à isenção sobre os proventos nasce imediatamente.",
      documentos_sugeridos: ["Laudos médicos datados", "Carta de concessão futura"],
      url_oficial: URL_MEU_INSS,
    });
    resumo =
      "Não elegível enquanto estiver somente na ativa: a isenção da Lei nº 7.713/1988 " +
      "exige proventos de aposentadoria, reforma ou pensão (STF ADI 6.025 / STJ Tema 1.037).";
  } else {
    status = isencaoParcial || !possuiLaudoOficial ? "elegivel_com_ressalvas" : "elegivel";
    direitos.push(
      `Isenção integral de IRRF e IRPF anual sobre proventos de inatividade/pensão ou ` +
        `previdência complementar por '${condLabel}' (Lei nº 7.713/1988, art. 6º, XIV/XXI).`,
    );
    direitos.push(
      "Manutenção da isenção mesmo em caso de remissão clínica, cura aparente ou controle " +
        "sem sintomas atuais (Súmula 627 do STJ).",
    );
    direitos.push(
      "Rendimentos isentos sob o art. 6º, XIV e XXI também ficam excluídos da base da " +
        "Tributação Mínima de Altas Rendas (Lei nº 9.250/1995, art. 16-A, § 1º, X).",
    );
    if (tipoRendimento === "previdencia_privada_complementar") {
      direitos.push(
        "Inclui complementação de aposentadoria e resgates periódicos de previdência " +
          "privada decorrentes da inatividade (jurisprudência consolidada do STJ).",
      );
    }
    if (isencaoParcial) {
      ressalvas.push(
        "Atenção: para rendimento misto, a isenção cobre APENAS os proventos de " +
          "aposentadoria/pensão; salário da ativa continua tributado (STJ Tema 1.037).",
      );
    }
    if (viaAdminPronta) {
      direitos.push(
        "Via administrativa pronta: com laudo médico oficial, é possível solicitar à fonte " +
          "pagadora (INSS/RPPS) a suspensão imediata da retenção.",
      );
    } else if (viaJudicialDispensa) {
      ressalvas.push(
        "Sem laudo médico oficial, a via administrativa pode exigir perícia no INSS/RPPS, " +
          "mas na via judicial a Súmula 598 do STJ dispensa laudo oficial se o juiz ficar " +
          "convencido por exames, biópsias e relatórios particulares.",
      );
    } else {
      ressalvas.push(
        "Providencie relatório médico circunstanciado com histórico e data de diagnóstico " +
          "ou solicite laudo pericial oficial junto à fonte pagadora.",
      );
    }

    if (mesesDiag > Number(irDg.prazo_restituicao_meses)) {
      ressalvas.push(
        `Informados ${mesesDiag} meses de IR retido, limitados pela prescrição quinquenal ` +
          `a ${irDg.prazo_restituicao_meses} meses (5 anos).`,
      );
    }
    if (emRemissao) {
      ressalvas.push(
        "Se houver negativa por 'ausência de sintomas atuais ou pós-cirurgia', invoque a " +
          "Súmula 627 do STJ.",
      );
    }
    if (!cabeJef) {
      ressalvas.push(
        `Restituição retroativa estimada (${formatBrlFromCents(restituicaoCents)}) supera ` +
          `o teto de 60 SM do Juizado Especial Federal (${formatBrlFromCents(tetoJefCents)}), exigindo ` +
          "Vara Federal Comum (com possibilidade de renúncia ao excedente para usar o JEF).",
      );
    }

    passos.push(
      {
        ordem: 1,
        canal: "Meu INSS / Órgão pagador do RPPS ou Previdência",
        acao:
          "Requerer 'Isenção de Imposto de Renda' anexando laudo pericial oficial " +
          "(ou agendar perícia oficial) com data do diagnóstico.",
        documentos_sugeridos: [
          "Laudo médico com data do diagnóstico e estágio clínico",
          "Exames comprobatórios (biópsia, ecocardiograma, laudos laboratoriais)",
        ],
        url_oficial: URL_MEU_INSS,
      },
      {
        ordem: 2,
        canal: "Receita Federal (DIRPF retificadora / PER/DCOMP) ou JEF / DPU",
        acao:
          "Retificar as declarações dos últimos até 5 anos para reaver o IR retido " +
          "desde o diagnóstico ou ingressar no Juizado Especial Federal (<= 60 SM).",
        documentos_sugeridos: [
          "Comprovantes de rendimentos dos últimos 5 anos",
          "Cópia das declarações de IRPF já transmitidas",
        ],
        url_oficial: URL_RFB_ISENCAO,
      },
    );

    resumo =
      `Isenção de IRPF aplicável para '${condLabel}'` +
      `${isencaoParcial ? " (apenas sobre proventos de inatividade)" : ""}. ` +
      `Economia anual estimada: ${formatBrlFromCents(economiaAnualCents)}; restituição ` +
      `retroativa em até ${mesesRestituiveis} meses: ${formatBrlFromCents(restituicaoCents)}.`;
  }

  return {
    versao_parametros: params.meta.version,
    status,
    no_rol_taxativo: noRolTaxativo,
    isencao_aplicavel: isencaoAplicavel,
    isencao_parcial_apenas_inatividade: isencaoParcial,
    via_administrativa_pronta: viaAdminPronta,
    via_judicial_dispensa_laudo_oficial: viaJudicialDispensa,
    meses_restituiveis: mesesRestituiveis,
    economia_anual_estimada: fromCents(economiaAnualCents),
    restituicao_retroativa_estimada: fromCents(restituicaoCents),
    cabe_jef: cabeJef,
    teto_jef: fromCents(tetoJefCents),
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: passos,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_TRIBUTARIO,
  };
}

// ---------------------------------------------------------------------------
// 2. Comparativo IRPF Anual (Simplificado × Completo + Lei nº 15.270/2025)
// ---------------------------------------------------------------------------

function calcTabelaAnualCents(baseCents, p) {
  const f1 = toCents(p.faixa_1_limite);
  const f2 = toCents(p.faixa_2_limite);
  const f3 = toCents(p.faixa_3_limite);
  const f4 = toCents(p.faixa_4_limite);

  let alRaw = "0.00";
  let dedRaw = "0.00";
  if (baseCents <= f1) {
    return 0n;
  }
  if (baseCents <= f2) {
    alRaw = p.faixa_2_aliquota;
    dedRaw = p.faixa_2_deducao;
  } else if (baseCents <= f3) {
    alRaw = p.faixa_3_aliquota;
    dedRaw = p.faixa_3_deducao;
  } else if (baseCents <= f4) {
    alRaw = p.faixa_4_aliquota;
    dedRaw = p.faixa_4_deducao;
  } else {
    alRaw = p.faixa_5_aliquota;
    dedRaw = p.faixa_5_deducao;
  }
  const al = parseDecimalParts(alRaw);
  const denom = 10n ** BigInt(al.scale);
  const dedCents = toCents(dedRaw);
  const raw = divHalfUpBigInt(baseCents * al.intVal - dedCents * denom, denom);
  return raw > 0n ? raw : 0n;
}

function calcReducaoAnualCents(rendCents, impTabelaCents, p) {
  const limIs = toCents(p.reducao_anual_isencao_limite);
  if (rendCents <= limIs) {
    const teto = toCents(p.reducao_anual_isencao_teto);
    return impTabelaCents < teto ? impTabelaCents : teto;
  }
  const limGr = toCents(p.reducao_anual_gradual_limite);
  if (rendCents <= limGr) {
    const constCents = toCents(p.reducao_anual_gradual_constante);
    const fat = parseDecimalParts(p.reducao_anual_gradual_fator);
    const denom = 10n ** BigInt(fat.scale);
    const raw = divHalfUpBigInt(constCents * denom - fat.intVal * rendCents, denom);
    if (raw <= 0n) {
      return 0n;
    }
    return raw < impTabelaCents ? raw : impTabelaCents;
  }
  return 0n;
}

export function evaluateIrpfAnual(input, paramsBundle, referenceDate = null) {
  assertZeroPii(input);
  const { params } = loadParams(paramsBundle, referenceDate);
  const p = params.irpf_anual;

  const rendCents = normalizeNonNegativeMoneyCents(
    input.rendimentos_tributaveis_anuais,
    "84000.00",
  );
  const prevCents = normalizeNonNegativeMoneyCents(
    input.contribuicao_previdencia_oficial,
    "0.00",
  );
  const nDeps = normalizeInt(input.numero_dependentes, 0, 0, 20);
  const medCents = normalizeNonNegativeMoneyCents(input.despesas_medicas_anuais, "0.00");
  const eduCents = normalizeNonNegativeMoneyCents(input.despesas_educacao_anuais, "0.00");
  const qtdEdu = normalizeInt(input.qtd_pessoas_educacao, 1, 0, 21);
  const pgblCents = normalizeNonNegativeMoneyCents(input.contribuicao_pgbl_anual, "0.00");
  const pensaoCents = normalizeNonNegativeMoneyCents(
    input.pensao_alimenticia_judicial_anual,
    "0.00",
  );
  const irrfCents = normalizeNonNegativeMoneyCents(
    input.irrf_retido_ou_carne_leao_anual,
    "0.00",
  );
  const aposentado65 = Boolean(input.aposentado_65_mais);
  const outrosCents = normalizeNonNegativeMoneyCents(
    input.outros_rendimentos_isentos_ou_exclusivos_anuais,
    "0.00",
  );

  // 1. Simplificado
  const descSimpPct = mulScaledHalfUp(rendCents, p.desconto_simplificado_pct);
  const descSimpLim = toCents(p.desconto_simplificado_limite);
  const descSimpCents = descSimpPct < descSimpLim ? descSimpPct : descSimpLim;
  const baseSimpCents = rendCents > descSimpCents ? rendCents - descSimpCents : 0n;
  const impTabSimpCents = calcTabelaAnualCents(baseSimpCents, p);
  const redSimpCents = calcReducaoAnualCents(rendCents, impTabSimpCents, p);
  const impDevSimpCents =
    impTabSimpCents > redSimpCents ? impTabSimpCents - redSimpCents : 0n;
  const saldoSimpCents = impDevSimpCents - irrfCents;

  // 2. Completo
  const dedDepCents = BigInt(nDeps) * toCents(p.deducao_dependente_anual);
  const pessoasEduEfetivas = Math.min(qtdEdu, 1 + nDeps);
  const tetoEduCents =
    BigInt(pessoasEduEfetivas) * toCents(p.limite_educacao_anual_por_pessoa);
  const dedEduCents = eduCents < tetoEduCents ? eduCents : tetoEduCents;

  const elegivelPgbl = prevCents > 0n || aposentado65;
  const tetoPgblCents = mulScaledHalfUp(rendCents, p.limite_pgbl_pct_rendimentos);
  const dedPgblCents = elegivelPgbl
    ? pgblCents < tetoPgblCents
      ? pgblCents
      : tetoPgblCents
    : 0n;

  const totalLegaisCents =
    prevCents + dedDepCents + medCents + dedEduCents + dedPgblCents + pensaoCents;
  const baseCompCents = rendCents > totalLegaisCents ? rendCents - totalLegaisCents : 0n;
  const impTabCompCents = calcTabelaAnualCents(baseCompCents, p);
  const redCompCents = calcReducaoAnualCents(rendCents, impTabCompCents, p);
  const impDevCompCents =
    impTabCompCents > redCompCents ? impTabCompCents - redCompCents : 0n;
  const saldoCompCents = impDevCompCents - irrfCents;

  let modelo = "empate";
  let melhorImpCents = impDevSimpCents;
  if (impDevSimpCents < impDevCompCents) {
    modelo = "simplificado";
    melhorImpCents = impDevSimpCents;
  } else if (impDevCompCents < impDevSimpCents) {
    modelo = "completo";
    melhorImpCents = impDevCompCents;
  }

  const diffImp = impDevSimpCents - impDevCompCents;
  const economiaCents = diffImp < 0n ? -diffImp : diffImp;
  const aliqEfetivaCents =
    rendCents > 0n ? divHalfUpBigInt(melhorImpCents * 10000n, rendCents) : 0n;
  const aliqEfetivaStr = fromCents(aliqEfetivaCents);

  const rendaGlobalCents = rendCents + outrosCents;
  const pisoAltasCents = toCents(p.altas_rendas_piso_anual);
  const alertaAltasRendas = rendaGlobalCents > pisoAltasCents;
  const pgblSemInss = pgblCents > 0n && !elegivelPgbl;

  const status =
    alertaAltasRendas || pgblSemInss || aposentado65
      ? "elegivel_com_ressalvas"
      : "elegivel";

  const direitos = [
    `Desconto simplificado anual elevado para até ${formatBrlFromCents(descSimpLim)} ` +
      "a partir do ano-calendário 2026 (Lei nº 9.250/1995, art. 10, X, Lei nº 15.270/2025).",
    `Redução anual do art. 11-A sobre o rendimento tributável bruto: isenção até ` +
      `${formatBrlFromCents(toCents(p.reducao_anual_isencao_limite))} e transição até ` +
      `${formatBrlFromCents(toCents(p.reducao_anual_gradual_limite))}.`,
    "Despesas médicas comprovadas e pensão alimentícia judicial não têm teto na Completa.",
  ];

  const ressalvas = [];
  if (alertaAltasRendas) {
    ressalvas.push(
      `Renda global informada (${formatBrlFromCents(rendaGlobalCents)}) supera ` +
        `${formatBrlFromCents(pisoAltasCents)}: sujeita à Tributação Mínima Anual de Altas ` +
        "Rendas (art. 16-A da Lei nº 9.250/1995, alíquota progressiva até 10% em R$ 1,2 milhão), " +
        "observado o redutor do art. 16-B e exclusões (poupança, LCI/LCA, CRI/CRA, moléstia grave).",
    );
  }
  if (pgblSemInss) {
    ressalvas.push(
      "Aporte em PGBL só é dedutível (até 12%) quando há contribuição simultânea à " +
        "Previdência Oficial (INSS/RPPS) ou condição de aposentado/pensionista com 65+ anos.",
    );
  } else if (pgblCents > tetoPgblCents && elegivelPgbl) {
    ressalvas.push(
      `PGBL limitado ao teto de 12% dos rendimentos tributáveis (${formatBrlFromCents(tetoPgblCents)}).`,
    );
  }
  if (eduCents > tetoEduCents) {
    ressalvas.push(
      `Despesas com instrução limitadas a ${formatBrlFromCents(toCents(p.limite_educacao_anual_por_pessoa))} ` +
        `por pessoa (${pessoasEduEfetivas} pessoa(s) = ${formatBrlFromCents(tetoEduCents)}).`,
    );
  }
  if (aposentado65) {
    ressalvas.push(
      `Contribuinte 65+ anos possui ainda parcela isenta extra de até ` +
        `${formatBrlFromCents(toCents(p.parcela_isenta_65_anos_anual))}/ano nos proventos de aposentadoria/pensão.`,
    );
  }
  if (rendCents > 0n && rendCents <= toCents(p.reducao_anual_gradual_limite)) {
    ressalvas.push(
      "Importante: caso tenha recebido de duas fontes abaixo de R$ 5 mil/mês cada, a soma " +
        "anual entra na faixa do ajuste anual e pode gerar imposto complementar na DAA.",
    );
  }

  const prazos = [
    {
      descricao: "Prazo legal padrão de entrega da Declaração de Ajuste Anual do IRPF",
      prazo_quantidade: 1,
      unidade: "anos",
      data_limite: null,
      base_legal: "Lei nº 9.250/1995, art. 7º e IN RFB anual vigente",
    },
  ];
  const citacoes = [
    {
      norma: "Lei nº 15.270/2025 e Lei nº 9.250/1995",
      dispositivo: "Arts. 8º, 10 (inc. X), 11-A e 16-A",
      url_oficial: URL_LEI_15270,
      resumo:
        "Define o desconto simplificado de R$ 17.640,00, a redução anual até R$ 88.200,00 " +
        "e a tributação mínima para rendas globais acima de R$ 600 mil/ano.",
    },
    {
      norma: "Tabelas Progressivas Anuais da Receita Federal / Lei nº 15.191/2025",
      dispositivo: "Tabela de Incidência Anual 2026 (DIRPF 2027)",
      url_oficial: URL_RFB_TABELAS,
      resumo: "Fixa faixas anuais de 0% a 27,5%, R$ 2.275,08/dep e R$ 3.561,50 educação.",
    },
  ];
  const passos = [
    {
      ordem: 1,
      canal: "Meu Imposto de Renda / PGD DIRPF ou e-CAC",
      acao:
        `Conferir os informes de rendimento, comparar as duas abas na declaração ` +
        `pré-preenchida e optar pelo modelo '${modelo}' (se não houver empate).`,
      documentos_sugeridos: [
        "Informes de rendimentos (inclusive 13º separado)",
        "Recibos médicos, comprovantes de ensino e previdência",
      ],
      url_oficial: URL_LEI_9250,
    },
  ];

  const melhorSaldoCents = modelo === "completo" ? saldoCompCents : saldoSimpCents;
  const saldoTxt =
    melhorSaldoCents < 0n
      ? `restituição estimada de ${formatBrlFromCents(-melhorSaldoCents)}`
      : `imposto a pagar estimado de ${formatBrlFromCents(melhorSaldoCents)}`;
  const resumo =
    modelo === "empate"
      ? `Empate entre Simplificada e Completa: imposto devido de ${formatBrlFromCents(melhorImpCents)} ` +
        `(alíquota efetiva ${aliqEfetivaStr}%, ${saldoTxt}).`
      : `Declaração '${modelo}' é mais vantajosa: imposto devido de ${formatBrlFromCents(melhorImpCents)} ` +
        `(economia de ${formatBrlFromCents(economiaCents)} sobre a outra opção; ` +
        `alíquota efetiva ${aliqEfetivaStr}%, ${saldoTxt}).`;

  return {
    versao_parametros: params.meta.version,
    status,
    rendimentos_tributaveis_anuais: fromCents(rendCents),
    desconto_simplificado: fromCents(descSimpCents),
    base_simplificada: fromCents(baseSimpCents),
    imposto_tabela_simplificado: fromCents(impTabSimpCents),
    reducao_lei_15270_simplificado: fromCents(redSimpCents),
    imposto_devido_simplificado: fromCents(impDevSimpCents),
    saldo_simplificado: fromCents(saldoSimpCents),
    deducao_dependentes: fromCents(dedDepCents),
    deducao_educacao_aproveitada: fromCents(dedEduCents),
    deducao_pgbl_aproveitada: fromCents(dedPgblCents),
    total_deducoes_legais: fromCents(totalLegaisCents),
    base_completa: fromCents(baseCompCents),
    imposto_tabela_completa: fromCents(impTabCompCents),
    reducao_lei_15270_completa: fromCents(redCompCents),
    imposto_devido_completa: fromCents(impDevCompCents),
    saldo_completo: fromCents(saldoCompCents),
    modelo_mais_vantajoso: modelo,
    economia_escolha: fromCents(economiaCents),
    aliquota_efetiva_melhor_pct: aliqEfetivaStr,
    alerta_altas_rendas: alertaAltasRendas,
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: passos,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_TRIBUTARIO,
  };
}

// ---------------------------------------------------------------------------
// 3. Cashback da Reforma Tributária (CBS/IBS — LC nº 214/2025)
// ---------------------------------------------------------------------------

export function evaluateCashbackReforma(input, paramsBundle, referenceDate = null) {
  assertZeroPii(input);
  const { params } = loadParams(paramsBundle, referenceDate);
  const cb = params.cashback_reforma;

  const inscrito = input.inscrito_cadunico !== undefined ? Boolean(input.inscrito_cadunico) : true;
  const cpfRegular = input.cpf_regular !== undefined ? Boolean(input.cpf_regular) : true;
  const resideBr =
    input.reside_no_brasil !== undefined ? Boolean(input.reside_no_brasil) : true;
  const rendaCents = normalizeNonNegativeMoneyCents(input.renda_familiar_mensal, "1621.00");
  const membros = normalizeInt(input.membros_familia, 3, 1, 30);
  const energiaCents = normalizeNonNegativeMoneyCents(input.gasto_mensal_energia, "150.00");
  const aguaCents = normalizeNonNegativeMoneyCents(input.gasto_mensal_agua_esgoto, "90.00");
  const gasCents = normalizeNonNegativeMoneyCents(
    input.gasto_mensal_gas_botijao_ou_canalizado,
    "110.00",
  );
  const telecomCents = normalizeNonNegativeMoneyCents(input.gasto_mensal_telecom, "80.00");
  const demaisCents = normalizeNonNegativeMoneyCents(
    input.gasto_mensal_demais_itens_tributados,
    "400.00",
  );

  const rendaPerCapitaCents = divHalfUpBigInt(rendaCents, BigInt(membros));
  const limPerCapitaCents = mulScaledHalfUp(
    toCents(cb.salario_minimo),
    cb.limite_renda_per_capita_sm,
  );
  const criteriosElegiveis =
    inscrito && cpfRegular && resideBr && rendaPerCapitaCents <= limPerCapitaCents;

  const gastoEssCents = energiaCents + aguaCents + gasCents + telecomCents;
  const alCbsBps = toCents(cb.aliquota_ref_cbs_estimada_pct);
  const alIbsBps = toCents(cb.aliquota_ref_ibs_estimada_pct);
  const divisorBps = 10000n + alCbsBps + alIbsBps;

  let cb2027Cents = 0n;
  let cbPlenoCents = 0n;
  let anual2027Cents = 0n;
  let anualPlenoCents = 0n;
  let vigenteDataCents = 0n;
  let status = "nao_elegivel";

  if (criteriosElegiveis) {
    const tribCbsEss = divHalfUpBigInt(gastoEssCents * alCbsBps, divisorBps);
    const tribIbsEss = divHalfUpBigInt(gastoEssCents * alIbsBps, divisorBps);
    const cbCbsEss = divHalfUpBigInt(
      tribCbsEss * toCents(cb.cbs_essenciais_devolucao_pct),
      10000n,
    );
    const cbIbsEss = divHalfUpBigInt(
      tribIbsEss * toCents(cb.ibs_essenciais_devolucao_pct),
      10000n,
    );

    const tribCbsGer = divHalfUpBigInt(demaisCents * alCbsBps, divisorBps);
    const tribIbsGer = divHalfUpBigInt(demaisCents * alIbsBps, divisorBps);
    const cbCbsGer = divHalfUpBigInt(
      tribCbsGer * toCents(cb.cbs_geral_devolucao_pct),
      10000n,
    );
    const cbIbsGer = divHalfUpBigInt(
      tribIbsGer * toCents(cb.ibs_geral_devolucao_pct),
      10000n,
    );

    cb2027Cents = cbCbsEss + cbCbsGer;
    cbPlenoCents = cb2027Cents + cbIbsEss + cbIbsGer;
    anual2027Cents = cb2027Cents * 12n;
    anualPlenoCents = cbPlenoCents * 12n;
    vigenteDataCents = cb.cashback_cbs_ativo ? cb2027Cents : 0n;
    status = cb.cashback_cbs_ativo ? "elegivel" : "aguardando_vigencia";
  }

  const prazos = [
    {
      descricao: "Prazo máximo para utilização do saldo de cashback devolvido",
      prazo_quantidade: Number(cb.prazo_utilizacao_meses),
      unidade: "meses",
      data_limite: null,
      base_legal: "LC nº 214/2025, art. 114, § 1º, VIII",
    },
    {
      descricao: "Dia limite mensal de pagamento após o período de apuração",
      prazo_quantidade: Number(cb.dia_pagamento_mes_seguinte),
      unidade: "dias_corridos",
      data_limite: null,
      base_legal:
        "Decreto nº 12.955/2026, art. 497, § 2º e Res. CGIBS nº 6/2026, art. 494, § 2º",
    },
  ];
  const citacoes = [
    {
      norma: "Lei Complementar nº 214/2025 (alterada pela LC nº 227/2026)",
      dispositivo: "Arts. 112 a 124",
      url_oficial: URL_LCP_214,
      resumo:
        "Devolve 100% da CBS e 20% do IBS sobre energia, água, esgoto, gás encanado, " +
        "botijão GLP 13 kg e telecom, além de 20% nos demais bens tributados (CadÚnico <= 0,5 SM).",
    },
  ];

  const direitos = [];
  const ressalvas = [
    `Simulação estimativa com alíquotas de referência ` +
      `${formatPtPct(cb.aliquota_ref_cbs_estimada_pct)}% (CBS) + ` +
      `${formatPtPct(cb.aliquota_ref_ibs_estimada_pct)}% (IBS); itens da Cesta Básica Nacional ` +
      "já têm alíquota zero e bens sujeitos ao Imposto Seletivo não geram cashback (LC nº 227/2026).",
    "O Cashback é cumulativo com Tarifa Social de Energia Elétrica, Tarifa Social de Água " +
      "e Gás do Povo, exigindo CPF na nota fiscal no varejo e titularidade/cadastro nas faturas.",
  ];
  if (!cb.cashback_cbs_ativo) {
    ressalvas.push(
      `Em 2026 vigoram regras preparatórias: a devolução efetiva da CBS inicia no consumo ` +
        `de janeiro/${cb.ano_inicio_cbs} e a do IBS em janeiro/${cb.ano_inicio_ibs} ` +
        "(LC nº 214/2025, art. 123).",
    );
  }
  if (String(params.meta.version || "").startsWith("2027")) {
    ressalvas.push(
      "Status no STF (19/12/2026): o Plenário manteve o início em 01/01/2027 " +
        "(18/12/2026), mas Fazenda/AGU/CG-IBS propuseram acordo judicial para estender " +
        "os testes até 01/03/2027 (pendente de homologação). Até decisão final do STF, " +
        "01/01/2027 segue vigente.",
    );
  }

  const passos = [
    {
      ordem: 1,
      canal: "CadÚnico / CRAS & CPF na Nota",
      acao:
        "Manter o CadÚnico atualizado (renda per capita <= 0,5 SM), o CPF regular e " +
        "informar o CPF em todas as compras e contas residenciais.",
      documentos_sugeridos: [
        "Cadastro Único atualizado no CRAS",
        "Contas de energia/água/gás/telecom vinculadas ao grupo familiar",
      ],
      url_oficial: URL_CADUNICO,
    },
  ];

  let resumo = "";
  if (criteriosElegiveis) {
    direitos.push(
      "100% da CBS e 20% do IBS em energia elétrica, água, esgoto, gás canalizado, " +
        "botijão de gás GLP até 13 kg e telecomunicações (art. 118, I).",
      "20% da CBS e 20% do IBS nos demais bens e serviços tributados com CPF na nota " +
        "(art. 118, II; desconto na própria fatura para concessionárias).",
      "Inclusão automática para famílias elegíveis do CadÚnico (art. 113, § 1º).",
    );
    resumo =
      `Elegível ao Cashback da Reforma Tributária (renda per capita ` +
      `${formatBrlFromCents(rendaPerCapitaCents)} <= ${formatBrlFromCents(limPerCapitaCents)}). ` +
      `Estimativa mensal a partir de 2027 (CBS): ${formatBrlFromCents(cb2027Cents)} ` +
      `(${formatBrlFromCents(anual2027Cents)}/ano); fase plena CBS+IBS (2029+): ` +
      `${formatBrlFromCents(cbPlenoCents)}/mês (${formatBrlFromCents(anualPlenoCents)}/ano).`;
  } else {
    const motivos = [];
    if (!inscrito) motivos.push("sem inscrição ativa no CadÚnico");
    if (!cpfRegular) motivos.push("CPF não regularizado");
    if (!resideBr) motivos.push("sem residência no Brasil");
    if (rendaPerCapitaCents > limPerCapitaCents) {
      motivos.push(
        `renda per capita de ${formatBrlFromCents(rendaPerCapitaCents)} excede 0,5 SM ` +
          `(${formatBrlFromCents(limPerCapitaCents)})`,
      );
    }
    direitos.push(
      "Critérios cumulativos do art. 113 da LC nº 214/2025: CadÚnico ativo, CPF regular, " +
        "residência no Brasil e renda per capita de até 0,5 SM.",
    );
    resumo = `Não elegível ao Cashback da Reforma Tributária (${motivos.join("; ")}).`;
  }

  return {
    versao_parametros: params.meta.version,
    status,
    criterios_elegiveis: criteriosElegiveis,
    cashback_cbs_ativo_na_data: Boolean(cb.cashback_cbs_ativo),
    cashback_ibs_ativo_na_data: Boolean(cb.cashback_ibs_ativo),
    renda_per_capita: fromCents(rendaPerCapitaCents),
    limite_renda_per_capita: fromCents(limPerCapitaCents),
    gasto_essenciais: fromCents(gastoEssCents),
    cashback_mensal_fase_2027_cbs: fromCents(cb2027Cents),
    cashback_mensal_fase_plena_cbs_ibs: fromCents(cbPlenoCents),
    cashback_anual_fase_2027_cbs: fromCents(anual2027Cents),
    cashback_anual_fase_plena_cbs_ibs: fromCents(anualPlenoCents),
    cashback_mensal_vigente_na_data: fromCents(vigenteDataCents),
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: passos,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_TRIBUTARIO,
  };
}
