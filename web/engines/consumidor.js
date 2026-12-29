/**
 * Motor determinístico, 100% offline e zero-PII para Direitos do Consumidor:
 * - CDC (Lei nº 8.078/1990) & STJ Tema 929
 * - Transporte Aéreo (Resolução ANAC nº 400/2016 + Res. 813 e 819/2026)
 * - Energia Elétrica (Resolução Normativa ANEEL nº 1.000/2021 + PRODIST)
 * - Telecomunicações (Novo RGC Anatel Res. nº 765/2023)
 * - Planos de Saúde (RN ANS nº 566/2022, RN nº 623/2024 e STF ADI 7.265)
 * - Juizados Especiais Cíveis (Lei nº 9.099/1995: 20 SM / 40 SM)
 *
 * Toda aritmética monetária usa BigInt em centavos / escala decimal exata, sem floats.
 */

import {
  assertZeroPii,
  evaluateJecRouting,
  formatBrlFromCents,
  fromCents,
  loadParams,
  parseDecimalParts,
  toCents,
} from "./core.js";

export const AVISO_LEGAL_CONSUMIDOR =
  "Resultado informativo baseado exclusivamente no CDC, nas resoluções vigentes de ANAC, " +
  "ANEEL, ANATEL e ANS e nos dados anônimos informados. Não substitui análise do Procon, " +
  "das agências reguladoras, da Defensoria Pública ou do Juizado Especial, nem constitui " +
  "parecer jurídico.";

const URL_CDC = "https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm";
const URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/";
const URL_STJ_TEMA_929 =
  "https://scon.stj.jus.br/repetitivos/temas_repetitivos/" +
  "pesquisa.jsp?cod_tema_final=929&cod_tema_inicial=929";
const URL_ANAC_RES400 =
  "https://www.anac.gov.br/assuntos/legislacao/legislacao-1/resolucoes/2016/resolucao-no-400-13-12-2016";
const URL_ANEEL_REN1000 = "https://www2.aneel.gov.br/cedoc/ren20211000.html";
const URL_ANEEL_OUVIDORIA = "https://www.gov.br/aneel/pt-br/canais_atendimento/ouvidoria";
const URL_ANATEL_RES765 =
  "https://informacoes.anatel.gov.br/legislacao/resolucoes/2023/1900-resolucao-765";
const URL_ANATEL_CONSUMIDOR = "https://www.gov.br/anatel/pt-br/consumidor";
const URL_ANS = "https://www.gov.br/ans/pt-br/canais_atendimento/canais-de-atendimento-ao-consumidor-1";
const URL_LEI_9656 = "https://www.planalto.gov.br/ccivil_03/leis/l9656.htm";
const URL_STF_ADI7265 =
  "https://noticias.stf.jus.br/postsnoticias/" +
  "stf-fixa-criterios-para-que-planos-de-saude-cubram-tratamentos-fora-da-lista-da-ans/";

// ---------------------------------------------------------------------------
// Helpers decimais exatos com BigInt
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

function compareDecimal(rawA, rawB) {
  const a = parseDecimalParts(rawA);
  const b = parseDecimalParts(rawB);
  const maxScale = Math.max(a.scale, b.scale);
  const va = a.intVal * 10n ** BigInt(maxScale - a.scale);
  const vb = b.intVal * 10n ** BigInt(maxScale - b.scale);
  if (va < vb) return -1;
  if (va > vb) return 1;
  return 0;
}

function normalizeDecimalField(raw, defaultStr) {
  let str =
    raw === undefined || raw === null || String(raw).trim() === ""
      ? defaultStr
      : String(raw).trim();
  if (str.includes(",") && !str.includes(".")) {
    str = str.replace(",", ".");
  } else if (str.includes(",") && str.includes(".")) {
    str = str.replace(/\./g, "").replace(",", ".");
  }
  const parts = parseDecimalParts(str);
  return { rawStr: str, parts };
}

function mulIntByDecimalToCents(intValue, rawDecimal) {
  const dec = parseDecimalParts(rawDecimal);
  const denom = 10n ** BigInt(dec.scale);
  return divHalfUpBigInt(BigInt(intValue) * 100n * dec.intVal, denom);
}

function maxCents(...values) {
  let current = 0n;
  for (const val of values) {
    if (val !== null && val !== undefined && val > current) {
      current = val;
    }
  }
  return current;
}

function boolDefault(val, def) {
  return val === undefined ? def : Boolean(val);
}

function resolveBundles(consumidorBundle, socialBundle, referenceDateIso) {
  const { params: cParams, refDate } = loadParams(consumidorBundle, referenceDateIso);
  let salarioMinimoRaw;
  if (socialBundle && typeof socialBundle === "object" && "versions" in socialBundle) {
    const { params: sParams } = loadParams(socialBundle, refDate);
    salarioMinimoRaw = sParams.salario_minimo.valor;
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
  return { cParams, salarioMinimoRaw, refDate };
}

export function loadConsumidorParams(consumidorBundle, referenceDateIso = null) {
  return loadParams(consumidorBundle, referenceDateIso);
}

// ---------------------------------------------------------------------------
// Juizados Especiais Cíveis (Lei nº 9.099/1995) — re-export de ../engine.js
// ---------------------------------------------------------------------------

export { evaluateJecRouting };

// ---------------------------------------------------------------------------
// 1. CDC (Lei nº 8.078/1990)
// ---------------------------------------------------------------------------

function cdcActionSteps() {
  return [
    {
      ordem: 1,
      canal: "SAC do Fornecedor",
      acao:
        "Formalizar reclamação ou pedido de estorno/troca por escrito e guardar o " +
        "número de protocolo e comprovantes fiscais.",
      documentos_sugeridos: [
        "Nota fiscal ou comprovante de pagamento",
        "Prints da oferta, pedido e comunicações",
      ],
      url_oficial: null,
    },
    {
      ordem: 2,
      canal: "Consumidor.gov.br",
      acao: "Registrar reclamação pública caso o fornecedor não resolva no primeiro contato.",
      documentos_sugeridos: ["Comprovante de compra", "Protocolo de atendimento prévio"],
      url_oficial: URL_CONSUMIDOR_GOV,
    },
    {
      ordem: 3,
      canal: "Procon / Juizado Especial Cível / Defensoria Pública",
      acao:
        "Persistindo a recusa, acionar o Procon estadual/municipal ou ingressar no " +
        "Juizado Especial Cível (sem advogado até 20 SM; até 40 SM com advogado).",
      documentos_sugeridos: ["Dossiê cronológico", "Laudo ou ordem de serviço (se vício)"],
      url_oficial: null,
    },
  ];
}

export function evaluateCdc(
  consumidorBundle,
  socialBundle,
  rawInput = {},
  referenceDateIso = null,
) {
  assertZeroPii(rawInput);
  const { cParams, salarioMinimoRaw } = resolveBundles(
    consumidorBundle,
    socialBundle,
    referenceDateIso,
  );
  const cdc = cParams.cdc;
  const inp = {
    tipo_caso: rawInput.tipo_caso ?? "arrependimento",
    compra_fora_estabelecimento: boolDefault(rawInput.compra_fora_estabelecimento, false),
    dias_desde_recebimento_ou_assinatura: Number(rawInput.dias_desde_recebimento_ou_assinatura ?? 0),
    bem_duravel: boolDefault(rawInput.bem_duravel, true),
    vicio_oculto: boolDefault(rawInput.vicio_oculto, false),
    dias_desde_constatacao_vicio: Number(rawInput.dias_desde_constatacao_vicio ?? 0),
    garantia_contratual_dias: Number(rawInput.garantia_contratual_dias ?? 0),
    produto_essencial: boolDefault(rawInput.produto_essencial, false),
    dias_em_reparo: Number(rawInput.dias_em_reparo ?? 0),
    valor_pago_cents: toCents(rawInput.valor_pago ?? "0.00"),
    valor_frete_cents: toCents(rawInput.valor_frete ?? "0.00"),
    valor_cobrado_indevidamente_cents: toCents(rawInput.valor_cobrado_indevidamente ?? "0.00"),
    ja_pagou_cobranca_indevida: boolDefault(rawInput.ja_pagou_cobranca_indevida, false),
    engano_justificavel: boolDefault(rawInput.engano_justificavel, false),
    servico_nao_solicitado: boolDefault(rawInput.servico_nao_solicitado, false),
  };

  const garantiaLegal = inp.bem_duravel
    ? cdc.garantia_legal_duravel_dias
    : cdc.garantia_legal_nao_duravel_dias;
  const garantiaTotal = garantiaLegal + inp.garantia_contratual_dias;
  const direitos = [];
  const prazos = [];
  const citacoes = [];
  const ressalvas = [];
  let valorRestituicaoCents = 0n;
  let devolucaoDobro = false;
  let status = "prazo_expirado_ou_nao_aplicavel";
  let resumo = "";

  if (inp.tipo_caso === "arrependimento") {
    prazos.push({
      descricao: "Prazo de desistência em compra fora do estabelecimento",
      prazo_quantidade: cdc.arrependimento_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "CDC art. 49, caput",
    });
    citacoes.push({
      norma: "Lei nº 8.078/1990 (CDC)",
      dispositivo: "Art. 49, caput e parágrafo único",
      url_oficial: URL_CDC,
      resumo:
        "Desistência imotivada em até 7 dias fora do estabelecimento com " +
        "devolução imediata de todos os valores pagos, inclusive frete.",
    });
    if (!inp.compra_fora_estabelecimento) {
      resumo =
        "Compra presencial em loja física não gera direito legal automático de " +
        "arrependimento em 7 dias (art. 49 do CDC).";
      ressalvas.push(
        "Em loja física, a troca sem defeito depende de política da loja; havendo " +
          "defeito, aplicam-se as garantias dos arts. 18 e 26 do CDC.",
      );
    } else if (inp.dias_desde_recebimento_ou_assinatura <= cdc.arrependimento_dias) {
      status = "direito_configurado";
      valorRestituicaoCents = inp.valor_pago_cents + inp.valor_frete_cents;
      direitos.push(
        "Cancelamento unilateral sem justificativa e sem multa ou retenção.",
        "Restituição integral e imediata do valor pago mais frete de envio.",
        "Custos de logística reversa (devolução do item) correm por conta do vendedor.",
      );
      resumo =
        `Direito de arrependimento configurado (${inp.dias_desde_recebimento_ou_assinatura}` +
        `/${cdc.arrependimento_dias} dias): restituição integral estimada de ` +
        `${formatBrlFromCents(valorRestituicaoCents)}.`;
    } else {
      ressalvas.push(
        "Prazo legal de 7 dias corridos ultrapassado; caso haja defeito, verifique as " +
          "regras de vício (art. 18 ou 20 do CDC).",
      );
      resumo =
        `Prazo de arrependimento de ${cdc.arrependimento_dias} dias expirado ` +
        `(${inp.dias_desde_recebimento_ou_assinatura} dias decorridos).`;
    }
  } else if (inp.tipo_caso === "vicio_produto") {
    prazos.push(
      {
        descricao: "Garantia legal + contratual complementar (art. 26 e art. 50 CDC)",
        prazo_quantidade: garantiaTotal,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "CDC arts. 26 e 50",
      },
      {
        descricao: "Prazo máximo para o fornecedor sanar vício não essencial",
        prazo_quantidade: cdc.prazo_sanar_vicio_produto_dias,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "CDC art. 18, § 1º",
      },
    );
    citacoes.push(
      {
        norma: "Lei nº 8.078/1990 (CDC)",
        dispositivo: "Art. 18, caput, §§ 1º e 3º",
        url_oficial: URL_CDC,
        resumo:
          "Responsabilidade solidária entre fabricante e loja; após 30 dias " +
          "sem solução (ou de imediato se produto essencial), cabe troca, " +
          "restituição corrigida ou abatimento.",
      },
      {
        norma: "Lei nº 8.078/1990 (CDC)",
        dispositivo: "Art. 26, I, II e § 3º; art. 50",
        url_oficial: URL_CDC,
        resumo:
          "Decadência de 30d (não duráveis) ou 90d (duráveis), contada da " +
          "evidenciação em vício oculto; garantia contratual soma-se à legal.",
      },
    );
    const dentroPrazo = inp.vicio_oculto
      ? inp.dias_desde_constatacao_vicio <= garantiaLegal
      : inp.dias_desde_recebimento_ou_assinatura <= garantiaTotal;
    if (!dentroPrazo) {
      resumo =
        "Prazo decadencial/garantia informado está ultrapassado " +
        `(garantia total considerada: ${garantiaTotal} dias).`;
      ressalvas.push(
        "A reclamação comprovada perante o fornecedor obsta a decadência até " +
          "resposta negativa inequívoca (art. 26, § 2º, I, CDC).",
      );
    } else if (inp.produto_essencial || inp.dias_em_reparo > cdc.prazo_sanar_vicio_produto_dias) {
      status = "direito_configurado";
      valorRestituicaoCents = inp.valor_pago_cents;
      const motivo = inp.produto_essencial
        ? "produto essencial (art. 18, § 3º)"
        : `reparo ultrapassou ${cdc.prazo_sanar_vicio_produto_dias} dias (art. 18, § 1º)`;
      direitos.push(
        "Substituição imediata do produto por outro da mesma espécie em perfeitas condições;",
        `OU restituição imediata da quantia paga (${formatBrlFromCents(valorRestituicaoCents)}) ` +
          "monetariamente atualizada;",
        "OU abatimento proporcional do preço, à escolha exclusiva do consumidor.",
      );
      resumo = `Direito imediato à escolha do consumidor (${motivo}).`;
    } else {
      status = "pendente_prazo_fornecedor";
      direitos.push(
        "Garantia vigente: o fabricante/fornecedor tem até 30 dias corridos para " +
          "sanar o vício gratuitamente (art. 18, § 1º, CDC).",
      );
      resumo =
        `Dentro da garantia (${garantiaTotal} dias); fornecedor no prazo de ` +
        `${cdc.prazo_sanar_vicio_produto_dias} dias para reparo ` +
        `(${inp.dias_em_reparo}d decorridos).`;
    }
  } else if (inp.tipo_caso === "vicio_servico") {
    prazos.push({
      descricao: "Prazo legal de reclamação por vício na prestação de serviço",
      prazo_quantidade: garantiaLegal,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "CDC art. 26, I, II e § 3º",
    });
    citacoes.push({
      norma: "Lei nº 8.078/1990 (CDC)",
      dispositivo: "Art. 20, caput, I, II e III",
      url_oficial: URL_CDC,
      resumo:
        "Vício de qualidade de serviço dá escolha imediata entre reexecução " +
        "sem custo, restituição corrigida ou abatimento proporcional.",
    });
    const diasRef = inp.vicio_oculto
      ? inp.dias_desde_constatacao_vicio
      : inp.dias_desde_recebimento_ou_assinatura;
    if (diasRef <= garantiaLegal + inp.garantia_contratual_dias) {
      status = "direito_configurado";
      valorRestituicaoCents = inp.valor_pago_cents;
      direitos.push(
        "Reexecução do serviço sem custo adicional;",
        `OU restituição imediata de ${formatBrlFromCents(valorRestituicaoCents)} atualizada;`,
        "OU abatimento proporcional do preço (sem regra de espera de 30 dias).",
      );
      resumo = "Vício de serviço dentro do prazo legal: escolha imediata prevista no art. 20.";
    } else {
      resumo =
        "Prazo decadencial para reclamação de vício aparente/constatado expirado " +
        `(${diasRef}/${garantiaLegal + inp.garantia_contratual_dias} dias).`;
      ressalvas.push(
        "Danos materiais/acidentes de consumo têm prazo prescricional de 5 anos " +
          "(art. 27 do CDC).",
      );
    }
  } else {
    citacoes.push(
      {
        norma: "Lei nº 8.078/1990 (CDC)",
        dispositivo: "Art. 42, parágrafo único",
        url_oficial: URL_CDC,
        resumo:
          "Repetição em dobro do valor indevidamente cobrado e pago pelo " +
          "consumidor, acrescido de juros e correção, salvo engano justificável.",
      },
      {
        norma: "STJ - Corte Especial",
        dispositivo: "EAREsp 676.608/RS (Tema Repetitivo 929)",
        url_oficial: URL_STJ_TEMA_929,
        resumo:
          "Dispensa prova de má-fé para devolução em dobro quando a cobrança " +
          "indevida violar a boa-fé objetiva.",
      },
    );
    if (inp.servico_nao_solicitado) {
      citacoes.push({
        norma: "Lei nº 8.078/1990 (CDC)",
        dispositivo: "Art. 39, inciso III e parágrafo único",
        url_oficial: URL_CDC,
        resumo: "Serviço ou produto sem solicitação prévia equipara-se a amostra grátis.",
      });
      direitos.push(
        "Serviço/item não solicitado equipara-se a amostra grátis, sem obrigação de pagar.",
      );
    }
    if (inp.ja_pagou_cobranca_indevida) {
      if (inp.engano_justificavel) {
        status = "elegivel_com_ressalvas";
        devolucaoDobro = false;
        valorRestituicaoCents = inp.valor_cobrado_indevidamente_cents;
        direitos.push(
          `Restituição simples estimada de ${formatBrlFromCents(valorRestituicaoCents)} ` +
            "(exceção do engano justificável).",
        );
        resumo =
          "Cobrança indevida paga com alegação de engano justificável: restituição " +
          `simples de ${formatBrlFromCents(valorRestituicaoCents)}.`;
        ressalvas.push(
          "Caso o fornecedor não comprove engano justificável, aplica-se a dobra " +
            "pelo EAREsp 676.608/RS.",
        );
      } else {
        status = "direito_configurado";
        devolucaoDobro = true;
        valorRestituicaoCents =
          inp.valor_cobrado_indevidamente_cents * BigInt(cdc.multiplicador_cobranca_indevida);
        direitos.push(
          `Devolução em dobro do valor pago em excesso: ${formatBrlFromCents(valorRestituicaoCents)} ` +
            "+ juros e correção monetária (não exige prova de má-fé).",
        );
        resumo =
          "Devolução em dobro configurada (art. 42 CDC): estimativa de " +
          `${formatBrlFromCents(valorRestituicaoCents)}.`;
      }
    } else {
      status = "direito_configurado";
      direitos.push("Cancelamento imediato da cobrança indevida e proibição de negativação.");
      ressalvas.push(
        "A devolução em dobro exige pagamento efetivo pelo consumidor; sem pagamento, " +
          "cabe cancelamento da fatura e eventual reparação se houver negativação.",
      );
      resumo = "Cobrança indevida ainda não paga: direito à anulação imediata sem dobra.";
    }
  }

  let jecRefCents = valorRestituicaoCents > 0n ? valorRestituicaoCents : inp.valor_pago_cents;
  if (jecRefCents === 0n && inp.valor_cobrado_indevidamente_cents > 0n) {
    jecRefCents = inp.valor_cobrado_indevidamente_cents;
  }

  return {
    versao_parametros: cParams.meta.version,
    status,
    tipo_caso: inp.tipo_caso,
    valor_restituicao_estimado: fromCents(valorRestituicaoCents),
    devolucao_em_dobro: devolucaoDobro,
    prazo_garantia_total_dias: garantiaTotal,
    prazo_sanar_vicio_dias: cdc.prazo_sanar_vicio_produto_dias,
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: cdcActionSteps(),
    juizado_especial: evaluateJecRouting(fromCents(jecRefCents), salarioMinimoRaw, cParams.jec),
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_CONSUMIDOR,
  };
}

// ---------------------------------------------------------------------------
// 2. Passageiro Aéreo (ANAC Res. nº 400/2016 + Res. 813 e 819/2026)
// ---------------------------------------------------------------------------

function buildAnacMaterialAssistance(inp, anac) {
  const itens = [];
  const notas = [];
  if (inp.fechamento_fronteira_aeroporto) {
    notas.push(
      "A assistência material pode ser suspensa em fechamento de fronteiras/aeroportos " +
        "por determinação de autoridade (Res. ANAC nº 400/2016, art. 26, parágrafo único).",
    );
    return { itens, notas };
  }

  if (anac.assistencia_comunicacao_ativa) {
    if (compareDecimal(inp.horas_espera.rawStr, String(anac.assistencia_comunicacao_horas)) >= 0) {
      itens.push("A partir de 1h: facilidades de comunicação (internet e ligações).");
    }
  } else {
    notas.push(
      "A Resolução ANAC nº 813/2026 (vigente desde 26/10/2026) revogou a faixa " +
        "específica de comunicação após 1h, mantendo dever de aviso atualizado por canal " +
        "digital (art. 20).",
    );
  }

  if (compareDecimal(inp.horas_espera.rawStr, String(anac.assistencia_alimentacao_horas)) >= 0) {
    itens.push("A partir de 2h: alimentação adequada (refeição, lanche ou crédito equivalente).");
  }

  if (compareDecimal(inp.horas_espera.rawStr, String(anac.assistencia_hospedagem_horas)) >= 0) {
    if (inp.necessita_pernoite && !inp.no_domicilio) {
      itens.push("A partir de 4h (com pernoite): hospedagem e traslado de ida e volta.");
    } else if (inp.necessita_pernoite && inp.no_domicilio) {
      itens.push(
        "A partir de 4h no domicílio: transporte ida e volta entre aeroporto e residência.",
      );
    }
  }

  if (anac.reembolso_despesas_excepcional && itens.length > 0) {
    notas.push(
      "Caso a companhia comprove impossibilidade excepcional de fornecer assistência direta " +
        "(art. 25-A/Res. 813), deve reembolsar os gastos comprovados do passageiro.",
    );
  }

  return { itens, notas };
}

function anacActionSteps() {
  return [
    {
      ordem: 1,
      canal: "Balcão / App da Companhia Aérea",
      acao:
        "Exigir declaração por escrito da ocorrência, solicitar a assistência material " +
        "e registrar protocolo ou comprovantes de gastos.",
      documentos_sugeridos: [
        "Cartão de embarque ou bilhete",
        "Fotos do painel do voo e prints de avisos",
        "RIB/RIR para bagagem",
      ],
      url_oficial: null,
    },
    {
      ordem: 2,
      canal: "Consumidor.gov.br (canal monitorado pela ANAC)",
      acao: "Protocolar reclamação formal caso assistência, reembolso ou compensação falhem.",
      documentos_sugeridos: ["Comprovante da passagem", "Notas fiscais de despesas"],
      url_oficial: URL_CONSUMIDOR_GOV,
    },
    {
      ordem: 3,
      canal: "Procon / Juizado Especial Cível / Defensoria Pública",
      acao: "Ingressar com pedido de reembolso, indenização material ou reparação civil.",
      documentos_sugeridos: ["Comprovantes de compromissos perdidos e recibos"],
      url_oficial: null,
    },
  ];
}

export function evaluateAnacVoo(
  consumidorBundle,
  socialBundle,
  rawInput = {},
  referenceDateIso = null,
) {
  assertZeroPii(rawInput);
  const { cParams, salarioMinimoRaw } = resolveBundles(
    consumidorBundle,
    socialBundle,
    referenceDateIso,
  );
  const anac = cParams.anac;
  const cotacaoRaw =
    rawInput.cotacao_des_brl !== undefined &&
    rawInput.cotacao_des_brl !== null &&
    String(rawInput.cotacao_des_brl).trim() !== ""
      ? normalizeDecimalField(rawInput.cotacao_des_brl, "0").rawStr
      : null;

  const inp = {
    tipo_ocorrencia: rawInput.tipo_ocorrencia ?? "atraso",
    tipo_voo: rawInput.tipo_voo ?? "domestico",
    horas_espera: normalizeDecimalField(rawInput.horas_espera, "0.0"),
    necessita_pernoite: boolDefault(rawInput.necessita_pernoite, false),
    no_domicilio: boolDefault(rawInput.no_domicilio, false),
    forca_maior_ou_clima: boolDefault(rawInput.forca_maior_ou_clima, false),
    fechamento_fronteira_aeroporto: boolDefault(rawInput.fechamento_fronteira_aeroporto, false),
    valor_passagem_cents: toCents(rawInput.valor_passagem ?? "0.00"),
    cotacao_des_brl_raw: cotacaoRaw,
    dias_antecedencia_compra: Number(rawInput.dias_antecedencia_compra ?? 0),
    horas_desde_compra: normalizeDecimalField(rawInput.horas_desde_compra, "0.0"),
    horas_aviso_previo_alteracao: normalizeDecimalField(
      rawInput.horas_aviso_previo_alteracao,
      "72.0",
    ),
    minutos_alteracao_horario: Number(rawInput.minutos_alteracao_horario ?? 0),
    dias_bagagem_extraviada: Number(rawInput.dias_bagagem_extraviada ?? 0),
    dias_desde_recebimento_bagagem: Number(rawInput.dias_desde_recebimento_bagagem ?? 0),
    despesas_emergenciais_bagagem_cents: toCents(rawInput.despesas_emergenciais_bagagem ?? "0.00"),
    fez_declaracao_especial_valor: boolDefault(rawInput.fez_declaracao_especial_valor, false),
  };

  const bagLimitDes =
    inp.tipo_voo === "domestico"
      ? anac.bagagem_limite_domestico_des
      : anac.bagagem_limite_internacional_des;
  const bagLimitBrlCents =
    inp.cotacao_des_brl_raw !== null
      ? mulIntByDecimalToCents(bagLimitDes, inp.cotacao_des_brl_raw)
      : null;

  let compDes = 0;
  let compBrlCents = null;
  let reembolsoEstCents = 0n;
  let assistencia = [];
  const alternativas = [];
  const direitos = [];
  const prazos = [];
  const ressalvas = [];
  const citacoes = [
    {
      norma:
        "Resolução ANAC nº 400/2016" +
        (anac.versao_regras !== "res_400_2016_pre_813" ? " (redação Res. 813/2026 e 819/2026)" : ""),
      dispositivo: "Arts. 11, 12, 17, 20 a 33",
      url_oficial: URL_ANAC_RES400,
      resumo: "Condições gerais de transporte aéreo, assistência, reembolso e bagagem.",
    },
  ];
  let status = "prazo_expirado_ou_nao_aplicavel";
  let resumo = "";

  const stdAlternatives = [
    "Reacomodação gratuita em voo próprio ou de outra companhia no primeiro horário;",
    `Reembolso integral da passagem em até ${anac.reembolso_prazo_dias} dias;`,
    "Execução do transporte por outra modalidade (quando aplicável).",
  ];

  if (inp.tipo_ocorrencia === "atraso") {
    const assist = buildAnacMaterialAssistance(inp, anac);
    assistencia = assist.itens;
    ressalvas.push(...assist.notas);
    prazos.push({
      descricao: "Prazo máximo para reembolso após solicitação do passageiro",
      prazo_quantidade: anac.reembolso_prazo_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "Res. ANAC nº 400/2016, art. 29",
    });
    if (compareDecimal(inp.horas_espera.rawStr, String(anac.atraso_alternativas_horas)) >= 0) {
      alternativas.push(...stdAlternatives);
      reembolsoEstCents = inp.valor_passagem_cents;
      status =
        inp.forca_maior_ou_clima || inp.fechamento_fronteira_aeroporto
          ? "elegivel_com_ressalvas"
          : "direito_configurado";
      direitos.push(
        "Escolha entre reacomodação prioritária, reembolso integral ou outro transporte.",
        "Informação imediata e atualizada sobre o motivo e previsão de embarque.",
      );
      resumo =
        `Atraso de ${inp.horas_espera.rawStr}h (>= 4h): direito pleno às opções do art. 21 ` +
        "e assistência material aplicável.";
    } else if (assistencia.length > 0) {
      status = inp.forca_maior_ou_clima ? "elegivel_com_ressalvas" : "direito_configurado";
      direitos.push("Assistência material obrigatória conforme tempo de espera.");
      resumo =
        `Atraso de ${inp.horas_espera.rawStr}h: devida assistência material enquanto aguarda embarque.`;
    } else {
      status = "pendente_prazo_fornecedor";
      direitos.push("Dever de informação clara e atualizada pela companhia aérea (art. 20).");
      resumo =
        `Atraso de ${inp.horas_espera.rawStr}h: assistência material inicia nas faixas ` +
        "regulamentares (2h alimentação / 4h hospedagem); dever de informação já exigível.";
    }
    if (inp.forca_maior_ou_clima) {
      ressalvas.push(
        "Em força maior/clima, a assistência material e o art. 21 continuam devidos " +
          "(CBA art. 256 § 4º), mas eventual indenização extra depende de prova/análise " +
          "judicial (arts. 25-A/25-B).",
      );
    }
  } else if (inp.tipo_ocorrencia === "cancelamento") {
    const assist = buildAnacMaterialAssistance(inp, anac);
    assistencia = assist.itens;
    ressalvas.push(...assist.notas);
    alternativas.push(...stdAlternatives);
    reembolsoEstCents = inp.valor_passagem_cents;
    status =
      inp.forca_maior_ou_clima || inp.fechamento_fronteira_aeroporto
        ? "elegivel_com_ressalvas"
        : "direito_configurado";
    prazos.push({
      descricao: "Prazo máximo para reembolso após solicitação do passageiro",
      prazo_quantidade: anac.reembolso_prazo_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "Res. ANAC nº 400/2016, art. 29",
    });
    direitos.push(
      "Cancelamento ativa imediatamente a escolha entre reacomodação, reembolso " +
        "integral ou outro meio (art. 21), além da assistência material.",
    );
    resumo =
      "Voo cancelado: direito imediato às alternativas do art. 21 " +
      `(reembolso integral de ${formatBrlFromCents(reembolsoEstCents)} em até ` +
      `${anac.reembolso_prazo_dias} dias ou reacomodação).`;
  } else if (inp.tipo_ocorrencia === "pretericao") {
    compDes =
      inp.tipo_voo === "domestico" ? anac.pretericao_domestico_des : anac.pretericao_internacional_des;
    if (inp.cotacao_des_brl_raw !== null) {
      compBrlCents = mulIntByDecimalToCents(compDes, inp.cotacao_des_brl_raw);
    }
    const assist = buildAnacMaterialAssistance(inp, anac);
    assistencia = assist.itens;
    ressalvas.push(...assist.notas);
    alternativas.push(...stdAlternatives);
    reembolsoEstCents = inp.valor_passagem_cents;
    status = "direito_configurado";
    direitos.push(
      `Compensação financeira imediata por preterição involuntária de ${compDes} DES ` +
        "(art. 24), sem prejuízo de reacomodação/reembolso e assistência material.",
    );
    if (compBrlCents !== null) {
      direitos.push(
        `Equivalente informado pela cotação fornecida: ${formatBrlFromCents(compBrlCents)}.`,
      );
    } else {
      ressalvas.push(
        "Informe `cotacao_des_brl` (cotação BCB/FMI do DES no dia) para converter " +
          `${compDes} DES em R$.`,
      );
    }
    resumo =
      `Preterição de embarque (${inp.tipo_voo}): devida compensação imediata de ` +
      `${compDes} DES mais escolha do art. 21.`;
  } else if (inp.tipo_ocorrencia === "alteracao_programada") {
    const tol =
      inp.tipo_voo === "domestico"
        ? anac.alteracao_tolerancia_domestico_min
        : anac.alteracao_tolerancia_internacional_min;
    const avisoTardio =
      compareDecimal(inp.horas_aviso_previo_alteracao.rawStr, String(anac.alteracao_aviso_previo_horas)) <
      0;
    const acimaTol = inp.minutos_alteracao_horario > tol;
    if (avisoTardio || acimaTol) {
      status = "direito_configurado";
      alternativas.push(...stdAlternatives.slice(0, 2));
      reembolsoEstCents = inp.valor_passagem_cents;
      direitos.push(
        "Alteração superior à tolerância " +
          `(${tol} min ${inp.tipo_voo}) ou avisada com menos de ` +
          `${anac.alteracao_aviso_previo_horas}h garante reacomodação ou reembolso integral.`,
      );
      resumo =
        "Alteração programada dá direito a reacomodação sem custo ou reembolso " +
        `integral de ${formatBrlFromCents(reembolsoEstCents)} (art. 12).`;
    } else {
      direitos.push(
        `Alteração avisada >= ${anac.alteracao_aviso_previo_horas}h e dentro da ` +
          `tolerância regulamentar de ${tol} min.`,
      );
      resumo = "Alteração programada dentro dos limites de tolerância do art. 12.";
    }
  } else if (inp.tipo_ocorrencia === "desistencia_24h") {
    prazos.push({
      descricao: "Prazo para desistência sem ônus após recebimento do comprovante",
      prazo_quantidade: anac.desistencia_sem_onus_horas,
      unidade: "horas",
      data_limite: null,
      base_legal: "Res. ANAC nº 400/2016, art. 11",
    });
    if (
      compareDecimal(inp.horas_desde_compra.rawStr, String(anac.desistencia_sem_onus_horas)) <= 0 &&
      inp.dias_antecedencia_compra >= anac.desistencia_antecedencia_minima_dias
    ) {
      status = "direito_configurado";
      reembolsoEstCents = inp.valor_passagem_cents;
      direitos.push("Desistência sem qualquer multa (art. 11): reembolso integral em até 7 dias.");
      resumo =
        "Desistência em até 24h com compra >= 7d antes do voo: reembolso integral " +
        `de ${formatBrlFromCents(reembolsoEstCents)} sem multa.`;
    } else {
      ressalvas.push(
        "Fora dos dois requisitos cumulativos do art. 11 (<= 24h da compra e voo " +
          ">= 7 dias após a compra), aplicam-se regras tarifárias com devolução de taxas.",
      );
      resumo = "Não preenche os requisitos cumulativos da regra gratuita de 24h/7d.";
    }
  } else if (inp.tipo_ocorrencia === "bagagem_extraviada") {
    const buscaDias =
      inp.tipo_voo === "domestico"
        ? anac.bagagem_busca_domestico_dias
        : anac.bagagem_busca_internacional_dias;
    prazos.push(
      {
        descricao: `Prazo máximo de localização/restituição (${inp.tipo_voo})`,
        prazo_quantidade: buscaDias,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "Res. ANAC nº 400/2016, art. 32, § 2º",
      },
      {
        descricao: "Prazo de ressarcimento de despesas emergenciais / indenização",
        prazo_quantidade: anac.bagagem_indenizacao_dias,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "Res. ANAC nº 400/2016, art. 33",
      },
    );
    status = "direito_configurado";
    reembolsoEstCents = inp.despesas_emergenciais_bagagem_cents;
    direitos.push(
      "Ressarcimento de gastos emergenciais fora do domicílio em até " +
        `${anac.bagagem_ressarcimento_emergencial_dias} dias.`,
    );
    if (inp.dias_bagagem_extraviada > buscaDias) {
      direitos.push(
        `Extravio superou ${buscaDias} dias: caracterizado extravio definitivo, ` +
          `cabendo indenização em até ${anac.bagagem_indenizacao_dias} dias ` +
          `(teto regulatório de ${bagLimitDes} DES).`,
      );
      if (bagLimitBrlCents !== null && bagLimitBrlCents > reembolsoEstCents) {
        reembolsoEstCents = bagLimitBrlCents;
      }
    } else {
      direitos.push(
        `Companhia tem até ${buscaDias} dias para devolver a bagagem no endereço ` +
          "indicado (art. 32).",
      );
    }
    if (inp.fez_declaracao_especial_valor) {
      ressalvas.push(
        "Declaração especial de valor eleva o teto indenizatório ao montante declarado.",
      );
    }
    resumo =
      `Bagagem extraviada (${inp.tipo_voo}): busca em até ${buscaDias}d, despesas ` +
      `emergenciais em ${anac.bagagem_ressarcimento_emergencial_dias}d e teto de ` +
      `${bagLimitDes} DES.`;
  } else {
    prazos.push({
      descricao: "Prazo para protesto escrito por avaria ou violação de bagagem",
      prazo_quantidade: anac.bagagem_protesto_avaria_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "Res. ANAC nº 400/2016, art. 33, § 4º",
    });
    if (inp.dias_desde_recebimento_bagagem <= anac.bagagem_protesto_avaria_dias) {
      status = "direito_configurado";
      direitos.push(
        "Protesto escrito tempestivo (<= 7 dias do recebimento).",
        "Direito a reparo da avaria ou substituição equivalente ou indenização em 7d.",
      );
      resumo =
        "Avaria/violação de bagagem dentro do prazo de protesto de " +
        `${anac.bagagem_protesto_avaria_dias} dias (teto ${bagLimitDes} DES).`;
    } else {
      ressalvas.push(
        "Prazo administrativo de protesto (7 dias) ultrapassado na Res. 400, sem " +
          "prejuízo de eventual análise judicial com base no CDC caso haja prova do nexo.",
      );
      resumo =
        "Prazo regulatório de protesto de bagagem avariada (7 dias) ultrapassado " +
        `(${inp.dias_desde_recebimento_bagagem}d).`;
    }
  }

  const jecRefCents = maxCents(
    reembolsoEstCents,
    compBrlCents,
    bagLimitBrlCents,
    inp.valor_passagem_cents,
  );

  return {
    versao_parametros: cParams.meta.version,
    versao_regras_anac: anac.versao_regras,
    status,
    tipo_ocorrencia: inp.tipo_ocorrencia,
    assistencia_material: assistencia,
    alternativas_disponiveis: alternativas,
    compensacao_pretericao_des: compDes,
    compensacao_pretericao_brl: compBrlCents === null ? null : fromCents(compBrlCents),
    limite_bagagem_des: bagLimitDes,
    limite_bagagem_brl: bagLimitBrlCents === null ? null : fromCents(bagLimitBrlCents),
    reembolso_estimado_brl: fromCents(reembolsoEstCents),
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: anacActionSteps(),
    juizado_especial: evaluateJecRouting(fromCents(jecRefCents), salarioMinimoRaw, cParams.jec),
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_CONSUMIDOR,
  };
}

// ---------------------------------------------------------------------------
// 3. Energia Elétrica (ANEEL REN nº 1.000/2021 + PRODIST)
// ---------------------------------------------------------------------------

function aneelActionSteps() {
  return [
    {
      ordem: 1,
      canal: "Atendimento da Distribuidora (SAC / Portal / PID)",
      acao:
        "Protocolar a ocorrência na distribuidora informando data/hora aproximada do " +
        "evento e os equipamentos ou períodos afetados (sem enviar dados sensíveis).",
      documentos_sugeridos: [
        "Número de protocolo",
        "Fotos, laudos e até 2 orçamentos (se PID em oficina não credenciada)",
      ],
      url_oficial: null,
    },
    {
      ordem: 2,
      canal: "Ouvidoria da Distribuidora e Ouvidoria ANEEL (167)",
      acao:
        "Recorrer à Ouvidoria da distribuidora e registrar demanda na ANEEL (167) caso " +
        "haja negativa imotivada ou estouro de prazo.",
      documentos_sugeridos: ["Protocolo do pedido inicial", "Resposta formal da distribuidora"],
      url_oficial: URL_ANEEL_OUVIDORIA,
    },
    {
      ordem: 3,
      canal: "Consumidor.gov.br / Procon / Juizado Especial Cível",
      acao: "Acionar vias de defesa do consumidor ou JEC para ressarcimento ou danos extras.",
      documentos_sugeridos: ["Faturas, notas fiscais e comprovantes de reparo"],
      url_oficial: URL_CONSUMIDOR_GOV,
    },
  ];
}

const APROX_FIO_B_FATURA_NUM = 30n;
const APROX_FIO_B_FATURA_DEN = 100n;

function mulDecimalsToCents(rawA, rawB) {
  const a = parseDecimalParts(rawA);
  const b = parseDecimalParts(rawB);
  const denom = 10n ** BigInt(a.scale + b.scale);
  return divHalfUpBigInt(a.intVal * b.intVal * 100n, denom);
}

function prodistDurationCents(rawHours, eusdbCents, keiInt, divisorInt) {
  const h = parseDecimalParts(rawHours);
  const denom = 10n ** BigInt(h.scale) * BigInt(divisorInt);
  return divHalfUpBigInt(h.intVal * eusdbCents * BigInt(keiInt), denom);
}

function prodistFicCents(ficApuradoInt, ficLimiteInt, rawDicLimite, eusdbCents, keiInt, divisorInt) {
  const d = parseDecimalParts(rawDicLimite);
  const denom = BigInt(ficLimiteInt) * 10n ** BigInt(d.scale) * BigInt(divisorInt);
  return divHalfUpBigInt(
    BigInt(ficApuradoInt) * d.intVal * eusdbCents * BigInt(keiInt),
    denom,
  );
}

function optDecimalStr(raw) {
  if (raw === undefined || raw === null || String(raw).trim() === "") {
    return null;
  }
  return normalizeDecimalField(raw, "0.0").rawStr;
}

function optInt(raw) {
  if (raw === undefined || raw === null || String(raw).trim() === "") {
    return null;
  }
  const n = Number(raw);
  if (!Number.isInteger(n)) {
    throw new Error(`Valor inteiro inválido: '${raw}'.`);
  }
  return n;
}

function resolveEusdbProdist(inp, ressalvas) {
  if (inp.eusdb_medio_brl !== null) {
    return {
      modo: "direto",
      eusdbCents: toCents(inp.eusdb_medio_brl),
      aproximado: false,
    };
  }
  if (inp.demanda_contratada_kw !== null && inp.tusd_fio_b_kw !== null) {
    const dk = parseDecimalParts(inp.demanda_contratada_kw);
    const dw = parseDecimalParts(inp.tusd_fio_b_kw);
    const demScale = dk.scale + dw.scale;
    const demNum = dk.intVal * dw.intVal;
    let totalNum = demNum;
    let totalScale = demScale;
    if (inp.consumo_medio_kwh !== null && inp.tusd_fio_b_kwh !== null) {
      const ck = parseDecimalParts(inp.consumo_medio_kwh);
      const cw = parseDecimalParts(inp.tusd_fio_b_kwh);
      const enScale = ck.scale + cw.scale;
      const enNum = ck.intVal * cw.intVal;
      totalScale = Math.max(demScale, enScale);
      totalNum =
        demNum * 10n ** BigInt(totalScale - demScale) +
        enNum * 10n ** BigInt(totalScale - enScale);
    }
    return {
      modo: "calculado_a4",
      eusdbCents: divHalfUpBigInt(totalNum * 100n, 10n ** BigInt(totalScale)),
      aproximado: false,
    };
  }
  if (inp.consumo_medio_kwh !== null && inp.tusd_fio_b_kwh !== null) {
    return {
      modo: "calculado_kwh",
      eusdbCents: mulDecimalsToCents(inp.consumo_medio_kwh, inp.tusd_fio_b_kwh),
      aproximado: false,
    };
  }
  if (inp.fatura_media_brl !== null) {
    ressalvas.push(
      "Estimativa aproximada de EUSDBmédio (30% da fatura média como proxy não normativa " +
        "de TUSD Fio B); informe o EUSDB ou TUSD Fio B real da fatura para cálculo preciso.",
    );
    const faturaCents = toCents(inp.fatura_media_brl);
    return {
      modo: "estimativa_fatura",
      eusdbCents: divHalfUpBigInt(faturaCents * APROX_FIO_B_FATURA_NUM, APROX_FIO_B_FATURA_DEN),
      aproximado: true,
    };
  }
  ressalvas.push(
    "EUSDBmédio indisponível: informe eusdb_medio_brl, consumo_medio_kwh + tusd_fio_b_kwh " +
      "(ou demanda/consumo A4) ou fatura_media_brl para calcular valores em R$.",
  );
  return { modo: "indisponivel", eusdbCents: null, aproximado: false };
}

const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

function assertIsoDateOrNull(raw, fieldName) {
  if (raw === undefined || raw === null || String(raw).trim() === "") {
    return null;
  }
  const s = String(raw).trim();
  if (!ISO_DATE_RE.test(s)) {
    throw new Error(`Data inválida em '${fieldName}': '${s}'. Use YYYY-MM-DD.`);
  }
  const [y, m, d] = s.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  if (
    dt.getUTCFullYear() !== y ||
    dt.getUTCMonth() + 1 !== m ||
    dt.getUTCDate() !== d
  ) {
    throw new Error(`Data inválida no calendário em '${fieldName}': '${s}'.`);
  }
  return s;
}

function assertNonNegativeOpt(raw, fieldName) {
  const val = optDecimalStr(raw);
  if (val !== null && compareDecimal(val, "0") < 0) {
    throw new Error(`Campo '${fieldName}' não pode ser negativo: '${raw}'.`);
  }
  return val;
}

function subtractDaysIso(isoDate, days) {
  const [y, m, d] = isoDate.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  dt.setUTCDate(dt.getUTCDate() - days);
  return dt.toISOString().slice(0, 10);
}

function assertBoundedOpt(raw, fieldName, maxVal, { gtZero = false } = {}) {
  const val = assertNonNegativeOpt(raw, fieldName);
  if (val !== null) {
    if (gtZero && compareDecimal(val, "0") <= 0) {
      throw new Error(`Campo '${fieldName}' deve ser estritamente positivo.`);
    }
    if (compareDecimal(val, String(maxVal)) > 0) {
      throw new Error(`Campo '${fieldName}' excede o limite máximo (${maxVal}).`);
    }
  }
  return val;
}

function normalizeProdistInput(raw) {
  if (raw === null || raw === undefined || typeof raw !== "object") {
    throw new Error("Entrada PRODIST inválida.");
  }
  const eventosRaw = Array.isArray(raw.eventos) ? raw.eventos : [];
  const dicAp = normalizeDecimalField(raw.dic_apurado_horas, "0.0").rawStr;
  const dmicAp = normalizeDecimalField(raw.dmic_apurado_horas, "0.0").rawStr;
  if (
    compareDecimal(dicAp, "0") < 0 ||
    compareDecimal(dmicAp, "0") < 0 ||
    compareDecimal(dicAp, "8760") > 0 ||
    compareDecimal(dmicAp, "8760") > 0
  ) {
    throw new Error("Indicadores DIC/DMIC devem estar entre 0 e 8760 horas.");
  }
  const ficAp = optInt(raw.fic_apurado);
  const ficLim = optInt(raw.fic_limite);
  if (ficAp !== null && (ficAp < 0 || ficAp > 10000)) {
    throw new Error("fic_apurado deve estar entre 0 e 10000.");
  }
  if (ficLim !== null && (ficLim <= 0 || ficLim > 10000)) {
    throw new Error("fic_limite deve estar entre 1 e 10000.");
  }
  const jaComp = toCents(raw.ja_compensado_na_janela_brl ?? "0.00");
  if (jaComp < 0n || jaComp > 10_000_000_000n) {
    throw new Error("ja_compensado_na_janela_brl deve estar entre 0 e 100000000.");
  }
  return {
    grupo_tensao: raw.grupo_tensao ?? "bt",
    janela: raw.janela ?? "mensal",
    dic_apurado_horas: dicAp,
    dic_limite_horas: assertBoundedOpt(raw.dic_limite_horas, "dic_limite_horas", 8760, {
      gtZero: true,
    }),
    fic_apurado: ficAp,
    fic_limite: ficLim,
    dmic_apurado_horas: dmicAp,
    dmic_limite_horas: assertBoundedOpt(raw.dmic_limite_horas, "dmic_limite_horas", 8760, {
      gtZero: true,
    }),
    ja_compensado_na_janela_brl: jaComp,
    eusdb_medio_brl: assertBoundedOpt(raw.eusdb_medio_brl, "eusdb_medio_brl", 100000000),
    consumo_medio_kwh: assertBoundedOpt(raw.consumo_medio_kwh, "consumo_medio_kwh", 100000000),
    tusd_fio_b_kwh: assertBoundedOpt(raw.tusd_fio_b_kwh, "tusd_fio_b_kwh", 1000),
    demanda_contratada_kw: assertBoundedOpt(
      raw.demanda_contratada_kw,
      "demanda_contratada_kw",
      1000000,
    ),
    tusd_fio_b_kw: assertBoundedOpt(raw.tusd_fio_b_kw, "tusd_fio_b_kw", 10000),
    fatura_media_brl: assertBoundedOpt(raw.fatura_media_brl, "fatura_media_brl", 100000000),
    tsee_consumo_ate_80kwh: boolDefault(raw.tsee_consumo_ate_80kwh, false),
    expurgo_item_178_180a: boolDefault(raw.expurgo_item_178_180a, false),
    eventos: eventosRaw.map((ev) => {
      const dur = normalizeDecimalField(ev.duracao_horas, "0.0").rawStr;
      if (compareDecimal(dur, "0") < 0 || compareDecimal(dur, "2000") > 0) {
        throw new Error("duracao_horas deve estar entre 0 e 2000 horas.");
      }
      return {
        duracao_horas: dur,
        dicri_limite_horas: assertBoundedOpt(ev.dicri_limite_horas, "dicri_limite_horas", 2000, {
          gtZero: true,
        }),
        dia_critico: boolDefault(ev.dia_critico, false),
        situacao_emergencia: boolDefault(ev.situacao_emergencia, false),
        data_evento: assertIsoDateOrNull(ev.data_evento, "data_evento"),
        expurgo_item_178_180a: boolDefault(ev.expurgo_item_178_180a, false),
      };
    }),
  };
}

export function calculateProdistCompensation(
  rawProdist,
  cParams,
  { zona = "urbana", origemExternaDistribuicao = false, referenceDateIso = null } = {},
) {
  assertZeroPii(rawProdist);
  const inp = normalizeProdistInput(rawProdist);
  const aneel = cParams.aneel;
  const prodist = aneel.prodist;
  const ressalvas = [];

  if (inp.tsee_consumo_ate_80kwh) {
    ressalvas.push(
      "Unidade TSEE <= 80 kWh: critério de base do EUSDBmédio (pré-subsídio CDE vs. " +
        "valor faturado) pendente de conferência literal no PDF oficial PRODIST Módulo 8 v14.",
    );
  }

  const { modo, eusdbCents, aproximado } = resolveEusdbProdist(inp, ressalvas);
  if (eusdbCents === null) {
    const limiteEmergPre = String(
      zona === "urbana"
        ? aneel.emergencia_compensacao_urbana_horas
        : aneel.emergencia_compensacao_rural_horas,
    );
    let diseAtNoEusdb = false;
    if (
      inp.grupo_tensao === "at" &&
      (prodist.kei_dise_at === undefined || prodist.kei_dise_at === null)
    ) {
      for (const ev of inp.eventos) {
        if (
          ev.situacao_emergencia &&
          !origemExternaDistribuicao &&
          !ev.expurgo_item_178_180a &&
          compareDecimal(ev.duracao_horas, limiteEmergPre) > 0
        ) {
          const evD = ev.data_evento !== null ? ev.data_evento : referenceDateIso;
          if (evD === null || evD >= prodist.dise_efeitos_retroativos_inicio) {
            diseAtNoEusdb = true;
            break;
          }
        }
      }
    }
    if (diseAtNoEusdb) {
      ressalvas.push(
        "DISE em Alta Tensão (AT): coeficiente kei_dise_at (Eq. 52) pendente de " +
          "conferência literal no PDF PRODIST Módulo 8 v14 — valor monetário omitido (None).",
      );
    }
    return {
      modo_eusdb: modo,
      eusdb_aproximado: aproximado,
      eusdb_medio_utilizado_brl: null,
      janela: inp.janela,
      grupo_tensao: inp.grupo_tensao,
      compensacao_dic_brl: "0.00",
      compensacao_fic_brl: "0.00",
      compensacao_dmic_brl: "0.00",
      indicador_vencedor_janela: "nenhum",
      maior_indicador_janela_brl: "0.00",
      ja_compensado_descontado_brl: "0.00",
      compensacao_janela_liquida_brl: "0.00",
      compensacao_dicri_brl: "0.00",
      compensacao_dise_brl: diseAtNoEusdb ? null : "0.00",
      teto_18x_eusdb_brl: null,
      total_compensacao_estimada_brl: "0.00",
      abaixo_piso_minimo: false,
      teto_18x_atingido: false,
      expurgado: origemExternaDistribuicao || inp.expurgo_item_178_180a,
      ressalvas,
    };
  }

  let divisorT;
  if (inp.janela === "mensal") {
    divisorT = prodist.horas_mes_referencia;
  } else if (inp.janela === "trimestral") {
    divisorT = prodist.horas_trimestre;
  } else {
    divisorT = prodist.horas_ano;
  }
  if (divisorT <= 0) {
    throw new Error("Divisor de janela PRODIST deve ser estritamente positivo.");
  }

  let keiNormal;
  let keiDise;
  if (inp.grupo_tensao === "bt") {
    keiNormal = prodist.kei_normal_bt;
    keiDise = prodist.kei_dise_bt;
  } else if (inp.grupo_tensao === "mt") {
    keiNormal = prodist.kei_normal_mt;
    keiDise = prodist.kei_dise_mt;
  } else {
    keiNormal = prodist.kei_normal_at;
    keiDise = prodist.kei_dise_at ?? null;
  }

  const divisorMes = prodist.horas_mes_referencia;
  if (divisorMes <= 0) {
    throw new Error("Divisor mensal PRODIST deve ser estritamente positivo.");
  }

  const expurgoJanela = origemExternaDistribuicao || inp.expurgo_item_178_180a;
  if (expurgoJanela) {
    ressalvas.push(
      "Janela DIC/FIC/DMIC zerada por expurgo (itens 178/180-A PRODIST Mód. 8 v14 — " +
        "redação literal pendente no PDF oficial); eventos DISE de emergência seguem regra " +
        "própria salvo expurgo externo/individual.",
    );
  }

  let compDic = 0n;
  let compFic = 0n;
  let compDmic = 0n;
  let windowSubCent = false;

  if (!expurgoJanela) {
    if (
      inp.dic_limite_horas !== null &&
      compareDecimal(inp.dic_limite_horas, "0") > 0 &&
      compareDecimal(inp.dic_apurado_horas, inp.dic_limite_horas) > 0
    ) {
      compDic = prodistDurationCents(inp.dic_apurado_horas, eusdbCents, keiNormal, divisorT);
      if (compDic === 0n && eusdbCents > 0n && compareDecimal(inp.dic_apurado_horas, "0") > 0) {
        windowSubCent = true;
      }
    }
    if (
      inp.dmic_limite_horas !== null &&
      compareDecimal(inp.dmic_limite_horas, "0") > 0 &&
      compareDecimal(inp.dmic_apurado_horas, inp.dmic_limite_horas) > 0
    ) {
      compDmic = prodistDurationCents(inp.dmic_apurado_horas, eusdbCents, keiNormal, divisorT);
      if (compDmic === 0n && eusdbCents > 0n && compareDecimal(inp.dmic_apurado_horas, "0") > 0) {
        windowSubCent = true;
      }
    }
    if (
      inp.fic_apurado !== null &&
      inp.fic_limite !== null &&
      inp.fic_limite > 0 &&
      inp.fic_apurado > inp.fic_limite
    ) {
      if (inp.dic_limite_horas === null || compareDecimal(inp.dic_limite_horas, "0") <= 0) {
        ressalvas.push(
          "Violação de FIC informada sem dic_limite_horas: a fórmula dimensional " +
            "(FICv / FICp) * (DICp / T) * EUSDBmédio * kei exige DICp positivo.",
        );
      } else {
        compFic = prodistFicCents(
          inp.fic_apurado,
          inp.fic_limite,
          inp.dic_limite_horas,
          eusdbCents,
          keiNormal,
          divisorT,
        );
        if (compFic === 0n && eusdbCents > 0n && inp.fic_apurado > 0) {
          windowSubCent = true;
        }
      }
    }
  }

  let vencedor = "nenhum";
  let maior = 0n;
  for (const [ind, val] of [
    ["dic", compDic],
    ["fic", compFic],
    ["dmic", compDmic],
  ]) {
    if (val > maior) {
      maior = val;
      vencedor = ind;
    }
  }

  const teto18x = eusdbCents * BigInt(prodist.teto_multiplicador_eusdb);
  const tetoAtingido = maior > teto18x;
  const maiorLimitado = tetoAtingido ? teto18x : maior;

  const rawLiquida = maiorLimitado - inp.ja_compensado_na_janela_brl;
  const janelaLiquida = rawLiquida > 0n ? rawLiquida : 0n;
  const descontado = maiorLimitado - janelaLiquida;

  let compDicri = 0n;
  let compDise = 0n;
  let sawDicriEvent = false;
  let sawDiseEvent = false;
  let disePreVigencia = false;
  let diseAtBlocked = false;
  let diseMissingDate = false;
  let diseBoundaryDec31 = false;
  const limiteEmerg = String(
    zona === "urbana"
      ? aneel.emergencia_compensacao_urbana_horas
      : aneel.emergencia_compensacao_rural_horas,
  );

  let eventSubCent = false;
  for (const ev of inp.eventos) {
    if (
      ev.dia_critico &&
      !expurgoJanela &&
      !ev.expurgo_item_178_180a &&
      ev.dicri_limite_horas !== null &&
      compareDecimal(ev.dicri_limite_horas, "0") > 0 &&
      compareDecimal(ev.duracao_horas, ev.dicri_limite_horas) > 0
    ) {
      sawDicriEvent = true;
      const evDicri = prodistDurationCents(ev.duracao_horas, eusdbCents, keiNormal, divisorMes);
      if (evDicri === 0n && eusdbCents > 0n && compareDecimal(ev.duracao_horas, "0") > 0) {
        eventSubCent = true;
      }
      compDicri += evDicri;
    }
    if (
      ev.situacao_emergencia &&
      !origemExternaDistribuicao &&
      !ev.expurgo_item_178_180a &&
      compareDecimal(ev.duracao_horas, limiteEmerg) > 0
    ) {
      if (ev.data_evento === null) {
        diseMissingDate = true;
      }
      const evDate = ev.data_evento !== null ? ev.data_evento : referenceDateIso;
      if (evDate !== null && evDate < prodist.dise_efeitos_retroativos_inicio) {
        disePreVigencia = true;
        continue;
      }
      if (evDate === prodist.dise_efeitos_retroativos_inicio) {
        diseBoundaryDec31 = true;
      }
      if (keiDise === null) {
        diseAtBlocked = true;
        compDise = null;
        continue;
      }
      sawDiseEvent = true;
      if (compDise !== null) {
        const evDise = prodistDurationCents(ev.duracao_horas, eusdbCents, keiDise, divisorMes);
        if (evDise === 0n && eusdbCents > 0n && compareDecimal(ev.duracao_horas, "0") > 0) {
          eventSubCent = true;
        }
        compDise += evDise;
      }
    }
  }

  if (sawDicriEvent) {
    ressalvas.push(
      "DICRI apurado independentemente de max(DIC, FIC, DMIC) com kei_normal e valor cheio " +
        "provisório; conferência literal de kei_dicri e Iv vs. Iv - Ip pendente no PDF v14.",
    );
  }
  if (diseMissingDate) {
    ressalvas.push(
      "Evento DISE sem data_evento informada: informe data_evento (YYYY-MM-DD) para " +
        "confirmar enquadramento na vigência da REN ANEEL nº 1.137/2025.",
    );
  }
  if (diseBoundaryDec31) {
    ressalvas.push(
      "Evento DISE na fronteira 31/12/2025: o FAQ da REN ANEEL nº 1.137/2025 registra " +
        "efeitos retroativos em 31/12/2025 (item 3.1) e eventos abrangidos em 01/01/2026 " +
        "(item 3.3); validar enquadramento exato na fatura/ANEEL.",
    );
  }
  if (disePreVigencia) {
    ressalvas.push(
      "Evento DISE anterior a 31/12/2025 não monetizado: FAQ REN ANEEL nº 1.137/2025 " +
        "distingue marco de 2 meses (30/12/2025), efeitos retroativos (31/12/2025, item 3.1) " +
        "e eventos abrangidos (01/01/2026, item 3.3).",
    );
  }
  if (diseAtBlocked) {
    ressalvas.push(
      "DISE em Alta Tensão (AT): coeficiente kei_dise_at (Eq. 52) pendente de conferência " +
        "literal no PDF PRODIST Módulo 8 v14 — valor monetário omitido (None).",
    );
  }
  if (sawDiseEvent) {
    ressalvas.push(
      "DISE (REN ANEEL nº 1.137/2025) apurado independentemente de max(DIC, FIC, DMIC); " +
        "nuance de vigência (30/12 vs. 31/12/2025 vs. 01/01/2026) e Eq. 52 (T e Iv vs. " +
        "Iv - Ip) pendentes de conferência literal no PDF v14.",
    );
  }

  let totalCents = janelaLiquida + compDicri + (compDise !== null ? compDise : 0n);
  if (!tetoAtingido && totalCents > teto18x) {
    ressalvas.push(
      "Total combinado com DICRI/DISE supera 18x EUSDBmédio; escopo exato do teto " +
        "(item 227) sobre eventos independentes pendente de conferência literal no PDF v14.",
    );
  }

  const floorCents = toCents(prodist.valor_minimo_compensacao);
  let abaixoPiso = false;
  if (compDise !== null) {
    const subCentOnly =
      totalCents === 0n &&
      ((windowSubCent && inp.ja_compensado_na_janela_brl === 0n) || eventSubCent);
    if ((totalCents > 0n && totalCents < floorCents) || subCentOnly) {
      abaixoPiso = true;
      totalCents = 0n;
      ressalvas.push(
        `Valor apurado abaixo do piso mínimo de referência (R$ ${prodist.valor_minimo_compensacao}, ` +
          "pendente de conferência literal no PDF PRODIST Módulo 8 v14).",
      );
    }
  }

  return {
    modo_eusdb: modo,
    eusdb_aproximado: aproximado,
    eusdb_medio_utilizado_brl: fromCents(eusdbCents),
    janela: inp.janela,
    grupo_tensao: inp.grupo_tensao,
    compensacao_dic_brl: fromCents(compDic),
    compensacao_fic_brl: fromCents(compFic),
    compensacao_dmic_brl: fromCents(compDmic),
    indicador_vencedor_janela: vencedor,
    maior_indicador_janela_brl: fromCents(maior),
    ja_compensado_descontado_brl: fromCents(descontado),
    compensacao_janela_liquida_brl: fromCents(janelaLiquida),
    compensacao_dicri_brl: fromCents(compDicri),
    compensacao_dise_brl: compDise === null ? null : fromCents(compDise),
    teto_18x_eusdb_brl: fromCents(teto18x),
    total_compensacao_estimada_brl: fromCents(totalCents),
    abaixo_piso_minimo: abaixoPiso,
    teto_18x_atingido: tetoAtingido,
    expurgado: expurgoJanela && !sawDiseEvent && !diseAtBlocked,
    ressalvas,
  };
}

export function evaluateAneelEnergia(
  consumidorBundle,
  socialBundle,
  rawInput = {},
  referenceDateIso = null,
) {
  assertZeroPii(rawInput);
  const { cParams, salarioMinimoRaw, refDate } = resolveBundles(
    consumidorBundle,
    socialBundle,
    referenceDateIso,
  );
  const aneel = cParams.aneel;
  const inp = {
    tipo_ocorrencia: rawInput.tipo_ocorrencia ?? "dano_eletrico_pid",
    zona: rawInput.zona ?? "urbana",
    dias_desde_dano: Number(rawInput.dias_desde_dano ?? 0),
    equipamento_refrigeracao_ou_medicamento: boolDefault(
      rawInput.equipamento_refrigeracao_ou_medicamento,
      false,
    ),
    valor_estimado_dano_cents: toCents(rawInput.valor_estimado_dano ?? "0.00"),
    horas_sem_energia: normalizeDecimalField(rawInput.horas_sem_energia, "0.0"),
    origem_externa_distribuicao: boolDefault(rawInput.origem_externa_distribuicao, false),
    violou_limite_dic_fic_dmic: boolDefault(rawInput.violou_limite_dic_fic_dmic, false),
    horas_desde_pedido_religacao: normalizeDecimalField(
      rawInput.horas_desde_pedido_religacao,
      "0.0",
    ),
    data_ocorrencia: assertIsoDateOrNull(rawInput.data_ocorrencia, "data_ocorrencia"),
    ocorreu_em_emergencia_ou_calamidade: boolDefault(
      rawInput.ocorreu_em_emergencia_ou_calamidade,
      false,
    ),
    compensacao_prodist: rawInput.compensacao_prodist ?? null,
  };

  let prazoVistoriaQtd = 0;
  let prazoVistoriaUnid = "dias_corridos";
  let prazoResp = 0;
  const prazoPag = aneel.pid_pagamento_apos_deferimento_dias_corridos;
  let compFatura = false;
  let calculoComp = null;
  let prazoRelig =
    inp.zona === "urbana" ? aneel.religacao_normal_urbana_horas : aneel.religacao_normal_rural_horas;
  let religGratuita = false;
  const direitos = [];
  const prazos = [];
  const ressalvas = [];
  const citacoes = [
    {
      norma: "Resolução Normativa ANEEL nº 1.000/2021",
      dispositivo: "Arts. 362, 435 e 599 a 622 (esp. arts. 602, 618 e 620)",
      url_oficial: URL_ANEEL_REN1000,
      resumo:
        "Responsabilidade objetiva da distribuidora por danos elétricos (PID), " +
        "prazos de vistoria/resposta/pagamento, compensação DIC/FIC/DMIC/DICRI/DISE " +
        "e religação.",
    },
  ];
  let status = "prazo_expirado_ou_nao_aplicavel";
  let resumo = "";

  if (inp.tipo_ocorrencia === "dano_eletrico_pid") {
    if (inp.equipamento_refrigeracao_ou_medicamento) {
      prazoVistoriaQtd = aneel.pid_vistoria_refrigeracao_dias_uteis;
      prazoVistoriaUnid = "dias_uteis";
    } else {
      prazoVistoriaQtd = aneel.pid_vistoria_geral_dias_corridos;
      prazoVistoriaUnid = "dias_corridos";
    }
    prazoResp =
      inp.dias_desde_dano <= aneel.pid_trilha_rapida_dias
        ? aneel.pid_resposta_ate_90d_dias_corridos
        : aneel.pid_resposta_apos_90d_dias_corridos;

    prazos.push(
      {
        descricao: "Prazo máximo para protocolar pedido de ressarcimento (PID)",
        prazo_quantidade: aneel.pid_prazo_solicitacao_anos,
        unidade: "anos",
        data_limite: null,
        base_legal: "REN ANEEL nº 1.000/2021, art. 602",
      },
      {
        descricao: "Prazo de vistoria ou retirada do equipamento pela distribuidora",
        prazo_quantidade: prazoVistoriaQtd,
        unidade: prazoVistoriaUnid,
        data_limite: null,
        base_legal: "REN ANEEL nº 1.000/2021, art. 613",
      },
      {
        descricao: "Prazo para resultado da análise após vistoria ou pedido",
        prazo_quantidade: prazoResp,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "REN ANEEL nº 1.000/2021, art. 616",
      },
      {
        descricao: "Prazo de pagamento, conserto ou substituição após deferimento",
        prazo_quantidade: prazoPag,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "REN ANEEL nº 1.000/2021, art. 618 (sem depreciação + IPCA)",
      },
    );

    if (inp.dias_desde_dano <= aneel.pid_prazo_solicitacao_dias) {
      status = "direito_configurado";
      const trilha =
        inp.dias_desde_dano <= aneel.pid_trilha_rapida_dias
          ? "trilha rápida <= 90d (dispensa documental inicial)"
          : "trilha > 90d até 5 anos";
      const unidTxt = prazoVistoriaUnid === "dias_uteis" ? "dia útil" : "dias corridos";
      const unidShort = prazoVistoriaUnid === "dias_uteis" ? "dia útil" : "dias";
      direitos.push(
        `Pedido administrativo (PID) tempestivo (${trilha}): resposta em até ${prazoResp} dias corridos.`,
        `Vistoria gratuita em até ${prazoVistoriaQtd} ${unidTxt} (não pode cobrar nem reagendar unilateralmente se faltar).`,
        `A distribuidora pode exigir no máximo ${aneel.pid_max_orcamentos_nao_credenciada} laudos/orçamentos de oficina não credenciada (ou 1 de credenciada).`,
        `Deferido o pedido, ressarcimento por conserto, troca ou depósito em até ${prazoPag} dias, sem depreciação por idade e com atualização pelo IPCA em caso de atraso (art. 618).`,
      );
      if (inp.ocorreu_em_emergencia_ou_calamidade) {
        let refPid = null;
        if (inp.data_ocorrencia !== null) {
          refPid = inp.data_ocorrencia;
        } else if (refDate !== null) {
          refPid = subtractDaysIso(refDate, inp.dias_desde_dano);
        }
        if (refPid === null || refPid >= aneel.prodist.pid_revogacao_emergencia_vigencia) {
          direitos.push(
            "Emergência ou calamidade pública não isenta a distribuidora do PID " +
              "desde 30/10/2025 (revogação do art. 621, VIII pela REN ANEEL nº 1.137/2025).",
          );
        } else {
          ressalvas.push(
            "Ocorrência anterior a 30/10/2025: antes da REN ANEEL nº 1.137/2025 " +
              "havia hipótese de exceção do art. 621, VIII para emergência/calamidade.",
          );
        }
      }
      ressalvas.push(
        "O PID administrativo cobre o aparelho elétrico; prejuízos extras (alimentos " +
          "estragados, medicamentos ou danos morais) exigem prova e via CDC/JEC.",
      );
      resumo =
        `PID elegível (${trilha}): vistoria em ${prazoVistoriaQtd} ${unidShort}, resposta em ` +
        `${prazoResp}d e pagamento em ${prazoPag}d.`;
    } else {
      ressalvas.push(
        "Ultrapassado o prazo de 5 anos (1.825 dias) para pedido administrativo PID.",
      );
      resumo = `Prazo de 5 anos para PID expirado (${inp.dias_desde_dano} dias).`;
    }
  } else if (inp.tipo_ocorrencia === "interrupcao_continuidade") {
    const gatilhoEmerg =
      inp.zona === "urbana"
        ? aneel.emergencia_compensacao_urbana_horas
        : aneel.emergencia_compensacao_rural_horas;
    prazos.push(
      {
        descricao: "Prazo para crédito automático na fatura após apuração mensal",
        prazo_quantidade: aneel.compensacao_fatura_meses,
        unidade: "meses",
        data_limite: null,
        base_legal: "REN ANEEL nº 1.000/2021 e PRODIST Módulo 8",
      },
      {
        descricao:
          "Prazo para envio de histórico e memória de cálculo de interrupções " +
          "(conferência literal CEDOC: art. 433, § 1º vs. 435 e 10 vs. 5 anos)",
        prazo_quantidade: 30,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "REN ANEEL nº 1.000/2021, art. 435",
      },
    );
    if (inp.compensacao_prodist !== null) {
      calculoComp = calculateProdistCompensation(inp.compensacao_prodist, cParams, {
        zona: inp.zona,
        origemExternaDistribuicao: inp.origem_externa_distribuicao,
        referenceDateIso: referenceDateIso !== null ? refDate : null,
      });
      ressalvas.push(...calculoComp.ressalvas);
    }

    const superouEmerg = compareDecimal(inp.horas_sem_energia.rawStr, String(gatilhoEmerg)) > 0;
    const temValorProdist =
      calculoComp !== null &&
      (toCents(calculoComp.total_compensacao_estimada_brl) > 0n ||
        calculoComp.compensacao_dise_brl === null);
    if (inp.origem_externa_distribuicao && !temValorProdist) {
      compFatura = false;
      status = "prazo_expirado_ou_nao_aplicavel";
      ressalvas.push(
        "Interrupções com origem externa comprovada ao sistema de distribuição são " +
          "expurgadas do cálculo automático de compensação DIC/FIC/DMIC.",
      );
      resumo =
        "Interrupção de origem externa ao sistema de distribuição não gera compensação " +
        "automática regulatória na fatura.";
    } else if (inp.violou_limite_dic_fic_dmic || superouEmerg || temValorProdist) {
      compFatura = true;
      status = "direito_configurado";
      direitos.push(
        "Compensação financeira automática em crédito na fatura de energia em até " +
          `${aneel.compensacao_fatura_meses} meses após o período de apuração.`,
      );
      const temDiseVigente =
        calculoComp !== null &&
        ((calculoComp.compensacao_dise_brl !== null &&
          toCents(calculoComp.compensacao_dise_brl) > 0n) ||
          calculoComp.compensacao_dise_brl === null);
      const diseEventsExplicit =
        inp.compensacao_prodist !== null && Array.isArray(inp.compensacao_prodist.eventos)
          ? inp.compensacao_prodist.eventos.filter(
              (ev) => ev.situacao_emergencia && ev.data_evento !== null && ev.data_evento !== undefined,
            )
          : [];
      const somenteDisePreVigencia =
        diseEventsExplicit.length > 0 &&
        diseEventsExplicit.every(
          (ev) => String(ev.data_evento) < aneel.prodist.dise_efeitos_retroativos_inicio,
        );
      if ((superouEmerg && !somenteDisePreVigencia) || temDiseVigente) {
        direitos.push(
          `Gatilho emergencial vigente desde 01/01/2026: interrupção acima de ${gatilhoEmerg}h na área ${inp.zona}.`,
        );
      }
      ressalvas.push(
        "O valor exato do crédito depende do EUSDBmédio (parcela TUSD Fio B) da unidade " +
          "e da apuração de indicadores DIC/FIC/DMIC/DICRI/DISE pela distribuidora.",
      );
      if (calculoComp !== null && toCents(calculoComp.total_compensacao_estimada_brl) > 0n) {
        resumo =
          `Compensação estimada PRODIST Mód. 8 v14: R$ ` +
          `${calculoComp.total_compensacao_estimada_brl} (crédito em até ` +
          `${aneel.compensacao_fatura_meses} meses).`;
      } else {
        resumo =
          "Compensação automática em fatura cabível (crédito em até " +
          `${aneel.compensacao_fatura_meses} meses).`;
      }
    } else {
      status = "pendente_prazo_fornecedor";
      direitos.push(
        `Compensação automática por emergência aplica-se acima de ${gatilhoEmerg}h ` +
          `em área ${inp.zona}, ou quando violados os limites mensais de DIC/FIC/DMIC.`,
      );
      if (
        calculoComp !== null &&
        (calculoComp.abaixo_piso_minimo || toCents(calculoComp.ja_compensado_descontado_brl) > 0n)
      ) {
        resumo =
          `Violação apurada sem saldo líquido a compensar (abaixo do piso mínimo ou ` +
          `já abatida na janela; R$ ${calculoComp.total_compensacao_estimada_brl}).`;
      } else {
        resumo =
          `Interrupção de ${inp.horas_sem_energia.rawStr}h abaixo do gatilho emergencial ` +
          `(${gatilhoEmerg}h ${inp.zona}) sem violação informada de DIC/FIC/DMIC.`;
      }
    }
  } else if (inp.tipo_ocorrencia === "corte_indevido") {
    prazoRelig = aneel.religacao_corte_indevido_horas;
    religGratuita = true;
    compFatura = true;
    status = "direito_configurado";
    prazos.push({
      descricao: "Prazo máximo para religação em suspensão indevida do fornecimento",
      prazo_quantidade: prazoRelig,
      unidade: "horas",
      data_limite: null,
      base_legal: "REN ANEEL nº 1.000/2021, art. 362, I",
    });
    direitos.push(
      `Religação obrigatória em até ${prazoRelig} horas a partir da constatação.`,
      "Proibição absoluta de cobrar taxa de religação (religação gratuita).",
      "Compensação financeira automática na fatura pela suspensão indevida.",
    );
    resumo =
      `Corte indevido: religação gratuita em até ${prazoRelig} horas e crédito de ` +
      "compensação na fatura (art. 362 REN 1.000).";
  } else {
    prazoRelig =
      inp.zona === "urbana" ? aneel.religacao_normal_urbana_horas : aneel.religacao_normal_rural_horas;
    prazos.push({
      descricao: `Prazo máximo para religação normal (${inp.zona})`,
      prazo_quantidade: prazoRelig,
      unidade: "horas",
      data_limite: null,
      base_legal: "REN ANEEL nº 1.000/2021, art. 362, IV e V",
    });
    if (compareDecimal(inp.horas_desde_pedido_religacao.rawStr, String(prazoRelig)) > 0) {
      compFatura = true;
      status = "direito_configurado";
      direitos.push(
        `Prazo regulamentar de religação (${prazoRelig}h em área ${inp.zona}) ultrapassado.`,
        "Direito à religação imediata e compensação automática em fatura pelo atraso.",
      );
      resumo =
        `Religação atrasada (${inp.horas_desde_pedido_religacao.rawStr}h > ${prazoRelig}h ` +
        `${inp.zona}): cabe compensação automática na fatura.`;
    } else {
      status = "pendente_prazo_fornecedor";
      direitos.push(
        `Distribuidora ainda dentro do prazo regulamentar de ${prazoRelig}h ` +
          `para religação em área ${inp.zona}.`,
      );
      resumo =
        `Pedido de religação dentro do prazo de ${prazoRelig}h ` +
        `(${inp.horas_desde_pedido_religacao.rawStr}h decorridas).`;
    }
  }

  const jecRefStr =
    inp.valor_estimado_dano_cents > 0n ? fromCents(inp.valor_estimado_dano_cents) : null;

  return {
    versao_parametros: cParams.meta.version,
    status,
    tipo_ocorrencia: inp.tipo_ocorrencia,
    prazo_vistoria_quantidade: prazoVistoriaQtd,
    prazo_vistoria_unidade: prazoVistoriaUnid,
    prazo_resposta_dias: prazoResp,
    prazo_ressarcimento_dias: prazoPag,
    compensacao_fatura_cabivel: compFatura,
    prazo_religacao_horas: prazoRelig,
    religacao_gratuita: religGratuita,
    calculo_compensacao: calculoComp,
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: aneelActionSteps(),
    juizado_especial: evaluateJecRouting(jecRefStr, salarioMinimoRaw, cParams.jec),
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_CONSUMIDOR,
  };
}

function decAdd(a, b) {
  const s = Math.max(a.scale, b.scale);
  return {
    intVal: a.intVal * 10n ** BigInt(s - a.scale) + b.intVal * 10n ** BigInt(s - b.scale),
    scale: s,
  };
}

function decSub(a, b) {
  const s = Math.max(a.scale, b.scale);
  return {
    intVal: a.intVal * 10n ** BigInt(s - a.scale) - b.intVal * 10n ** BigInt(s - b.scale),
    scale: s,
  };
}

function decMul(a, b) {
  return {
    intVal: a.intVal * b.intVal,
    scale: a.scale + b.scale,
  };
}

function decCmp(a, b) {
  const s = Math.max(a.scale, b.scale);
  const va = a.intVal * 10n ** BigInt(s - a.scale);
  const vb = b.intVal * 10n ** BigInt(s - b.scale);
  if (va < vb) return -1;
  if (va > vb) return 1;
  return 0;
}

function decToCents(d) {
  return divHalfUpBigInt(d.intVal * 100n, 10n ** BigInt(d.scale));
}

function decDivToCents(num, den) {
  if (den.intVal <= 0n) {
    throw new Error("Divisor deve ser estritamente positivo.");
  }
  return divHalfUpBigInt(
    num.intVal * 100n * 10n ** BigInt(den.scale),
    den.intVal * 10n ** BigInt(num.scale),
  );
}

function decFormatExact(d) {
  const neg = d.intVal < 0n;
  const absStr = (neg ? -d.intVal : d.intVal).toString();
  if (d.scale === 0) {
    return (neg ? "-" : "") + absStr;
  }
  const padded = absStr.padStart(d.scale + 1, "0");
  const idx = padded.length - d.scale;
  return (neg ? "-" : "") + padded.slice(0, idx) + "." + padded.slice(idx);
}

function reqNonNegDec(raw, fieldName, { gtZero = false } = {}) {
  if (raw === undefined || raw === null || String(raw).trim() === "") {
    throw new Error(`Campo obrigatório ausente: '${fieldName}'.`);
  }
  const d = parseDecimalParts(raw);
  if (gtZero ? d.intVal <= 0n : d.intVal < 0n) {
    throw new Error(`Campo '${fieldName}' fora do intervalo válido: '${raw}'.`);
  }
  return { rawStr: String(raw).trim(), dec: d };
}

function optNonNegDec(raw, fieldName) {
  if (raw === undefined || raw === null || String(raw).trim() === "") {
    return null;
  }
  const d = parseDecimalParts(raw);
  if (d.intVal < 0n) {
    throw new Error(`Campo '${fieldName}' não pode ser negativo: '${raw}'.`);
  }
  return { rawStr: String(raw).trim(), dec: d };
}

function formatBrDate(isoDate) {
  const [y, m, d] = isoDate.split("-");
  return `${d}/${m}/${y}`;
}

export function evaluateAneelTarifaBranca(consumidorBundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params: cParams } = loadParams(consumidorBundle, referenceDateIso);
  const tb = cParams.aneel.tarifa_branca;

  const consumo = reqNonNegDec(rawInput.consumo_mensal_kwh ?? "0", "consumo_mensal_kwh");
  if (decCmp(consumo.dec, { intVal: 1_000_000n, scale: 0 }) > 0) {
    throw new Error("consumo_mensal_kwh excede o limite máximo (1000000).");
  }
  const tipoLigacao = rawInput.tipo_ligacao ?? "monofasico";
  if (!["monofasico", "bifasico", "trifasico"].includes(tipoLigacao)) {
    throw new Error(
      `tipo_ligacao inválido: '${tipoLigacao}'. Use 'monofasico', 'bifasico' ou 'trifasico'.`,
    );
  }
  const d1000 = { intVal: 1000n, scale: 0 };
  const tConv = reqNonNegDec(rawInput.tarifa_convencional_kwh, "tarifa_convencional_kwh", {
    gtZero: true,
  });
  const tPonta = reqNonNegDec(rawInput.tarifa_ponta_kwh, "tarifa_ponta_kwh");
  const tInter = reqNonNegDec(rawInput.tarifa_intermediario_kwh, "tarifa_intermediario_kwh");
  const tFp = reqNonNegDec(rawInput.tarifa_fora_ponta_kwh, "tarifa_fora_ponta_kwh");
  if (
    decCmp(tConv.dec, d1000) > 0 ||
    decCmp(tPonta.dec, d1000) > 0 ||
    decCmp(tInter.dec, d1000) > 0 ||
    decCmp(tFp.dec, d1000) > 0
  ) {
    throw new Error("Tarifas excedem o limite máximo (1000 R$/kWh).");
  }

  const pctPontaInf = optNonNegDec(rawInput.pct_ponta_informado, "pct_ponta_informado");
  const pctInterInf = optNonNegDec(rawInput.pct_inter_informado, "pct_inter_informado");
  if ((pctPontaInf !== null) !== (pctInterInf !== null)) {
    throw new Error(
      "Informe `pct_ponta_informado` e `pct_inter_informado` juntos, ou omita ambos.",
    );
  }
  const d100 = { intVal: 100n, scale: 0 };
  const d1 = { intVal: 1n, scale: 0 };
  const d0 = { intVal: 0n, scale: 0 };
  if (
    pctPontaInf !== null &&
    pctInterInf !== null &&
    decCmp(decAdd(pctPontaInf.dec, pctInterInf.dec), d100) > 0
  ) {
    throw new Error("pct_ponta_informado + pct_inter_informado não pode exceder 100%.");
  }

  const icms = optNonNegDec(rawInput.icms_aliquota, "icms_aliquota");
  const pis = optNonNegDec(rawInput.piscofins_aliquota, "piscofins_aliquota");
  if (icms !== null && decCmp(icms.dec, d1) >= 0) {
    throw new Error("icms_aliquota deve ser estritamente menor que 1.");
  }
  if (pis !== null && decCmp(pis.dec, d1) >= 0) {
    throw new Error("piscofins_aliquota deve ser estritamente menor que 1.");
  }
  const icmsDec = icms !== null ? icms.dec : d0;
  const pisDec = pis !== null ? pis.dec : d0;
  const aliqTotal = decAdd(icmsDec, pisDec);
  if (decCmp(aliqTotal, d1) >= 0) {
    throw new Error("icms_aliquota + piscofins_aliquota deve ser estritamente menor que 1.");
  }

  const cosipRaw = optNonNegDec(rawInput.cosip_fixa_brl ?? "0.00", "cosip_fixa_brl");
  const cosipDec = cosipRaw !== null ? cosipRaw.dec : d0;
  if (decCmp(cosipDec, { intVal: 10_000n, scale: 0 }) > 0) {
    throw new Error("cosip_fixa_brl excede o limite máximo (10000).");
  }
  const cosipCents = decToCents(cosipDec);
  const tributosAplicados = icms !== null || pis !== null || cosipDec.intVal > 0n;
  const divisor = decCmp(aliqTotal, d0) > 0 ? decSub(d1, aliqTotal) : null;
  if (divisor !== null && divisor.intVal <= 0n) {
    throw new Error("Divisor tributário (1 - ICMS - PIS/COFINS) deve ser positivo.");
  }

  let custoDisp;
  if (tipoLigacao === "monofasico") {
    custoDisp = tb.custo_disponibilidade_mono_kwh;
  } else if (tipoLigacao === "bifasico") {
    custoDisp = tb.custo_disponibilidade_bifasico_kwh;
  } else {
    custoDisp = tb.custo_disponibilidade_trifasico_kwh;
  }
  const custoDispDec = { intVal: BigInt(custoDisp), scale: 0 };
  const pisoAplicado = decCmp(consumo.dec, custoDispDec) < 0;
  const consumoFatDec = pisoAplicado ? custoDispDec : consumo.dec;
  const consumoFatStr = pisoAplicado ? String(custoDisp) : decFormatExact(consumo.dec);

  const ressalvas = [
    "Sem medição horária real (curva de carga), a Tarifa Branca pode encarecer a conta " +
      "caso o consumo no horário de ponta supere o ponto de equilíbrio.",
  ];
  const elegivelBaixaRenda = boolDefault(rawInput.elegivel_tsee_ou_desconto_social, false);
  if (icms === null && pis === null) {
    ressalvas.push(
      "Tarifas homologadas pela ANEEL são valores sem tributos (ICMS, PIS/COFINS e COSIP); " +
        "informe alíquotas para estimar a fatura final.",
    );
  } else if (icms === null || pis === null) {
    const faltantes = icms === null ? "ICMS" : "PIS/COFINS";
    ressalvas.push(
      `Alíquota de ${faltantes} não informada: o valor estimado usa tarifas ANEEL ` +
        `sem ${faltantes}.`,
    );
  }
  if (pisoAplicado) {
    ressalvas.push(
      `Consumo abaixo do custo de disponibilidade (${custoDisp} kWh para ligação ` +
        `${tipoLigacao} — art. 291 da REN ANEEL nº 1.000/2021); aplicado piso mínimo ` +
        "de faturamento.",
    );
  }

  let avisoHc = null;
  if (elegivelBaixaRenda) {
    avisoHc =
      "Tarifa Hora Certa: unidades TSEE e Desconto Social estão excluídas da transição " +
      "automática (aprovada em 11/12/2026, CP nº 46/2025; número final da REN no DOU " +
      "ainda pendente).";
  } else if (decCmp(consumo.dec, { intVal: BigInt(tb.hora_certa_faixa1_kwh), scale: 0 }) >= 0) {
    avisoHc =
      `Tarifa Hora Certa: consumo >= ${tb.hora_certa_faixa1_kwh} kWh/mês enquadra-se na ` +
      `transição prevista para ${tb.hora_certa_faixa1_mes} (aprovada em 11/12/2026, CP nº ` +
      "46/2025; número final da REN no DOU ainda pendente).";
  } else if (decCmp(consumo.dec, { intVal: BigInt(tb.hora_certa_faixa2_kwh), scale: 0 }) >= 0) {
    avisoHc =
      `Tarifa Hora Certa: consumo >= ${tb.hora_certa_faixa2_kwh} kWh/mês enquadra-se na ` +
      `transição prevista para ${tb.hora_certa_faixa2_mes} (aprovada em 11/12/2026, CP nº ` +
      "46/2025; número final da REN no DOU ainda pendente).";
  } else if (decCmp(consumo.dec, { intVal: BigInt(tb.hora_certa_faixa3_kwh), scale: 0 }) >= 0) {
    avisoHc =
      `Tarifa Hora Certa: consumo >= ${tb.hora_certa_faixa3_kwh} kWh/mês enquadra-se na ` +
      `transição prevista para ${tb.hora_certa_faixa3_mes} (aprovada em 11/12/2026, CP nº ` +
      "46/2025; número final da REN no DOU ainda pendente).";
  }

  let avisoGd = null;
  if (boolDefault(rawInput.possui_geracao_distribuida, false)) {
    avisoGd =
      "Unidade com geração distribuída (SCEE): fontes secundárias apontam preservação " +
      `da GD I até ${formatBrDate(tb.hora_certa_gd1_preservacao_fim)}. ` +
      `${tb.hora_certa_gd_novos_nota}. ` +
      "Atenção ao fator de conversão/compensação entre postos tarifários no SCEE " +
      "(ex.: energia injetada fora ponta compensada no horário de ponta).";
  }

  const divisorStr = divisor !== null ? decFormatExact(divisor) : null;

  if (elegivelBaixaRenda) {
    const bloqueio =
      "Unidade elegível à Baixa Renda (TSEE ou Desconto Social) não pode optar pela " +
      "Tarifa Branca (vedação da REN ANEEL nº 1.000/2021).";
    return {
      versao_parametros: cParams.meta.version,
      elegivel_tarifa_branca: false,
      bloqueio_motivo: bloqueio,
      custo_disponibilidade_kwh: custoDisp,
      piso_disponibilidade_aplicado: pisoAplicado,
      tributos_aplicados: tributosAplicados,
      tributos_divisor: divisorStr,
      cosip_aplicada_brl: fromCents(cosipCents),
      pct_ponta_equilibrio_max: null,
      cenarios: [],
      recomendacao: "bloqueada_baixa_renda",
      aviso_hora_certa: avisoHc,
      aviso_geracao_distribuida: avisoGd,
      ressalvas,
      resumo: bloqueio,
      aviso_legal: AVISO_LEGAL_CONSUMIDOR,
    };
  }

  const interRef =
    pctInterInf !== null ? pctInterInf.dec : parseDecimalParts(tb.perfil_conservador_inter_pct);
  const spreadPontaFp = decSub(tPonta.dec, tFp.dec);
  let pctEquilibrio = null;
  if (spreadPontaFp.intVal <= 0n) {
    ressalvas.push(
      "Tarifa de ponta <= tarifa fora ponta: ponto de equilíbrio (break-even) não aplicável.",
    );
  } else {
    const num = decSub(
      decMul(d100, decSub(tConv.dec, tFp.dec)),
      decMul(interRef, decSub(tInter.dec, tFp.dec)),
    );
    if (num.intVal <= 0n) {
      pctEquilibrio = "0.00";
      const origemInter =
        pctInterInf !== null
          ? `informado (${decFormatExact(interRef)}%)`
          : `conservador (${decFormatExact(interRef)}%)`;
      ressalvas.push(
        `Mesmo com 0% de consumo na ponta, o posto intermediário ${origemInter} já ` +
          "iguala ou supera o custo da tarifa convencional.",
      );
    } else {
      const maxPossible = decSub(d100, interRef);
      if (decCmp(num, decMul(maxPossible, spreadPontaFp)) >= 0) {
        pctEquilibrio = fromCents(decToCents(maxPossible));
      } else {
        pctEquilibrio = fromCents(decDivToCents(num, spreadPontaFp));
      }
    }
  }

  const perfis = [
    [
      "conservador_estresse",
      parseDecimalParts(tb.perfil_conservador_ponta_pct),
      parseDecimalParts(tb.perfil_conservador_inter_pct),
      parseDecimalParts(tb.perfil_conservador_fora_ponta_pct),
    ],
  ];
  if (pctPontaInf !== null && pctInterInf !== null) {
    const pctFpInf = decSub(decSub(d100, pctPontaInf.dec), pctInterInf.dec);
    perfis.push(["perfil_informado", pctPontaInf.dec, pctInterInf.dec, pctFpInf]);
  }
  perfis.push([
    "otimista",
    parseDecimalParts(tb.perfil_otimista_ponta_pct),
    parseDecimalParts(tb.perfil_otimista_inter_pct),
    parseDecimalParts(tb.perfil_otimista_fora_ponta_pct),
  ]);

  const applyTaxCosipCents = (baseNum, baseDen) => {
    const effDen = divisor !== null ? decMul(baseDen, divisor) : baseDen;
    const finalNum = decAdd(baseNum, decMul(cosipDec, effDen));
    return decDivToCents(finalNum, effDen);
  };

  const convCents = applyTaxCosipCents(decMul(consumoFatDec, tConv.dec), d1);
  const cenarios = [];
  for (const [nome, pPct, iPct, fpPct] of perfis) {
    const numBranca = decMul(
      consumoFatDec,
      decAdd(decAdd(decMul(pPct, tPonta.dec), decMul(iPct, tInter.dec)), decMul(fpPct, tFp.dec)),
    );
    const brancaCents = applyTaxCosipCents(numBranca, d100);
    const diffCents = brancaCents - convCents;
    const econPct =
      convCents > 0n ? fromCents(divHalfUpBigInt((convCents - brancaCents) * 10000n, convCents)) : null;
    cenarios.push({
      nome,
      pct_ponta: fromCents(decToCents(pPct)),
      pct_intermediario: fromCents(decToCents(iPct)),
      pct_fora_ponta: fromCents(decToCents(fpPct)),
      consumo_faturado_kwh: consumoFatStr,
      valor_convencional_brl: fromCents(convCents),
      valor_branca_brl: fromCents(brancaCents),
      diferenca_brl: fromCents(diffCents),
      economia_percentual: econPct,
      vantajosa: brancaCents < convCents,
      piso_disponibilidade_aplicado: pisoAplicado,
    });
  }

  const cCons = cenarios[0];
  const cInf = cenarios.find((c) => c.nome === "perfil_informado") ?? null;
  const cOtim = cenarios[cenarios.length - 1];

  let recomendacao;
  let resumo;
  if (cCons.vantajosa) {
    const absDiff = fromCents(toCents(cCons.diferenca_brl) < 0n ? -toCents(cCons.diferenca_brl) : toCents(cCons.diferenca_brl));
    recomendacao = "favoravel_com_cautela";
    resumo =
      `Tarifa Branca vantajosa mesmo no cenário conservador ` +
      `(${tb.perfil_conservador_ponta_pct}% ponta: economia de ` +
      `R$ ${absDiff}/mês).`;
  } else if ((cInf !== null && cInf.vantajosa) || cOtim.vantajosa) {
    const eqTxt = pctEquilibrio !== null ? `${pctEquilibrio}%` : "N/A";
    recomendacao = "avaliar_com_medicao_horaria";
    resumo =
      `Resultado depende do perfil horário: mantenha consumo na ponta <= ${eqTxt} ` +
      "(avalie com medição horária antes de migrar).";
  } else {
    recomendacao = "manter_convencional";
    resumo = "Tarifa Convencional recomendada em todos os cenários simulados.";
  }

  return {
    versao_parametros: cParams.meta.version,
    elegivel_tarifa_branca: true,
    bloqueio_motivo: null,
    custo_disponibilidade_kwh: custoDisp,
    piso_disponibilidade_aplicado: pisoAplicado,
    tributos_aplicados: tributosAplicados,
    tributos_divisor: divisorStr,
    cosip_aplicada_brl: fromCents(cosipCents),
    pct_ponta_equilibrio_max: pctEquilibrio,
    cenarios,
    recomendacao,
    aviso_hora_certa: avisoHc,
    aviso_geracao_distribuida: avisoGd,
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_CONSUMIDOR,
  };
}

// ---------------------------------------------------------------------------
// 4. Telecomunicações (Novo RGC Anatel Res. nº 765/2023)
// ---------------------------------------------------------------------------

function anatelActionSteps() {
  return [
    {
      ordem: 1,
      canal: "Atendimento / App da Operadora",
      acao:
        "Abrir contestação, cancelamento ou solicitação de reparo exigindo número de " +
        "protocolo (envio obrigatório em até 1 dia; histórico guardado por 3 anos).",
      documentos_sugeridos: [
        "Número de protocolo",
        "Fatura detalhada ou comprovante do pedido de cancelamento",
      ],
      url_oficial: null,
    },
    {
      ordem: 2,
      canal: "Ouvidoria da Operadora & Portal Anatel Consumidor",
      acao:
        "Caso não seja resolvido ou exceda 30 dias na contestação, registrar reclamação " +
        "na Anatel (prazo de resposta da prestadora de 10 dias corridos).",
      documentos_sugeridos: ["Protocolo original da operadora", "Prints/gravações"],
      url_oficial: URL_ANATEL_CONSUMIDOR,
    },
    {
      ordem: 3,
      canal: "Consumidor.gov.br / Procon / Juizado Especial Cível",
      acao: "Acionar órgãos de defesa ou JEC para restituição em dobro e reparação.",
      documentos_sugeridos: ["Comprovantes de pagamento em excesso ou cobranças indevidas"],
      url_oficial: URL_CONSUMIDOR_GOV,
    },
  ];
}

export function evaluateAnatelTelecom(
  consumidorBundle,
  socialBundle,
  rawInput = {},
  referenceDateIso = null,
) {
  assertZeroPii(rawInput);
  const { cParams, salarioMinimoRaw } = resolveBundles(
    consumidorBundle,
    socialBundle,
    referenceDateIso,
  );
  const anatel = cParams.anatel;
  const inp = {
    tipo_ocorrencia: rawInput.tipo_ocorrencia ?? "contestacao_fatura",
    servico: rawInput.servico ?? "banda_larga",
    dias_desde_cobranca: Number(rawInput.dias_desde_cobranca ?? 0),
    valor_contestado_cents: toCents(rawInput.valor_contestado ?? "0.00"),
    ja_pagou_valor_contestado: boolDefault(rawInput.ja_pagou_valor_contestado, false),
    dias_sem_resposta_contestacao: Number(rawInput.dias_sem_resposta_contestacao ?? 0),
    engano_justificavel: boolDefault(rawInput.engano_justificavel, false),
    canal_cancelamento: rawInput.canal_cancelamento ?? "sem_atendente_digital",
    em_fidelidade: boolDefault(rawInput.em_fidelidade, false),
    meses_fidelidade_total: Number(rawInput.meses_fidelidade_total ?? 12),
    meses_restantes_fidelidade: Number(rawInput.meses_restantes_fidelidade ?? 0),
    valor_multa_fidelidade_integral_cents: toCents(
      rawInput.valor_multa_fidelidade_integral ?? "0.00",
    ),
    descumprimento_operadora_ou_aumento_indevido: boolDefault(
      rawInput.descumprimento_operadora_ou_aumento_indevido,
      false,
    ),
    horas_sem_servico: normalizeDecimalField(rawInput.horas_sem_servico, "0.0"),
    valor_mensal_plano_cents: toCents(rawInput.valor_mensal_plano ?? "0.00"),
    recebeu_aviso_previo_15d: boolDefault(rawInput.recebeu_aviso_previo_15d, false),
    havia_contestacao_aberta: boolDefault(rawInput.havia_contestacao_aberta, false),
  };

  let suspCobranca = false;
  let devolucaoDobro = false;
  let valorRestCents = 0n;
  let multaPropCents = 0n;
  let descInterrupcaoCents = 0n;
  let efeitoImediato = false;
  let prazoCancDu = 0;
  const direitos = [];
  const prazos = [];
  const ressalvas = [];
  const citacoes = [
    {
      norma: "Resolução Anatel nº 765/2023 (Novo RGC, vigente desde 02/09/2025)",
      dispositivo: "Arts. 9º, 12, 13, 58, 60 a 62, 67 a 72 e 82 a 85",
      url_oficial: URL_ANATEL_RES765,
      resumo:
        "Prazo de 3 anos para contestar cobrança, resposta em 30d com suspensão do valor " +
        "contestado, cancelamento imediato/2d úteis e histórico por 3 anos.",
    },
  ];
  let status = "prazo_expirado_ou_nao_aplicavel";
  let resumo = "";

  if (inp.tipo_ocorrencia === "contestacao_fatura") {
    prazos.push(
      {
        descricao: "Prazo máximo para contestar valores cobrados pela operadora",
        prazo_quantidade: anatel.contestacao_prazo_anos,
        unidade: "anos",
        data_limite: null,
        base_legal: "Novo RGC (Res. Anatel nº 765/2023), art. 60",
      },
      {
        descricao: "Prazo máximo de resposta da operadora após contestação",
        prazo_quantidade: anatel.contestacao_resposta_dias_corridos,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "Novo RGC (Res. Anatel nº 765/2023), art. 61",
      },
    );
    if (inp.dias_desde_cobranca <= anatel.contestacao_prazo_dias) {
      suspCobranca = !inp.ja_pagou_valor_contestado;
      if (inp.ja_pagou_valor_contestado) {
        if (inp.engano_justificavel) {
          status = "elegivel_com_ressalvas";
          devolucaoDobro = false;
          valorRestCents = inp.valor_contestado_cents;
          direitos.push(
            `Restituição simples de ${formatBrlFromCents(valorRestCents)} em até ` +
              `${anatel.devolucao_prazo_dias_corridos} dias (abatimento ou depósito).`,
          );
        } else {
          status = "direito_configurado";
          devolucaoDobro = true;
          valorRestCents = inp.valor_contestado_cents * 2n;
          direitos.push(
            `Restituição em dobro do valor pago indevidamente: ${formatBrlFromCents(valorRestCents)} (art. 42 CDC / STJ Tema 929).`,
          );
        }
      } else {
        status = "direito_configurado";
        direitos.push(
          "Cobrança do valor contestado não pago fica suspensa até resposta formal " +
            "(sem corte nem negativação por esse débito).",
          "Operadora deve emitir gratuitamente nova fatura apenas com valores " +
            "incontroversos e prazo adicional para pagamento.",
        );
      }
      if (inp.dias_sem_resposta_contestacao > anatel.contestacao_resposta_dias_corridos) {
        direitos.push(
          `Prazo de ${anatel.contestacao_resposta_dias_corridos} dias para resposta ` +
            "excedido: cobrança não paga deve ser cancelada automaticamente ou valor pago " +
            "devolvido (art. 62 do RGC).",
        );
      }
      resumo =
        `Contestação tempestiva (<= ${anatel.contestacao_prazo_anos} anos): ` +
        (inp.ja_pagou_valor_contestado
          ? `restituição estimada de ${formatBrlFromCents(valorRestCents)}.`
          : "suspensão automática da cobrança contestada e nova fatura gratuita.");
    } else {
      ressalvas.push(
        "Prazo administrativo de contestação no RGC (3 anos) ultrapassado; verifique " +
          "prazo civil aplicável conforme a natureza do serviço (ex.: cobrança de serviço " +
          "não contratado na telefonia - 10 anos no STJ).",
      );
      resumo = `Prazo de contestação de 3 anos no RGC expirado (${inp.dias_desde_cobranca} dias).`;
    }
  } else if (inp.tipo_ocorrencia === "cancelamento") {
    status = "direito_configurado";
    if (inp.canal_cancelamento === "com_atendente") {
      efeitoImediato = true;
      prazoCancDu = 0;
      direitos.push(
        "Cancelamento com atendente produz efeitos IMEDIATOS (vedada cobrança " +
          "posterior ao pedido, ainda que a baixa técnica leve prazo).",
      );
    } else {
      efeitoImediato = false;
      prazoCancDu = anatel.cancelamento_sem_atendente_dias_uteis;
      prazos.push({
        descricao: "Efeito do cancelamento digital sem intervenção de atendente",
        prazo_quantidade: prazoCancDu,
        unidade: "dias_uteis",
        data_limite: null,
        base_legal: "Novo RGC (Res. Anatel nº 765/2023), art. 83",
      });
      direitos.push(
        `Cancelamento automático sem atendente produz efeitos em até ${prazoCancDu} ` +
          "dias úteis (permitida apenas cobrança proporcional até essa data).",
      );
    }
    direitos.push(
      "Acesso aos canais digitais e comprovantes permanece disponível por 6 meses após a rescisão (art. 13 do RGC).",
      "Devolução de modem/decodificador não impede o cancelamento nem o término da cobrança mensal.",
    );
    if (
      inp.em_fidelidade &&
      !inp.descumprimento_operadora_ou_aumento_indevido &&
      inp.meses_restantes_fidelidade > 0
    ) {
      const cappedRem = Math.min(inp.meses_restantes_fidelidade, inp.meses_fidelidade_total);
      multaPropCents = divHalfUpBigInt(
        inp.valor_multa_fidelidade_integral_cents * BigInt(cappedRem),
        BigInt(inp.meses_fidelidade_total),
      );
      direitos.push(
        `Multa de fidelidade limitada estritamente à proporção dos meses restantes ` +
          `(${cappedRem}/${inp.meses_fidelidade_total}): ${formatBrlFromCents(multaPropCents)}.`,
      );
      if (inp.meses_fidelidade_total > anatel.fidelidade_max_pf_meses) {
        ressalvas.push(
          `Prazo de fidelidade para pessoa física não pode superar ` +
            `${anatel.fidelidade_max_pf_meses} meses (cláusula excedente é questionável).`,
        );
      }
    } else {
      multaPropCents = 0n;
      if (inp.descumprimento_operadora_ou_aumento_indevido) {
        direitos.push(
          "Isenção de multa de fidelidade por descumprimento contratual da prestadora " +
            "ou reajuste/alteração unilateral indevida.",
        );
      }
    }
    resumo =
      "Cancelamento " +
      (efeitoImediato ? "com efeito imediato (atendente)" : `em ${prazoCancDu} dias úteis (digital)`) +
      `; multa proporcional estimada: ${formatBrlFromCents(multaPropCents)}.`;
  } else if (inp.tipo_ocorrencia === "interrupcao_servico") {
    if (compareDecimal(inp.horas_sem_servico.rawStr, "0") > 0) {
      status =
        inp.valor_mensal_plano_cents > 0n ? "direito_configurado" : "elegivel_com_ressalvas";
      const denom = BigInt(anatel.horas_mes_referencia) * 10n ** BigInt(inp.horas_sem_servico.parts.scale);
      const calcCents = divHalfUpBigInt(
        inp.valor_mensal_plano_cents * inp.horas_sem_servico.parts.intVal,
        denom,
      );
      descInterrupcaoCents =
        calcCents < inp.valor_mensal_plano_cents ? calcCents : inp.valor_mensal_plano_cents;
      direitos.push(
        `Abatimento proporcional mínimo pelo tempo sem serviço (${inp.horas_sem_servico.rawStr}h): ` +
          `${formatBrlFromCents(descInterrupcaoCents)} sobre mensalidade de ` +
          `${formatBrlFromCents(inp.valor_mensal_plano_cents)}.`,
      );
      ressalvas.push(
        "Regulamentos de qualidade e CDC asseguram abatimento do período inativo e " +
          "eventual indenização adicional por prejuízos comprovados no trabalho/estudo.",
      );
      resumo =
        `Interrupção de ${inp.horas_sem_servico.rawStr}h: abatimento proporcional mínimo de ` +
        `${formatBrlFromCents(descInterrupcaoCents)}.`;
    } else {
      status = "pendente_prazo_fornecedor";
      resumo = "Informe `horas_sem_servico` maior que zero para apurar abatimento.";
    }
  } else {
    prazos.push({
      descricao: "Notificação prévia mínima antes de suspensão por inadimplência",
      prazo_quantidade: anatel.suspensao_aviso_previo_dias,
      unidade: "dias_corridos",
      data_limite: null,
      base_legal: "Novo RGC (Res. Anatel nº 765/2023)",
    });
    if (!inp.recebeu_aviso_previo_15d || inp.havia_contestacao_aberta) {
      status = "direito_configurado";
      direitos.push(
        "Suspensão irregular (sem notificação prévia de 15 dias ou com contestação de " +
          "débito em aberto).",
        "Direito ao restabelecimento imediato sem taxa de religação e abatimento " +
          "proporcional dos dias interrompidos.",
      );
      resumo = "Suspensão indevida configurada: direito a religação imediata sem ônus.";
    } else {
      ressalvas.push(
        "No Novo RGC (Res. 765/2023), após notificação regular de 15 dias sem contestação " +
          "aberta, a prestadora pode realizar suspensão integral; após quitação ou acordo, o " +
          "serviço deve ser restabelecido.",
      );
      resumo =
        "Notificação prévia de 15 dias cumprida e sem contestação aberta na data do corte.";
    }
  }

  const jecRefCents = maxCents(valorRestCents, descInterrupcaoCents, inp.valor_contestado_cents);
  return {
    versao_parametros: cParams.meta.version,
    status,
    tipo_ocorrencia: inp.tipo_ocorrencia,
    suspensao_cobranca_valor_contestado: suspCobranca,
    devolucao_em_dobro: devolucaoDobro,
    valor_restituicao_estimado: fromCents(valorRestCents),
    multa_fidelidade_proporcional: fromCents(multaPropCents),
    desconto_interrupcao_estimado: fromCents(descInterrupcaoCents),
    efeito_cancelamento_imediato: efeitoImediato,
    prazo_cancelamento_dias_uteis: prazoCancDu,
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: anatelActionSteps(),
    juizado_especial: evaluateJecRouting(
      jecRefCents > 0n ? fromCents(jecRefCents) : null,
      salarioMinimoRaw,
      cParams.jec,
    ),
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_CONSUMIDOR,
  };
}

// ---------------------------------------------------------------------------
// 5. Planos de Saúde (ANS RN 566/2022, RN 623/2024 e STF ADI 7.265)
// ---------------------------------------------------------------------------

function getAnsMaxWaitDays(categoria, ans) {
  const map = {
    urgencia_emergencia: ans.urgencia_emergencia_dias_uteis,
    laboratorio_analises_clinicas: ans.laboratorio_analises_clinicas_dias_uteis,
    consulta_basica: ans.consulta_basica_dias_uteis,
    consulta_odontologica: ans.consulta_odontologica_dias_uteis,
    terapias_multidisciplinares: ans.terapias_multidisciplinares_dias_uteis,
    exames_diagnostico_terapia_ambulatorial:
      ans.exames_diagnostico_terapia_ambulatorial_dias_uteis,
    hospital_dia: ans.hospital_dia_dias_uteis,
    consulta_especialidade: ans.consulta_especialidade_dias_uteis,
    procedimento_alta_complexidade: ans.procedimento_alta_complexidade_dias_uteis,
    internacao_eletiva: ans.internacao_eletiva_dias_uteis,
  };
  return map[categoria];
}

function getRn623ResponseDays(categoria, ans) {
  if (categoria === "urgencia_emergencia") {
    return ans.rn623_resposta_urgencia_dias_uteis;
  }
  if (categoria === "procedimento_alta_complexidade" || categoria === "internacao_eletiva") {
    return ans.rn623_resposta_alta_complexidade_internacao_dias_uteis;
  }
  return ans.rn623_resposta_assistencial_geral_dias_uteis;
}

function ansActionSteps() {
  return [
    {
      ordem: 1,
      canal: "Operadora do Plano de Saúde (SAC / Digital)",
      acao:
        "Exigir número de protocolo no primeiro contato e resposta formal por escrito " +
        "com indicação contratual/DUT em caso de negativa (RN 623/2024).",
      documentos_sugeridos: [
        "Pedido/relatório médico detalhado",
        "Número de protocolo e prints do atendimento",
      ],
      url_oficial: null,
    },
    {
      ordem: 2,
      canal: "ANS - Disque ANS (0800 701 9656) / NIP",
      acao:
        "Registrar Notificação de Intermediação Preliminar (NIP) na ANS informando o " +
        "protocolo da operadora (ou falta de rede dentro do prazo máximo).",
      documentos_sugeridos: ["Protocolo da operadora", "Guia/pedido médico"],
      url_oficial: URL_ANS,
    },
    {
      ordem: 3,
      canal: "Procon / Defensoria Pública / Juizado Especial Cível",
      acao:
        "Em urgência, negativa abusiva ou extrapolação de prazo, requerer tutela de " +
        "urgência judicial ou reembolso integral (30 dias).",
      documentos_sugeridos: [
        "Negativa por escrito (ou protocolo sem resposta)",
        "Relatório clínico fundamentado",
      ],
      url_oficial: null,
    },
  ];
}

export function evaluateAnsPlanoSaude(
  consumidorBundle,
  socialBundle,
  rawInput = {},
  referenceDateIso = null,
) {
  assertZeroPii(rawInput);
  const { cParams, salarioMinimoRaw } = resolveBundles(
    consumidorBundle,
    socialBundle,
    referenceDateIso,
  );
  const ans = cParams.ans;
  const inp = {
    tipo_demanda: rawInput.tipo_demanda ?? "prazo_atendimento",
    categoria_atendimento: rawInput.categoria_atendimento ?? "consulta_especialidade",
    dias_uteis_espera: Number(rawInput.dias_uteis_espera ?? 0),
    dias_uteis_sem_resposta_operadora: Number(rawInput.dias_uteis_sem_resposta_operadora ?? 0),
    carencia_cumprida: boolDefault(rawInput.carencia_cumprida, true),
    plano_segmentacao_compativel: boolDefault(rawInput.plano_segmentacao_compativel, true),
    valor_procedimento_ou_reembolso_cents: toCents(
      rawInput.valor_procedimento_ou_reembolso ?? "0.00",
    ),
    prescricao_profissional_habilitado: boolDefault(
      rawInput.prescricao_profissional_habilitado,
      true,
    ),
    sem_negativa_expressa_ou_par_ans: boolDefault(
      rawInput.sem_negativa_expressa_ou_par_ans,
      true,
    ),
    sem_alternativa_adequada_no_rol: boolDefault(rawInput.sem_alternativa_adequada_no_rol, true),
    evidencia_cientifica_alto_nivel: boolDefault(rawInput.evidencia_cientifica_alto_nivel, true),
    registro_anvisa: boolDefault(rawInput.registro_anvisa, true),
    houve_pedido_previo_operadora: boolDefault(rawInput.houve_pedido_previo_operadora, true),
  };

  const maxWait = getAnsMaxWaitDays(inp.categoria_atendimento, ans);
  const rn623Resp = getRn623ResponseDays(inp.categoria_atendimento, ans);
  const waitExceeded =
    maxWait > 0
      ? inp.dias_uteis_espera > maxWait
      : inp.categoria_atendimento === "urgencia_emergencia" && inp.dias_uteis_espera > 0;
  const respExceeded =
    rn623Resp > 0
      ? inp.dias_uteis_sem_resposta_operadora > rn623Resp
      : inp.categoria_atendimento === "urgencia_emergencia" &&
        inp.dias_uteis_sem_resposta_operadora > 0;

  const adiChecks = [
    [
      inp.prescricao_profissional_habilitado,
      "Prescrição por médico ou odontólogo habilitado",
    ],
    [
      inp.sem_negativa_expressa_ou_par_ans,
      "Inexistência de negativa expressa da ANS ou PAR pendente",
    ],
    [
      inp.sem_alternativa_adequada_no_rol,
      "Ausência de alternativa terapêutica adequada no Rol da ANS",
    ],
    [
      inp.evidencia_cientifica_alto_nivel,
      "Eficácia e segurança apoiadas em evidência científica de alto nível",
    ],
    [inp.registro_anvisa, "Registro válido do medicamento/tecnologia na ANVISA"],
  ];
  const criteriosAtendidos = adiChecks.filter(([ok]) => ok).length;
  const criteriosPendentes = adiChecks.filter(([ok]) => !ok).map(([, label]) => label);

  const direitos = [];
  const ressalvas = [];
  const prazos = [
    {
      descricao: `Prazo máximo de garantia de atendimento (${inp.categoria_atendimento})`,
      prazo_quantidade: maxWait,
      unidade: "dias_uteis",
      data_limite: null,
      base_legal: "RN ANS nº 566/2022",
    },
    {
      descricao: "Prazo máximo para resposta conclusiva da operadora (RN 623/2024)",
      prazo_quantidade: rn623Resp,
      unidade: "dias_uteis",
      data_limite: null,
      base_legal: "RN ANS nº 623/2024",
    },
  ];
  const citacoes = [
    {
      norma: "Resoluções Normativas ANS nº 566/2022 e nº 623/2024",
      dispositivo: "Prazos máximos de atendimento (dias úteis) e justificativa de negativa",
      url_oficial: URL_ANS,
      resumo:
        "Define 0d (urgência), 3d (lab), 7d (consulta básica/odonto), 10d (terapias/" +
        "exames/hospital-dia), 14d (especialidades), 21d (alta complexidade/internação) " +
        "e resposta em até 5 ou 10 dias úteis.",
    },
    {
      norma: "Lei nº 9.656/1998 e Lei nº 14.454/2022",
      dispositivo: "Arts. 10, §§ 12 e 13, 12 e 35-C",
      url_oficial: URL_LEI_9656,
      resumo: "Cobertura assistencial obrigatória, urgência/emergência (24h) e rol mitigado.",
    },
  ];
  let status = "prazo_expirado_ou_nao_aplicavel";
  let resumo = "";

  if (!inp.plano_segmentacao_compativel) {
    ressalvas.push(
      "Segmentação contratada incompatível (ex.: plano exclusivamente ambulatorial sem " +
        "cobertura para internação eletiva) afasta a obrigatoriedade contratual, salvo " +
        "atendimento de emergência nas primeiras 12h.",
    );
    resumo = "Segmentação do plano incompatível com a categoria assistencial informada.";
  } else if (inp.categoria_atendimento !== "urgencia_emergencia" && !inp.carencia_cumprida) {
    ressalvas.push(
      "Carência contratual ainda não cumprida para atendimento eletivo (em urgência e " +
        "emergência a carência máxima legal é de 24 horas após contratação).",
    );
    resumo = "Carência contratual pendente para procedimento eletivo.";
  } else if (inp.tipo_demanda === "prazo_atendimento") {
    if (waitExceeded) {
      status = "direito_configurado";
      prazos.push({
        descricao: "Prazo máximo para reembolso integral em indisponibilidade de rede",
        prazo_quantidade: ans.reembolso_indisponibilidade_dias_corridos,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "RN ANS nº 566/2022",
      });
      direitos.push(
        `Prazo máximo da RN 566/2022 (${maxWait} dias úteis) excedido (${inp.dias_uteis_espera} dias úteis).`,
        "Operadora deve garantir atendimento em prestador não credenciado ou reembolsar " +
          `integralmente (inclusive transporte) em até ${ans.reembolso_indisponibilidade_dias_corridos} dias.`,
        "Em município sem prestador da rede, cabe atendimento em município limítrofe da área geográfica sem custo extra.",
      );
      resumo =
        `Prazo máximo ANS (${maxWait} dias úteis) excedido: direito à garantia ` +
        "imediata ou reembolso integral em 30 dias.";
    } else {
      status = "pendente_prazo_fornecedor";
      direitos.push(`Operadora dentro do limite da RN 566/2022 (${maxWait} dias úteis).`);
      resumo = `Espera atual (${inp.dias_uteis_espera} dias úteis) dentro do teto de ${maxWait} dias úteis.`;
    }
  } else if (inp.tipo_demanda === "negativa_cobertura_rol") {
    if (inp.prescricao_profissional_habilitado) {
      status = "direito_configurado";
      direitos.push(
        "Cobertura obrigatória pelo Rol da ANS (Lei nº 9.656/1998).",
        "Operadora deve entregar negativa por escrito apontando cláusula contratual " +
          "ou DUT (RN 623/2024) e responder à NIP na ANS.",
      );
      if (respExceeded) {
        direitos.push(
          `Resposta conclusiva extrapolou o limite de ${rn623Resp} dias úteis (RN 623).`,
        );
      }
      resumo =
        "Negativa de cobertura de item previsto no Rol ANS: direito à autorização e " +
        "tutela via NIP ANS ou JEC/Justiça.";
    } else {
      status = "elegivel_com_ressalvas";
      ressalvas.push("É indispensável prescrição de médico ou cirurgião-dentista.");
      resumo = "Exige prescrição de profissional habilitado para exigir cobertura.";
    }
  } else if (inp.tipo_demanda === "negativa_fora_do_rol") {
    citacoes.push({
      norma: "STF - Plenário",
      dispositivo: "ADI 7.265 (julgada em 18/09/2025)",
      url_oficial: URL_STF_ADI7265,
      resumo:
        "Fixou 5 requisitos cumulativos e necessidade de pedido prévio à operadora " +
        "para cobertura extra-rol nos termos da Lei nº 14.454/2022.",
    });
    if (criteriosAtendidos === 5 && inp.houve_pedido_previo_operadora) {
      status = "elegivel_com_ressalvas";
      direitos.push(
        "Preenchidos todos os 5 requisitos cumulativos da ADI 7.265/STF para cobertura " +
          "extra-rol (Lei nº 14.454/2022).",
        "Possibilidade de contestação via NIP ANS e ação judicial com consulta ao " +
          "NATJUS (a prescrição isolada não basta sem evidência científica).",
      );
      ressalvas.push(
        "Decisão judicial exige análise do ato de não incorporação e consulta ao NATJUS " +
          "ou apoio técnico equivalente (STF ADI 7.265).",
      );
      resumo =
        "Cobertura fora do Rol potencialmente devida (5/5 critérios da ADI 7.265/STF " +
        "preenchidos; sujeita a análise técnica/NATJUS).";
    } else if (criteriosAtendidos === 5 && !inp.houve_pedido_previo_operadora) {
      status = "pendente_prazo_fornecedor";
      direitos.push(
        "Os 5 requisitos materiais estão presentes, mas a ADI 7.265 exige pedido " +
          "administrativo prévio à operadora antes do ajuizamento.",
      );
      resumo = "Formalize primeiro o pedido prévio à operadora (exigência da ADI 7.265/STF).";
    } else {
      status = "prazo_expirado_ou_nao_aplicavel";
      ressalvas.push(
        "Pela ADI 7.265/STF (18/09/2025), os 5 requisitos da cobertura extra-rol são " +
          `cumulativos; faltam ${criteriosPendentes.length} requisito(s).`,
      );
      resumo =
        "Fora do Rol sem preencher todos os critérios cumulativos da ADI 7.265/STF " +
        `(${criteriosAtendidos}/5 atendidos).`;
    }
  } else {
    if (respExceeded || waitExceeded) {
      status = "direito_configurado";
      direitos.push(
        `Descumprimento dos prazos ANS (RN 623 resposta em ${rn623Resp}d úteis; RN 566 atendimento em ${maxWait}d úteis).`,
        "Registre NIP na ANS (canal prioritário de intermediação preliminar).",
      );
      ressalvas.push(
        "Para demandas estritamente não assistenciais, o prazo geral da RN 623 é de " +
          `${ans.rn623_resposta_nao_assistencial_dias_uteis} dias úteis; reembolso por ` +
          `falta de rede vence em ${ans.reembolso_indisponibilidade_dias_corridos}d corridos.`,
      );
      resumo =
        `Atraso configurado na operadora (resposta RN 623: ${rn623Resp}d úteis; atendimento RN 566: ${maxWait}d úteis).`;
    } else {
      status = "pendente_prazo_fornecedor";
      direitos.push(
        `Prazos regulamentares da operadora em curso (${rn623Resp}d úteis para resposta ` +
          `e ${maxWait}d úteis para atendimento).`,
      );
      resumo = "Demanda dentro dos prazos regulamentares da RN 623/2024 e RN 566/2022.";
    }
  }

  const jecRefStr =
    inp.valor_procedimento_ou_reembolso_cents > 0n
      ? fromCents(inp.valor_procedimento_ou_reembolso_cents)
      : null;

  return {
    versao_parametros: cParams.meta.version,
    status,
    tipo_demanda: inp.tipo_demanda,
    prazo_maximo_atendimento_dias_uteis: maxWait,
    prazo_resposta_rn623_dias_uteis: rn623Resp,
    prazo_atendimento_excedido: waitExceeded,
    prazo_resposta_excedido: respExceeded,
    criterios_adi7265_atendidos: criteriosAtendidos,
    criterios_adi7265_pendentes: criteriosPendentes,
    direitos_aplicaveis: direitos,
    prazos,
    citacoes,
    passos_acao: ansActionSteps(),
    juizado_especial: evaluateJecRouting(jecRefStr, salarioMinimoRaw, cParams.jec),
    ressalvas,
    resumo,
    aviso_legal: AVISO_LEGAL_CONSUMIDOR,
  };
}
