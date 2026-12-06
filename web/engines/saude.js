/**
 * Motor determinístico, 100% offline e zero-PII para o domínio Saúde & SUS:
 * - Programa Farmácia Popular do Brasil (41 itens 100% gratuitos, fraldas e Dignidade Menstrual)
 * - Roteamento RENAME (CBAF Básico, CESAF Estratégico, CEAF 1A/1B/2/3 + LME/PCDT, CACON/CONITEC)
 * - Falta de Medicamento no SUS (Ouvidoria 136, Defensoria DPE/DPU, Juizados 60 SM e STF SVs 60/61)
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

export const AVISO_LEGAL_SAUDE =
  "Resultado informativo baseado nas normas federais do SUS, Farmácia Popular, RENAME e " +
  "entendimentos vinculantes aplicáveis aos dados anônimos declarados. Não substitui " +
  "prescrição médica, dispensação farmacêutica, avaliação da Secretaria de Saúde ou " +
  "orientação da Defensoria Pública, nem constitui parecer médico ou jurídico.";

const URL_PFPB = "https://www.gov.br/saude/pt-br/composicao/sectics/farmacia-popular";
const URL_PFPB_LEG =
  "https://www.gov.br/saude/pt-br/composicao/sectics/farmacia-popular/legislacao";
const URL_DIGNIDADE =
  "https://www.gov.br/saude/pt-br/campanhas-da-saude/2024/programa-dignidade-menstrual";
const URL_MEU_SUS = "https://meususdigital.saude.gov.br/";
const URL_DECRETO_5090 =
  "https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/decreto/d5090.htm";
const URL_RENAME = "https://www.gov.br/saude/pt-br/composicao/sectics/daf/rename";
const URL_CEAF = "https://www.gov.br/saude/pt-br/composicao/sectics/daf/ceaf";
const URL_CONITEC = "https://www.gov.br/conitec/pt-br";
const URL_LEI_8080 = "https://www.planalto.gov.br/ccivil_03/leis/l8080.htm";
const URL_OUVSUS =
  "https://www.gov.br/pt-br/servicos/cadastrar-manifestacao-na-ouvidoria-geral-do-sus-ouvsus";
const URL_STF_SV60 =
  "https://noticias.stf.jus.br/postsnoticias/stf-aprova-sumula-vinculante-sobre-acordos-interfederativos-em-acoes-de-medicamentos/";
const URL_STF_SV61 =
  "https://noticias.stf.jus.br/postsnoticias/stf-aprova-sumula-vinculante-sobre-medicamentos-nao-incorporados-ao-sus/";
const URL_CF88 = "https://www.planalto.gov.br/ccivil_03/constituicao/constituicao.htm";

// ---------------------------------------------------------------------------
// Helpers decimais e datas exatos
// ---------------------------------------------------------------------------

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

function mulCentsByDecimalToCents(baseCents, rawDecimal) {
  const dec = parseDecimalParts(rawDecimal);
  const denom = 10n ** BigInt(dec.scale);
  return divHalfUpBigInt(baseCents * dec.intVal, denom);
}

function addDaysIso(isoDate, deltaDays) {
  const [y, m, d] = isoDate.split("-").map((part) => Number(part));
  const dt = new Date(Date.UTC(y, m - 1, d + deltaDays));
  const yy = String(dt.getUTCFullYear()).padStart(4, "0");
  const mm = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(dt.getUTCDate()).padStart(2, "0");
  return `${yy}-${mm}-${dd}`;
}

function boolDefault(val, def) {
  return val === undefined ? def : Boolean(val);
}

function resolveBundles(saudeBundle, socialBundle, referenceDateIso) {
  const { params: sParams, refDate } = loadParams(saudeBundle, referenceDateIso);
  let salarioMinimoRaw;
  if (socialBundle && typeof socialBundle === "object" && "versions" in socialBundle) {
    const { params: soc } = loadParams(socialBundle, refDate);
    salarioMinimoRaw = soc.salario_minimo.valor;
  } else if (
    socialBundle &&
    typeof socialBundle === "object" &&
    socialBundle.salario_minimo &&
    socialBundle.salario_minimo.valor !== undefined
  ) {
    salarioMinimoRaw = socialBundle.salario_minimo.valor;
  } else if (typeof socialBundle === "string" || typeof socialBundle === "number") {
    salarioMinimoRaw = String(socialBundle);
  } else {
    throw new Error("Pacote de parâmetros sociais (salário mínimo) obrigatório.");
  }
  return { sParams, salarioMinimoRaw, refDate };
}

export function loadSaudeParams(saudeBundle, referenceDateIso = null) {
  return loadParams(saudeBundle, referenceDateIso);
}

// ---------------------------------------------------------------------------
// 1. Farmácia Popular (41 itens gratuitos, fraldas e Dignidade Menstrual)
// ---------------------------------------------------------------------------

export function evaluateFarmaciaPopularSaude(
  saudeBundle,
  socialBundle,
  rawInput,
  referenceDateIso = null,
) {
  assertZeroPii(rawInput);
  const { sParams, salarioMinimoRaw, refDate } = resolveBundles(
    saudeBundle,
    socialBundle,
    referenceDateIso,
  );
  const fp = sParams.farmacia_popular;
  const smCents = toCents(salarioMinimoRaw);

  const inp = {
    tipo_solicitacao: rawInput.tipo_solicitacao ?? "medicamento_continuo",
    indicacao_clinica: rawInput.indicacao_clinica ?? "hipertensao",
    idade: Number(rawInput.idade ?? 40),
    cpf_regular: boolDefault(rawInput.cpf_regular, true),
    possui_receita_valida: boolDefault(rawInput.possui_receita_valida, true),
    origem_receita: rawInput.origem_receita ?? "sus",
    dias_desde_emissao_receita: Number(rawInput.dias_desde_emissao_receita ?? 15),
    pcd_com_laudo: boolDefault(rawInput.pcd_com_laudo, false),
    retirada_por_terceiro: boolDefault(rawInput.retirada_por_terceiro, false),
    possui_procuracao_ou_responsavel_legal: boolDefault(
      rawInput.possui_procuracao_ou_responsavel_legal,
      false,
    ),
    pessoa_que_menstrua: boolDefault(rawInput.pessoa_que_menstrua, false),
    cadunico_ativo: boolDefault(rawInput.cadunico_ativo, false),
    renda_familiar_total: rawInput.renda_familiar_total ?? "0.00",
    numero_membros_familia: Number(rawInput.numero_membros_familia ?? 1),
    estudante_rede_publica: boolDefault(rawInput.estudante_rede_publica, false),
    situacao_rua: boolDefault(rawInput.situacao_rua, false),
    possui_autorizacao_meu_sus: boolDefault(rawInput.possui_autorizacao_meu_sus, false),
    dias_desde_emissao_autorizacao: Number(rawInput.dias_desde_emissao_autorizacao ?? 0),
  };

  const criterios = [];
  const pendencias = [];
  const prazos = [];

  if (inp.cpf_regular) {
    criterios.push("CPF regular perante a Receita Federal.");
  } else {
    pendencias.push("CPF regular é obrigatório para qualquer dispensação no Farmácia Popular.");
  }

  const tipo = inp.tipo_solicitacao;
  const indicacao = inp.indicacao_clinica;
  let chaveExemplo;
  if (tipo === "fralda_geriatrica") {
    chaveExemplo = "incontinencia_fraldas";
  } else if (tipo === "dignidade_menstrual") {
    chaveExemplo = "dignidade_menstrual";
  } else if (tipo === "diabetes_dcv_dapagliflozina") {
    chaveExemplo = "diabetes_dcv";
  } else if (tipo === "anticoncepcional") {
    chaveExemplo = "anticoncepcao";
  } else {
    chaveExemplo = indicacao;
  }
  const exemplos =
    fp.indicacoes_exemplos[chaveExemplo] ??
    "Consulte a RENAME municipal/estadual ou a unidade básica de saúde (UBS).";

  let foraCriterio = false;
  let validadeDias = fp.validade_receita_geral_dias;
  let docValido = false;
  let quantidadeOrientativa =
    `Posologia mensal prescrita (retirada a cada ${fp.intervalo_dispensacao_medicamento_dias} ` +
    "dias conforme limite máximo do programa).";

  if (tipo === "dignidade_menstrual") {
    validadeDias = fp.validade_autorizacao_dignidade_dias;
    docValido =
      inp.possui_autorizacao_meu_sus &&
      inp.dias_desde_emissao_autorizacao <= fp.validade_autorizacao_dignidade_dias;
    quantidadeOrientativa =
      `Até ${fp.dignidade_absorventes_por_ciclo_duplo} absorventes gratuitos por ciclo ` +
      `duplo (${fp.dignidade_intervalo_renovacao_dias} dias).`;

    const limiteEstudanteCents = mulCentsByDecimalToCents(
      smCents,
      fp.dignidade_renda_per_capita_estudante_fracao_sm,
    );
    const limiteGeralCents = toCents(fp.dignidade_renda_per_capita_geral);
    const rendaTotalCents = toCents(inp.renda_familiar_total);
    const membros = BigInt(inp.numero_membros_familia);
    const ate218 = rendaTotalCents <= limiteGeralCents * membros;
    const ateMeioSm = rendaTotalCents <= limiteEstudanteCents * membros;

    if (!inp.pessoa_que_menstrua) {
      foraCriterio = true;
      pendencias.push(
        "Programa Dignidade Menstrual atende exclusivamente pessoas que menstruam.",
      );
    }
    if (inp.idade < fp.dignidade_idade_min || inp.idade > fp.dignidade_idade_max) {
      foraCriterio = true;
      pendencias.push(
        `Idade declarada (${inp.idade} anos) fora da faixa de ` +
          `${fp.dignidade_idade_min} a ${fp.dignidade_idade_max} anos.`,
      );
    }

    if (inp.situacao_rua) {
      criterios.push(
        "Situação de rua informada: isenta do limite de renda para Dignidade Menstrual.",
      );
    } else if (ate218) {
      criterios.push(
        "Renda familiar per capita compatível com extrema/baixa renda (<= " +
          `${formatBrlFromCents(limiteGeralCents)}/pessoa).`,
      );
      if (!inp.cadunico_ativo) {
        pendencias.push(
          "Inscrição ativa no CadÚnico obrigatória para emissão no Meu SUS Digital.",
        );
      }
    } else if (inp.estudante_rede_publica && ateMeioSm) {
      criterios.push(
        `Estudante da rede pública com renda per capita <= 1/2 SM ` +
          `(${formatBrlFromCents(limiteEstudanteCents)}/pessoa).`,
      );
      if (!inp.cadunico_ativo) {
        pendencias.push(
          "Inscrição ativa no CadÚnico obrigatória para estudante da rede pública.",
        );
      }
    } else {
      foraCriterio = true;
      pendencias.push(
        "Renda familiar per capita excede " +
          `${formatBrlFromCents(limiteGeralCents)} (geral) e 1/2 SM = ` +
          `${formatBrlFromCents(limiteEstudanteCents)} (estudante de escola pública).`,
      );
    }

    if (inp.idade < 16 && fp.dignidade_dispensa_responsavel_menor_16) {
      criterios.push(
        "Menores de 16 anos podem retirar os absorventes sem presença obrigatória " +
          "de responsável legal.",
      );
    }

    if (!inp.possui_autorizacao_meu_sus) {
      pendencias.push(
        "Emitir Autorização do Programa Dignidade Menstrual no Meu SUS Digital ou em UBS.",
      );
    } else if (inp.dias_desde_emissao_autorizacao > validadeDias) {
      pendencias.push(
        `Autorização emitida há ${inp.dias_desde_emissao_autorizacao} dias excedeu ` +
          `a validade de ${validadeDias} dias; emitir nova autorização.`,
      );
    } else {
      criterios.push(
        `Autorização dentro do prazo de validade ` +
          `(${inp.dias_desde_emissao_autorizacao}/${validadeDias} dias).`,
      );
    }

    prazos.push({
      descricao: "Validade da Autorização do Programa Dignidade Menstrual",
      prazo_quantidade: validadeDias,
      unidade: "dias_corridos",
      data_limite: inp.possui_autorizacao_meu_sus
        ? addDaysIso(refDate, validadeDias - inp.dias_desde_emissao_autorizacao)
        : null,
      base_legal: "Decreto nº 11.432/2023 e Portaria Interministerial nº 729/2023",
    });
    prazos.push({
      descricao: "Intervalo entre retiradas únicas de até 40 absorventes",
      prazo_quantidade: fp.dignidade_intervalo_renovacao_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "Programa Dignidade Menstrual — ciclo duplo de 56 dias",
    });
  } else {
    if (tipo === "anticoncepcional") {
      validadeDias = fp.validade_receita_anticoncepcional_dias;
    } else if (tipo === "fralda_geriatrica") {
      validadeDias = fp.validade_receita_fralda_dias;
      quantidadeOrientativa =
        `Até ${fp.fralda_max_unidades_dia} fraldas/dia (retirada máxima de ` +
        `${fp.fralda_max_unidades_por_retirada} unidades a cada ` +
        `${fp.fralda_intervalo_retirada_dias} dias).`;
      if (inp.idade >= fp.fralda_idade_minima) {
        criterios.push(
          `Idade (${inp.idade} anos) atende ao critério mínimo de ` +
            `${fp.fralda_idade_minima} anos para fraldas geriátricas gratuitas.`,
        );
      } else if (inp.pcd_com_laudo) {
        criterios.push(
          "Pessoa com deficiência com prescrição/laudo atestando necessidade de uso " +
            "de fraldas geriátricas.",
        );
      } else {
        foraCriterio = true;
        pendencias.push(
          `Fralda geriátrica gratuita exige idade >= ${fp.fralda_idade_minima} anos ` +
            "ou condição de Pessoa com Deficiência (PcD) com laudo/prescrição.",
        );
      }
    } else if (tipo === "diabetes_dcv_dapagliflozina") {
      validadeDias = fp.validade_receita_geral_dias;
      criterios.push(
        "Dapagliflozina 10 mg passou a ser 100% gratuita pela Portaria GM/MS " +
          "nº 6.613/2025 para diabetes mellitus tipo 2 associada a doença cardiovascular " +
          "(conforme prescrição e diretrizes vigentes do programa).",
      );
    } else {
      validadeDias = fp.validade_receita_geral_dias;
      if (indicacao === "outra_fora_elenco") {
        foraCriterio = true;
        pendencias.push(
          "Indicação clínica fora das 12 contempladas nos 41 itens gratuitos do PFPB " +
            "(consultar roteamento RENAME em UBS ou CEAF estadual).",
        );
      } else {
        criterios.push(
          `Indicação '${indicacao}' integra o elenco de ${fp.total_itens_gratuitos} ` +
            "itens 100% gratuitos (Portaria GM/MS nº 6.613/2025).",
        );
      }
    }

    docValido =
      inp.possui_receita_valida &&
      inp.origem_receita !== "sem_receita" &&
      inp.dias_desde_emissao_receita <= validadeDias;

    if (!inp.possui_receita_valida || inp.origem_receita === "sem_receita") {
      pendencias.push(
        "Receita médica/odontológica (SUS ou particular) válida e sem rasuras é " +
          "obrigatória (ou laudo/prescrição para fralda geriátrica).",
      );
    } else if (inp.dias_desde_emissao_receita > validadeDias) {
      pendencias.push(
        `Receita emitida há ${inp.dias_desde_emissao_receita} dias excedeu a validade de ` +
          `${validadeDias} dias do PFPB.`,
      );
    } else {
      const origemTxt = inp.origem_receita === "sus" ? "SUS" : "rede particular";
      criterios.push(
        `Receita da ${origemTxt} dentro da validade ` +
          `(${inp.dias_desde_emissao_receita}/${validadeDias} dias).`,
      );
    }

    if (inp.retirada_por_terceiro) {
      if (inp.possui_procuracao_ou_responsavel_legal) {
        criterios.push(
          "Representante com procuração ou comprovação de responsabilidade legal " +
            "habilitado para retirada.",
        );
      } else {
        pendencias.push(
          "Retirada por terceiro exige procuração pública ou particular (com firma " +
            "reconhecida ou assinatura eletrônica), sentença judicial ou comprovação de " +
            "responsabilidade pelo menor, além dos documentos do titular e representante.",
        );
      }
    }

    prazos.push({
      descricao:
        tipo === "anticoncepcional"
          ? "Validade da receita de anticoncepcionais no Farmácia Popular"
          : "Validade da receita médica/laudo no Farmácia Popular",
      prazo_quantidade: validadeDias,
      unidade: "dias_corridos",
      data_limite:
        inp.possui_receita_valida && inp.origem_receita !== "sem_receita"
          ? addDaysIso(refDate, validadeDias - inp.dias_desde_emissao_receita)
          : null,
      base_legal: fp.legal_basis,
    });
  }

  let status;
  let elegivel;
  let gratuidade;
  let resumo;
  if (foraCriterio) {
    status = "fora_do_elenco_ou_criterio";
    elegivel = false;
    gratuidade = 0;
    resumo =
      "Solicitação fora do elenco gratuito ou dos critérios objetivos do Farmácia Popular/" +
      "Dignidade Menstrual.";
  } else if (pendencias.length > 0) {
    status = "requer_documentacao";
    elegivel = false;
    gratuidade = 100;
    resumo =
      "Item coberto com 100% de gratuidade no programa, porém há pendência documental ou " +
      "cadastral antes da retirada na farmácia credenciada.";
  } else {
    status = "direito_configurado";
    elegivel = true;
    gratuidade = 100;
    resumo =
      `Retirada gratuita configurada (100% gratuito no Farmácia Popular — ` +
      `${fp.total_itens_gratuitos} itens gratuitos em ${fp.total_indicacoes} indicações).`;
  }

  const passos = [
    {
      ordem: 1,
      canal: "Farmácia ou Drogaria Credenciada (Aqui Tem Farmácia Popular)",
      acao:
        tipo === "dignidade_menstrual"
          ? "Apresentar documento oficial com foto e CPF e a autorização do Meu SUS Digital " +
            "(ou gerada em UBS)."
          : "Comparecer à farmácia com o selo do programa portando documento oficial com " +
            "foto, CPF e receita médica válida (SUS ou particular, sem rasuras).",
      documentos_sugeridos:
        tipo === "dignidade_menstrual"
          ? [
              "Documento oficial com foto e CPF",
              "Autorização do Programa Dignidade Menstrual (validade 180 dias)",
            ]
          : [
              "Documento oficial com foto e número do CPF",
              `Receita médica/laudo dentro de ${validadeDias} dias (com CRM/CRO e data)`,
            ],
      url_oficial: URL_PFPB,
    },
    {
      ordem: 2,
      canal: "Meu SUS Digital / UBS / Ouvidoria SUS 136",
      acao:
        tipo === "dignidade_menstrual"
          ? "Emitir ou renovar a autorização pelo aplicativo Meu SUS Digital ou na UBS mais " +
            "próxima; em caso de recusa indevida na farmácia, registrar reclamação no 136."
          : "Se o medicamento não estiver nos 41 itens ou faltar estoque, consultar o " +
            "componente RENAME na UBS/Farmácia Estadual ou registrar protocolo no Disque 136.",
      documentos_sugeridos: ["Receita original", "Comprovante do estabelecimento"],
      url_oficial: tipo === "dignidade_menstrual" ? URL_MEU_SUS : URL_PFPB_LEG,
    },
  ];

  const citacoes = [
    {
      norma: "Decreto nº 5.090/2004 e Portaria GM/MS nº 6.613/2025",
      dispositivo: "Programa Farmácia Popular do Brasil — gratuidade integral (41 itens)",
      url_oficial: URL_DECRETO_5090,
      resumo: "Extinguiu o copagamento e consolidou a gratuidade dos 41 itens do elenco.",
    },
    {
      norma:
        fp.versao_regulamento === "anexo_lxxvii_a_portaria_12091_2026"
          ? "Portaria GM/MS nº 12.091/2026 (Anexo LXXVII-A da PRC GM/MS nº 5/2017)"
          : "Portaria de Consolidação GM/MS nº 5/2017 (Anexo LXXVII)",
      dispositivo: "Regras operacionais vigentes do PFPB",
      url_oficial: URL_PFPB_LEG,
      resumo:
        `Validade de receita em ${fp.validade_receita_geral_dias} dias ` +
        `(${fp.validade_receita_anticoncepcional_dias} dias para anticoncepcionais).`,
    },
  ];
  if (tipo === "dignidade_menstrual") {
    citacoes.push({
      norma: "Lei nº 14.214/2021 e Decreto nº 11.432/2023",
      dispositivo: "Programa Dignidade Menstrual e Portaria Interministerial nº 729/2023",
      url_oficial: URL_DIGNIDADE,
      resumo: "Absorventes gratuitos para pessoas que menstruam (10 a 49 anos) via PFPB.",
    });
  }

  return {
    status,
    elegivel,
    gratuidade_percentual: gratuidade,
    total_itens_gratuitos_programa: fp.total_itens_gratuitos,
    versao_regulamento: fp.versao_regulamento,
    validade_documento_dias: validadeDias,
    documento_dentro_validade: docValido,
    quantidade_orientativa: quantidadeOrientativa,
    exemplos_elenco_indicacao: exemplos,
    resumo,
    criterios_atendidos: criterios,
    pendencias,
    prazos_legais: prazos,
    passos_praticos: passos,
    citacoes,
    versao_parametros: sParams.meta.version,
    data_referencia: refDate,
    provisional: Boolean(sParams.meta.provisional),
    aviso_legal: AVISO_LEGAL_SAUDE,
  };
}

// ---------------------------------------------------------------------------
// 2. Roteamento RENAME (CBAF, CESAF, CEAF 1A/1B/2/3, CACON/UNACON, CONITEC)
// ---------------------------------------------------------------------------

export function evaluateRenameComponente(saudeBundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params: sParams, refDate } = loadParams(saudeBundle, referenceDateIso);
  const rn = sParams.rename;

  const inp = {
    componente_suspeito: rawInput.componente_suspeito ?? "nao_sei",
    perfil_doenca: rawInput.perfil_doenca ?? "atencao_primaria_comum",
    grupo_ceaf: rawInput.grupo_ceaf ?? "nao_informado",
    consta_na_rename: boolDefault(rawInput.consta_na_rename, true),
    possui_registro_anvisa: boolDefault(rawInput.possui_registro_anvisa, true),
    consta_farmacia_popular: boolDefault(rawInput.consta_farmacia_popular, false),
    possui_prescricao_dcb: boolDefault(rawInput.possui_prescricao_dcb, true),
    possui_lme_preenchido: boolDefault(rawInput.possui_lme_preenchido, false),
    dias_desde_emissao_lme: Number(rawInput.dias_desde_emissao_lme ?? 0),
    possui_exames_pcdt: boolDefault(rawInput.possui_exames_pcdt, false),
    possui_termo_esclarecimento_tcle: boolDefault(rawInput.possui_termo_esclarecimento_tcle, false),
    receita_origem_particular: boolDefault(rawInput.receita_origem_particular, false),
  };

  const pendencias = [];
  const docs = [
    "Documento oficial de identidade com foto e CPF (ou Cartão Nacional de Saúde/SUS)",
    "Prescrição médica/odontológica legível com nome do princípio ativo (DCB/DCI)",
  ];
  const prazos = [];

  let componente;
  let nomeComponente;
  let enteFinanciador;
  let enteDispensador;
  let localRetirada;
  let exigeLme = false;
  let lmeValido = null;
  let vigenciaMeses = null;
  let status;
  let resumo;

  const isNaoIncorporado =
    !inp.consta_na_rename ||
    inp.componente_suspeito === "nao_incorporado" ||
    inp.perfil_doenca === "fora_pcdt_ou_sem_incorporacao";
  const isOnco =
    inp.componente_suspeito === "oncologia_cacon_unacon" ||
    inp.perfil_doenca === "cancer_oncologia";
  const isHosp =
    inp.componente_suspeito === "hospitalar" ||
    inp.perfil_doenca === "internacao_hospitalar";
  const isCeaf =
    inp.componente_suspeito === "ceaf_especializado" ||
    inp.perfil_doenca === "doenca_rara_cronica_alto_custo" ||
    inp.grupo_ceaf !== "nao_informado";
  const isCesaf =
    inp.componente_suspeito === "cesaf_estrategico" ||
    inp.perfil_doenca === "doenca_endemica_programa";

  if (isNaoIncorporado) {
    componente = "nao_incorporado_conitec";
    nomeComponente = "Medicamento não incorporado à RENAME / fora do PCDT";
    enteFinanciador =
      "Sem financiamento ordinário na RENAME; eventual custeio judicial segue STF " +
      "Tema 1.234 (SV nº 60) ou Tema 500";
    enteDispensador = "Via administrativa estadual/federal excepcional ou cumprimento judicial";
    localRetirada =
      "Não disponível regularmente em balcão; exige pedido administrativo prévio para " +
      "registro da negativa ou avaliação pela CONITEC";
    prazos.push({
      descricao: "Prazo máximo de análise de incorporação pela CONITEC (prorrogável +90d)",
      prazo_quantidade: rn.conitec_prazo_analise_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "Lei nº 8.080/1990, art. 19-R (180 + 90 dias)",
    });
    docs.push(
      "Relatório médico circunstanciado demonstrando ineficácia/contraindicação das " +
        "alternativas disponíveis na RENAME",
      "Protocolo de negativa administrativa na Secretaria Estadual/Municipal de Saúde",
      "Evidências científicas de alto nível (ECR / meta-análise) para ação via Tema 6",
    );
    if (!inp.possui_registro_anvisa) {
      status = "fora_do_elenco_ou_criterio";
      pendencias.push(
        "Medicamento sem registro na Anvisa: fornecimento judicial é restrito ao " +
          "regime excepcionalíssimo do STF Tema 500 (competência exclusiva da União).",
      );
      resumo =
        "Fármaco sem registro na Anvisa e não incorporado ao SUS; requer avaliação sob os " +
        "critérios estritos do Tema 500/STF.";
    } else {
      status = "via_judicial_excepcional";
      pendencias.push(
        "Medicamento com registro na Anvisa fora da RENAME/PCDT: exige cumprimento " +
          "cumulativo dos 6 requisitos da Súmula Vinculante nº 61 (STF Tema 6) após negativa " +
          "administrativa.",
      );
      resumo =
        "Medicamento não incorporado à RENAME: protocole pedido formal para obter negativa " +
        "escrita e utilize a ferramenta `avaliar_falta_medicamento_sus` para checar Tema 6 " +
        "e competência (Estadual vs. Federal >= 210 SM).";
    }
  } else if (isOnco) {
    componente = "oncologia_cacon_unacon";
    nomeComponente = "Assistência Oncológica no SUS (CACON / UNACON — APAC/SIA-SUS)";
    enteFinanciador = "Ministério da Saúde (procedimentos APAC) e gestores estadual/municipal";
    enteDispensador = "Hospital habilitado em Oncologia (CACON / UNACON)";
    localRetirada =
      "Unidade hospitalar ou ambulatório oncológico habilitado (CACON/UNACON) onde o " +
      "paciente realiza o tratamento — antineoplásicos não costumam ser retirados em UBS";
    prazos.push(
      {
        descricao: "Prazo máximo para realização de exames diagnósticos oncológicos",
        prazo_quantidade: 30,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "Lei nº 13.896/2019 (Lei dos 30 Dias)",
      },
      {
        descricao: "Prazo máximo para início do primeiro tratamento após laudo",
        prazo_quantidade: 60,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "Lei nº 12.732/2012, art. 2º (Lei dos 60 Dias)",
      },
    );
    docs.push(
      "Laudo anatomopatológico / diagnóstico oncológico",
      "Encaminhamento via regulação para CACON ou UNACON",
    );
    if (!inp.possui_prescricao_dcb) {
      pendencias.push("Prescrição oncológica com princípio ativo (DCB) obrigatória.");
    }
    status = pendencias.length > 0 ? "requer_documentacao" : "direito_configurado";
    resumo =
      "Medicamentos oncológicos são custeados e fornecidos diretamente pelo CACON/UNACON " +
      "responsável pelo tratamento, com prazos legais de 30d (exames) e 60d (tratamento).";
  } else if (isHosp) {
    componente = "hospitalar_aih";
    nomeComponente = "Assistência Farmacêutica Hospitalar (AIH / SIA-SUS)";
    enteFinanciador = "Financiamento vinculado ao procedimento hospitalar/ambulatorial no SUS";
    enteDispensador = "Hospital público ou filantrópico/conveniado ao SUS durante a internação";
    localRetirada = "Farmácia hospitalar interna durante a internação ou atendimento em hospital-dia";
    if (!inp.possui_prescricao_dcb) {
      pendencias.push("Prescrição hospitalar atualizada com princípio ativo (DCB).");
    }
    status = pendencias.length > 0 ? "requer_documentacao" : "direito_configurado";
    resumo =
      "Uso hospitalar: o fornecimento cabe integralmente ao hospital durante o atendimento/" +
      "internação, sem necessidade de retirada pelo paciente em farmácia ambulatorial.";
  } else if (isCeaf) {
    const grupo = inp.grupo_ceaf;
    if (grupo === "grupo_3") {
      componente = "ceaf_3";
      nomeComponente = "CEAF — Grupo 3 (equivalente à Atenção Básica / REMUME)";
      enteFinanciador = "Tripartite (União, Estados e Municípios)";
      enteDispensador = "Secretaria Municipal de Saúde / Distrito Federal";
      localRetirada = "UBS ou Farmácia Básica Municipal";
      exigeLme = false;
    } else {
      exigeLme = true;
      vigenciaMeses = rn.lme_vigencia_autorizacao_meses;
      if (grupo === "grupo_1a") {
        componente = "ceaf_1a";
        nomeComponente = "CEAF — Grupo 1A (Alto Custo — Compra Centralizada MS)";
        enteFinanciador = "Ministério da Saúde (aquisição centralizada pela União)";
        enteDispensador = "Secretaria Estadual de Saúde / DF (distribuição e dispensação)";
      } else if (grupo === "grupo_1b") {
        componente = "ceaf_1b";
        nomeComponente = "CEAF — Grupo 1B (Alto Custo — Repasse Federal / Compra Estadual)";
        enteFinanciador = "Ministério da Saúde (transferência de recursos aos Estados/DF)";
        enteDispensador = "Secretaria Estadual de Saúde / DF (compra e dispensação)";
      } else if (grupo === "grupo_2") {
        componente = "ceaf_2";
        nomeComponente = "CEAF — Grupo 2 (Alto Custo — Financiamento e Compra Estadual)";
        enteFinanciador = "Secretaria Estadual de Saúde / Distrito Federal";
        enteDispensador = "Secretaria Estadual de Saúde / Distrito Federal";
      } else {
        componente = "ceaf";
        nomeComponente = "CEAF — Componente Especializado (Farmácia de Alto Custo)";
        enteFinanciador =
          "Ministério da Saúde (Grupos 1A/1B) ou Estado/DF (Grupo 2), conforme PCDT";
        enteDispensador = "Secretaria Estadual de Saúde / DF (Farmácia de Alto Custo)";
      }

      localRetirada =
        "Farmácia do Componente Especializado (Farmácia de Alto Custo estadual) ou polo " +
        "municipal conveniado para montagem do processo CEAF";
      lmeValido =
        inp.possui_lme_preenchido &&
        inp.dias_desde_emissao_lme <= rn.lme_validade_protocolo_dias;
      docs.push(
        "Laudo de Solicitação, Avaliação e Autorização de Medicamento (LME) " +
          "preenchido e assinado pelo médico",
        "Exames laboratoriais/de imagem comprobatórios exigidos pelo PCDT da doença",
        "Termo de Esclarecimento e Responsabilidade (TER/TCLE) assinado",
        "Comprovante de residência atual (para vincular à regional de saúde)",
      );
      prazos.push(
        {
          descricao: "Prazo de validade do LME para protocolar o pedido no CEAF",
          prazo_quantidade: rn.lme_validade_protocolo_dias,
          unidade: "dias_corridos",
          data_limite: inp.possui_lme_preenchido
            ? addDaysIso(refDate, rn.lme_validade_protocolo_dias - inp.dias_desde_emissao_lme)
            : null,
          base_legal: "PRC GM/MS nº 2/2017 (Anexo XXVIII) e normas CEAF/MS",
        },
        {
          descricao: "Vigência da LME autorizada até necessidade de renovação no CEAF",
          prazo_quantidade: rn.lme_vigencia_autorizacao_meses,
          unidade: "meses",
          data_limite: null,
          base_legal: "Portaria GM/MS nº 13/2020 (ampliação de 3 para 6 meses)",
        },
      );
      if (!inp.possui_prescricao_dcb) {
        pendencias.push("Prescrição em duas vias contendo denominação genérica (DCB).");
      }
      if (!inp.possui_lme_preenchido) {
        pendencias.push(
          "LME preenchido pelo médico assistente é obrigatório para abertura no CEAF.",
        );
      } else if (inp.dias_desde_emissao_lme > rn.lme_validade_protocolo_dias) {
        pendencias.push(
          `LME preenchido há ${inp.dias_desde_emissao_lme} dias excedeu o prazo de ` +
            `${rn.lme_validade_protocolo_dias} dias para entrada no processo.`,
        );
      }
      if (!inp.possui_exames_pcdt) {
        pendencias.push(
          "Anexar exames exigidos no PCDT para o diagnóstico/estadiamento da condição.",
        );
      }
      if (!inp.possui_termo_esclarecimento_tcle) {
        pendencias.push(
          "Anexar Termo de Esclarecimento e Responsabilidade (TCLE) assinado quando " +
            "previsto no PCDT.",
        );
      }
    }

    if (inp.receita_origem_particular) {
      docs.push(
        "Observação: receita e LME emitidos por médico particular ou de plano de saúde " +
          "são aceitos para protocolar pedido no CEAF, desde que atendam ao PCDT",
      );
    }
    status = pendencias.length > 0 ? "requer_documentacao" : "direito_configurado";
    resumo = exigeLme
      ? `Roteado para ${nomeComponente}. Vigência da autorização de até ` +
        `${rn.lme_vigencia_autorizacao_meses} meses após entrada do LME em até ` +
        `${rn.lme_validade_protocolo_dias} dias.`
      : `Roteado para ${nomeComponente}: dispensado na atenção básica municipal (UBS).`;
  } else if (isCesaf) {
    componente = "cesaf";
    nomeComponente = "CESAF — Componente Estratégico da Assistência Farmacêutica";
    enteFinanciador = "Ministério da Saúde (aquisição centralizada pela União)";
    enteDispensador =
      "Estados e Municípios (serviços de referência, CTA/SAE, vigilância ou UBS)";
    localRetirada =
      "Serviços especializados do SUS (CTA/SAE para HIV/IST/hepatites, ambulatórios de " +
      "tuberculose/hanseníase ou farmácia municipal de referência estratégica)";
    docs.push("Ficha/acompanhamento do programa estratégico de saúde correspondente");
    if (!inp.possui_prescricao_dcb) {
      pendencias.push("Prescrição/indicação médica com DCB obrigatória.");
    }
    status = pendencias.length > 0 ? "requer_documentacao" : "direito_configurado";
    resumo =
      "Roteado para o Componente Estratégico (CESAF): compra centralizada pelo Ministério " +
      "da Saúde para doenças endêmicas e programas estratégicos de saúde pública.";
  } else {
    componente = "cbaf";
    nomeComponente = "CBAF — Componente Básico da Assistência Farmacêutica";
    enteFinanciador = "Financiamento tripartite (União, Estados e Municípios)";
    enteDispensador = "Secretaria Municipal de Saúde / Distrito Federal";
    localRetirada =
      "Unidade Básica de Saúde (UBS) ou Farmácia Municipal (verificar também REMUME local)";
    if (!inp.possui_prescricao_dcb) {
      pendencias.push("Prescrição médica/odontológica com denominação genérica (DCB).");
    }
    if (inp.receita_origem_particular) {
      docs.push(
        "Observação: alguns municípios exigem validação/transcrição em UBS para receita " +
          "particular na farmácia básica — na Farmácia Popular a receita particular é aceita " +
          "diretamente",
      );
    }
    status = pendencias.length > 0 ? "requer_documentacao" : "direito_configurado";
    resumo =
      `Roteado para o Componente Básico (CBAF — ${rn.edicao_rename}): retirada gratuita na ` +
      "UBS ou Farmácia Básica Municipal conforme a REMUME local.";
  }

  const passos = [
    {
      ordem: 1,
      canal: localRetirada,
      acao: isNaoIncorporado
        ? "Protocolar solicitação administrativa para obter resposta formal ou " +
          "encaminhamento à CONITEC/DPE."
        : exigeLme
          ? "Protocolar abertura ou renovação no CEAF (Secretaria Estadual/polo municipal) " +
            "antes do vencimento dos 90 dias do LME."
          : "Procurar o canal de dispensação indicado com receita pelo princípio " +
            "ativo (DCB), CPF e cartão SUS.",
      documentos_sugeridos: docs.slice(0, 4),
      url_oficial: exigeLme ? URL_CEAF : URL_RENAME,
    },
    {
      ordem: 2,
      canal: inp.consta_farmacia_popular
        ? "Farmácia Popular Credenciada"
        : "Ouvidoria SUS (Disque 136) / Secretaria de Saúde",
      acao: inp.consta_farmacia_popular
        ? "Como o medicamento também está no Farmácia Popular, é possível retirá-lo " +
          "gratuitamente na rede privada credenciada com CPF e receita (SUS ou particular)."
        : "Caso haja falta de estoque ou recusa imotivada, solicitar certidão/protocolo " +
          "escrito da negativa e registrar manifestação no Disque 136.",
      documentos_sugeridos: ["Receita médica", "Protocolo da unidade"],
      url_oficial: isNaoIncorporado ? URL_CONITEC : URL_RENAME,
    },
  ];

  const citacoes = [
    {
      norma: `Lei nº 8.080/1990 (arts. 19-M a 19-U) e ${rn.portaria_rename}`,
      dispositivo: `RENAME (${rn.edicao_rename}) — Componentes CBAF, CESAF e CEAF`,
      url_oficial: URL_LEI_8080,
      resumo:
        "Define a Relação Nacional de Medicamentos Essenciais e o acesso mediante " +
        "protocolos clínicos (PCDT).",
    },
    {
      norma:
        "Portarias de Consolidação GM/MS nº 2/2017 e nº 6/2017; Portaria GM/MS nº 13/2020",
      dispositivo: "Anexo XXVIII (CEAF) — LME 90 dias para entrada e 6 meses de vigência",
      url_oficial: URL_CEAF,
      resumo:
        "Estabelece competências de financiamento/dispensação dos Grupos 1A, 1B, 2 e 3 e " +
        "a vigência semestral da LME.",
    },
  ];

  return {
    status,
    componente_roteado: componente,
    nome_componente: nomeComponente,
    ente_financiador: enteFinanciador,
    ente_dispensador: enteDispensador,
    local_retirada: localRetirada,
    alternativa_farmacia_popular: inp.consta_farmacia_popular,
    exige_lme_pcdt: exigeLme,
    lme_valido_para_entrada: lmeValido,
    vigencia_autorizacao_meses: vigenciaMeses,
    resumo,
    documentos_necessarios: docs,
    pendencias,
    prazos_legais: prazos,
    passos_praticos: passos,
    citacoes,
    versao_parametros: sParams.meta.version,
    data_referencia: refDate,
    provisional: Boolean(sParams.meta.provisional),
    aviso_legal: AVISO_LEGAL_SAUDE,
  };
}

// ---------------------------------------------------------------------------
// 3. Falta no SUS, Ouvidoria 136, Defensoria & STF (Temas 6, 500 e 1.234)
// ---------------------------------------------------------------------------

export function evaluateCompetenciaJudicialSus(inp, sParams, salarioMinimoRaw) {
  const fs = sParams.falta_sus;
  const smCents = toCents(salarioMinimoRaw);
  const limite210Cents = smCents * BigInt(fs.stf_t1234_competencia_federal_sm_anual);
  const limite7Cents = smCents * BigInt(fs.stf_t1234_ressarcimento_uniao_min_sm_anual);
  const limite60Cents = smCents * BigInt(fs.juizado_fazenda_limite_sm);
  const custoCents = toCents(inp.custo_anual_estimado_pmvg);
  const eOncologico =
    inp.medicamento_oncologico || inp.componente_incorporado === "oncologia_sus";
  const naoIncOnco =
    inp.situacao_medicamento === "oncologico_incorporado_ou_fora" &&
    inp.componente_incorporado === "nao_aplica";

  let justica;
  let defensoria;
  let polo;
  let ressarcimento;
  let orientacao;

  if (inp.situacao_medicamento === "sem_registro_anvisa") {
    justica = "justica_federal";
    defensoria = "dpu";
    polo = "União (STF Tema 500 — medicamento sem registro na Anvisa)";
    ressarcimento = 100;
    orientacao =
      "Medicamento sem registro na Anvisa: ação deve tramitar obrigatoriamente na Justiça " +
      "Federal contra a União, que custeia 100% em caso de deferimento excepcional.";
  } else if (inp.situacao_medicamento === "nao_incorporado_com_anvisa" || naoIncOnco) {
    if (custoCents >= limite210Cents) {
      justica = "justica_federal";
      defensoria = "dpu";
      polo = "União (STF Tema 1.234 / SV 60 — custo anual >= 210 SM)";
      ressarcimento = 100;
      orientacao =
        `Tratamento anual (${formatBrlFromCents(custoCents)}) igual ou superior a 210 SM ` +
        `(${formatBrlFromCents(limite210Cents)}): competência da Justiça Federal com custeio integral ` +
        "pela União.";
    } else {
      justica = "justica_estadual";
      defensoria = "dpe";
      polo = "Estado e/ou Município (STF Tema 1.234 / SV 60 — custo anual < 210 SM)";
      if (custoCents > limite7Cents) {
        ressarcimento = eOncologico
          ? fs.stf_t1234_ressarcimento_oncologico_pct
          : fs.stf_t1234_ressarcimento_geral_pct;
        const regraOnco = eOncologico ? " (regra provisória oncológicos)" : "";
        orientacao =
          `Tratamento anual (${formatBrlFromCents(custoCents)}) entre 7 SM ` +
          `(${formatBrlFromCents(limite7Cents)}) e 210 SM (${formatBrlFromCents(limite210Cents)}): ` +
          `Justiça Estadual (DPE), com ressarcimento de ${ressarcimento}% pela União${regraOnco}.`;
      } else {
        ressarcimento = 0;
        orientacao =
          `Tratamento anual (${formatBrlFromCents(custoCents)}) até 7 SM ` +
          `(${formatBrlFromCents(limite7Cents)}): competência da Justiça Estadual contra ` +
          "Estado/Município sem ressarcimento automático da União.";
      }
    }
  } else if (
    inp.componente_incorporado === "ceaf_1a_uniao" ||
    inp.componente_incorporado === "cesaf_estrategico"
  ) {
    justica = "justica_federal";
    defensoria = "dpu";
    polo = "União e Estado/DF (medicamento incorporado de aquisição centralizada MS)";
    ressarcimento = 100;
    orientacao =
      "Medicamento incorporado em falta de aquisição centralizada pelo Ministério da " +
      "Saúde (CEAF Grupo 1A ou CESAF): competência federal/solidária conforme pactuação " +
      "no STF Tema 1.234.";
  } else {
    justica = "justica_estadual";
    defensoria = "dpe";
    polo =
      inp.componente_incorporado === "cbaf_municipal"
        ? "Município / Distrito Federal (CBAF — Atenção Básica)"
        : "Estado / Distrito Federal (CEAF Grupo 1B/2 ou Oncologia CACON/UNACON)";
    ressarcimento =
      eOncologico && custoCents > limite7Cents
        ? fs.stf_t1234_ressarcimento_oncologico_pct
        : 0;
    orientacao =
      "Medicamento já incorporado ao SUS em falta de abastecimento: ação na Justiça " +
      "Estadual contra o ente responsável pela dispensação (ou ambos solidariamente " +
      "conforme pactuação CIT/Tema 1.234).";
  }

  const juizadoOk = custoCents <= limite60Cents;
  const rito = juizadoOk
    ? justica === "justica_federal"
      ? "juizado_especial_federal"
      : "juizado_especial_fazenda_publica"
    : "vara_fazenda_ou_federal_comum";

  const rendaCents = toCents(inp.renda_familiar_mensal);
  const limiteDpeCents = smCents * BigInt(fs.defensoria_renda_referencia_sm);
  const perfilDpe = rendaCents <= limiteDpeCents || inp.incapacidade_financeira_paciente;

  return {
    justica_competente: justica,
    juizado_especial_cabivel: juizadoOk,
    rito_juizado: rito,
    ente_polo_passivo_principal: polo,
    defensoria_indicada: defensoria,
    perfil_renda_defensoria_orientativo: perfilDpe,
    limite_210_sm_brl: fromCents(limite210Cents),
    limite_7_sm_brl: fromCents(limite7Cents),
    limite_60_sm_brl: fromCents(limite60Cents),
    percentual_ressarcimento_uniao: ressarcimento,
    orientacao_competencia: orientacao,
  };
}

export function evaluateFaltaSus(saudeBundle, socialBundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { sParams, salarioMinimoRaw, refDate } = resolveBundles(
    saudeBundle,
    socialBundle,
    referenceDateIso,
  );
  const fs = sParams.falta_sus;
  const smCents = toCents(salarioMinimoRaw);

  const inp = {
    situacao_medicamento: rawInput.situacao_medicamento ?? "incorporado_em_falta",
    componente_incorporado: rawInput.componente_incorporado ?? "cbaf_municipal",
    custo_anual_estimado_pmvg: rawInput.custo_anual_estimado_pmvg ?? "0.00",
    medicamento_oncologico: boolDefault(rawInput.medicamento_oncologico, false),
    urgencia_risco_vida_ou_agravamento: boolDefault(
      rawInput.urgencia_risco_vida_ou_agravamento,
      false,
    ),
    possui_negativa_ou_protocolo_administrativo: boolDefault(
      rawInput.possui_negativa_ou_protocolo_administrativo,
      false,
    ),
    ja_registrou_ouvidoria_136: boolDefault(rawInput.ja_registrou_ouvidoria_136, false),
    dias_sem_fornecimento: Number(rawInput.dias_sem_fornecimento ?? 0),
    renda_familiar_mensal: rawInput.renda_familiar_mensal ?? "0.00",
    ilegalidade_ou_mora_conitec: boolDefault(rawInput.ilegalidade_ou_mora_conitec, false),
    sem_substituto_no_sus: boolDefault(rawInput.sem_substituto_no_sus, false),
    evidencia_cientifica_alto_nivel: boolDefault(rawInput.evidencia_cientifica_alto_nivel, false),
    laudo_imprescindibilidade_clinica: boolDefault(
      rawInput.laudo_imprescindibilidade_clinica,
      false,
    ),
    incapacidade_financeira_paciente: boolDefault(rawInput.incapacidade_financeira_paciente, false),
    mora_anvisa_ou_doenca_rara_sem_substituto: boolDefault(
      rawInput.mora_anvisa_ou_doenca_rara_sem_substituto,
      false,
    ),
    registro_agencia_estrangeira_renomada: boolDefault(
      rawInput.registro_agencia_estrangeira_renomada,
      false,
    ),
  };

  const custoCents = toCents(inp.custo_anual_estimado_pmvg);
  const custoSmCents = divHalfUpBigInt(custoCents * 100n, smCents);
  const comp = evaluateCompetenciaJudicialSus(inp, sParams, salarioMinimoRaw);

  const tema6Flags = [
    [
      "Negativa ou protocolo administrativo prévio",
      inp.possui_negativa_ou_protocolo_administrativo,
    ],
    ["Ilegalidade CONITEC, ausência de pedido ou mora (>180+90d)", inp.ilegalidade_ou_mora_conitec],
    ["Impossibilidade de substituição por fármaco na RENAME", inp.sem_substituto_no_sus],
    [
      "Evidência científica de alto nível (ECR/meta-análise)",
      inp.evidencia_cientifica_alto_nivel,
    ],
    ["Laudo médico circunstanciado de imprescindibilidade", inp.laudo_imprescindibilidade_clinica],
    ["Incapacidade financeira do paciente/família", inp.incapacidade_financeira_paciente],
  ];
  const tema6Cumpridos = tema6Flags.reduce((acc, [, ok]) => acc + (ok ? 1 : 0), 0);
  const tema6Total = tema6Flags.length;

  const fundamentos = [
    "Art. 196 da CF/1988: acesso universal e igualitário às ações e serviços de saúde.",
  ];
  const pendencias = [];
  const dossie = [
    "Receita médica atualizada (princípio ativo pela DCB, posologia e carimbo/CRM)",
    "Relatório médico detalhado (quadro clínico, urgência, tratamentos prévios no SUS)",
    "Protocolo ou declaração por escrito de falta/negativa emitida pela farmácia do SUS",
    "Protocolo da manifestação na Ouvidoria-Geral do SUS (Disque 136 / Fala.BR)",
    "Documentos de renda e residência (para atendimento gratuito na Defensoria Pública)",
  ];
  const prazos = [
    {
      descricao: "Prazo de resposta da Ouvidoria-Geral do SUS (Disque 136 / Fala.BR)",
      prazo_quantidade: fs.ouvidoria_prazo_resposta_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "Lei nº 13.460/2017, art. 16 (prorrogável por +30 dias justificadamente)",
    },
  ];

  const naoIncOnco =
    inp.situacao_medicamento === "oncologico_incorporado_ou_fora" &&
    inp.componente_incorporado === "nao_aplica";
  const isTema6Applicable =
    inp.situacao_medicamento === "nao_incorporado_com_anvisa" || naoIncOnco;

  let status;
  let resumo;

  if (inp.situacao_medicamento === "sem_registro_anvisa") {
    const reqsT500 = [
      [
        "Pedido de registro em mora na Anvisa ou doença rara sem substituto",
        inp.mora_anvisa_ou_doenca_rara_sem_substituto,
      ],
      [
        "Registro em agência reguladora estrangeira renomada (FDA/EMA)",
        inp.registro_agencia_estrangeira_renomada,
      ],
      ["Inexistência de substituto terapêutico registrado no país", inp.sem_substituto_no_sus],
      ["Laudo médico fundamentado de imprescindibilidade", inp.laudo_imprescindibilidade_clinica],
      ["Incapacidade financeira de arcar com o custo", inp.incapacidade_financeira_paciente],
    ];
    if (!inp.possui_negativa_ou_protocolo_administrativo) {
      pendencias.push("Registrar pedido administrativo prévio perante a rede pública/União.");
    }
    for (const [desc, ok] of reqsT500) {
      if (!ok) {
        pendencias.push(`Tema 500/STF pendente: ${desc}.`);
      }
    }
    fundamentos.push(
      "STF Tema 500 (RE 657.718): ausência de registro Anvisa impede dispensação judicial, " +
        "salvo requisitos cumulativos estritos em ação na Justiça Federal contra a União.",
    );
    dossie.push("Comprovação de registro em agência estrangeira renomada e pedido na Anvisa");
    status = pendencias.length === 0 ? "via_judicial_excepcional" : "requer_documentacao";
    resumo =
      pendencias.length === 0
        ? "Medicamento sem registro Anvisa: exceção estrita pelo Tema 500/STF (DPU / Justiça " +
          "Federal)."
        : `Medicamento sem registro Anvisa com ${pendencias.length} requisito(s) pendente(s) ` +
          "para enquadramento no Tema 500/STF.";
  } else if (isTema6Applicable) {
    fundamentos.push(
      "STF Súmula Vinculante nº 61 (Tema 6 — RE 566.471): fornecimento judicial de " +
        "fármaco com registro Anvisa fora da RENAME exige 6 requisitos cumulativos + consulta " +
        "ao NATJUS.",
      "STF Súmula Vinculante nº 60 (Tema 1.234 — RE 1.366.243): define Justiça Federal (>= " +
        "210 SM/ano) vs. Estadual (< 210 SM/ano) e ressarcimento interfederativo.",
    );
    prazos.push({
      descricao: "Prazo legal de avaliação de incorporação pela CONITEC (+90d prorrogação)",
      prazo_quantidade: fs.conitec_prazo_analise_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "Lei nº 8.080/1990, art. 19-R",
    });
    dossie.push(
      "Estudos científicos de alto nível (ensaios clínicos randomizados, revisão " +
        "sistemática ou meta-análise) para subsidiar nota técnica do NATJUS",
    );
    for (const [desc, ok] of tema6Flags) {
      if (!ok) {
        pendencias.push(`Requisito Tema 6 pendente: ${desc}.`);
      }
    }
    status = tema6Cumpridos === tema6Total ? "via_judicial_excepcional" : "requer_documentacao";
    resumo =
      tema6Cumpridos === tema6Total
        ? `Via judicial excepcional viável: ${tema6Cumpridos}/${tema6Total} requisitos da SV nº ` +
          `61/STF atendidos (${comp.orientacao_competencia}).`
        : `Medicamento fora da RENAME: ${tema6Cumpridos}/${tema6Total} requisitos do Tema ` +
          "6/STF preenchidos; complete as pendências documentais antes do ajuizamento.";
  } else {
    fundamentos.push(
      "Medicamento já incorporado à RENAME/PCDT tem fornecimento obrigatório pelo SUS; " +
        "desabastecimento ou atraso configura descumprimento administrativo de dever estatal.",
    );
    if (!inp.possui_negativa_ou_protocolo_administrativo) {
      pendencias.push(
        "Exigir comprovante/declaração por escrito da falta ou protocolo de entrada " +
          "(LME/receita) diretamente no balcão da farmácia do SUS.",
      );
    }
    if (!inp.ja_registrou_ouvidoria_136) {
      pendencias.push(
        "Registrar reclamação na Ouvidoria-Geral do SUS (Disque 136 ou Fala.BR) e na " +
          "Ouvidoria estadual/municipal para formalizar o atraso.",
      );
    }
    if (inp.urgencia_risco_vida_ou_agravamento) {
      fundamentos.push(
        "Urgência clínica declarada: admite pedido imediato de tutela de urgência " +
          "(liminar, art. 300 do CPC) na Defensoria Pública sem aguardar os 30 dias.",
      );
    }
    status =
      inp.possui_negativa_ou_protocolo_administrativo || inp.urgencia_risco_vida_ou_agravamento
        ? "direito_configurado"
        : "requer_documentacao";
    resumo =
      status === "direito_configurado"
        ? "Medicamento incorporado em falta no SUS: dever imediato de regularização pelo " +
          "ente responsável ou busca de tutela de urgência via DPE/DPU/MP."
        : "Documente a falta do medicamento incorporado na unidade e no Disque 136 para " +
          "subsidiar atendimento rápido na Defensoria Pública.";
  }

  if (inp.medicamento_oncologico || inp.componente_incorporado === "oncologia_sus") {
    prazos.push({
      descricao: "Prazo máximo para início do tratamento oncológico no SUS após laudo",
      prazo_quantidade: fs.oncologia_prazo_inicio_tratamento_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "Lei nº 12.732/2012, art. 2º (e 30 dias para exames pela Lei 13.896/2019)",
    });
  }

  const canalDefensoria =
    comp.defensoria_indicada === "dpu"
      ? "Defensoria Pública da União (DPU)"
      : "Defensoria Pública do Estado (DPE) ou Ministério Público";
  const passos = [
    {
      ordem: 1,
      canal: "Farmácia do SUS / Secretaria Municipal ou Estadual de Saúde",
      acao:
        "Solicitar por escrito a justificativa da falta de estoque ou negativa (com " +
        "data, carimbo e número de protocolo).",
      documentos_sugeridos: ["Receita médica", "Protocolo LME (se CEAF)"],
      url_oficial: null,
    },
    {
      ordem: 2,
      canal: "Ouvidoria-Geral do SUS (Disque 136 / Fala.BR)",
      acao:
        "Ligar gratuitamente para 136 ou registrar reclamação na Ouvidoria do SUS " +
        "(prazo de resposta de até 30 dias, não impeditivo de tutela urgente).",
      documentos_sugeridos: ["Receita médica", "Local da unidade em falta"],
      url_oficial: URL_OUVSUS,
    },
    {
      ordem: 3,
      canal: canalDefensoria,
      acao:
        `Procurar a ${canalDefensoria} (atendimento urgente se houver risco clínico) para ` +
        `ajuizamento com pedido liminar (art. 300 do CPC) em: ${comp.rito_juizado}.`,
      documentos_sugeridos: dossie.slice(0, 4),
      url_oficial: null,
    },
  ];

  const citacoes = [
    {
      norma: "Constituição Federal de 1988",
      dispositivo: "Art. 196 (Direito à Saúde e dever do Estado)",
      url_oficial: URL_CF88,
      resumo: "A saúde é direito de todos e dever do Estado mediante políticas sociais.",
    },
    {
      norma: "STF Súmula Vinculante nº 60 (Tema 1.234 — RE 1.366.243)",
      dispositivo: "Acordos interfederativos, competência e ressarcimento em medicamentos",
      url_oficial: URL_STF_SV60,
      resumo:
        `Fixa patamares de ${fs.stf_t1234_competencia_federal_sm_anual} SM (Justiça ` +
        `Federal/União) e ${fs.stf_t1234_ressarcimento_uniao_min_sm_anual} SM (` +
        `ressarcimento de ${fs.stf_t1234_ressarcimento_geral_pct}% ou ` +
        `${fs.stf_t1234_ressarcimento_oncologico_pct}%).`,
    },
    {
      norma: "STF Súmula Vinculante nº 61 (Tema 6 — RE 566.471)",
      dispositivo: "Critérios cumulativos para fármacos registrados fora da RENAME",
      url_oficial: URL_STF_SV61,
      resumo: "Exige 6 requisitos cumulativos e consulta prévia obrigatória ao NATJUS.",
    },
  ];

  return {
    status,
    custo_anual_estimado: fromCents(custoCents),
    custo_anual_em_salarios_minimos: fromCents(custoSmCents),
    requisitos_tema6_cumpridos: isTema6Applicable ? tema6Cumpridos : 0,
    requisitos_tema6_total: isTema6Applicable ? tema6Total : 0,
    competencia_judicial: comp,
    resumo,
    fundamentos_principais: fundamentos,
    pendencias,
    documentos_dossie_defensoria: dossie,
    prazos_legais: prazos,
    passos_praticos: passos,
    citacoes,
    versao_parametros: sParams.meta.version,
    data_referencia: refDate,
    provisional: Boolean(sParams.meta.provisional),
    aviso_legal: AVISO_LEGAL_SAUDE,
  };
}
