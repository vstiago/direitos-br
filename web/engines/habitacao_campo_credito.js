// Motor de domínio modular (MCMV, Reforma Casa Brasil, PRONAF, PAA, Acredita & Move Brasil).

import {
  SCALE18,
  assertZeroPii,
  compareDecimal,
  divHalfUpBigInt,
  formatBrlFromCents,
  formatBrlStr,
  fromCents,
  fromScaled,
  loadParams,
  perCapitaCents,
  powScaled18,
  toCents,
  toScaled,
} from "./core.js";

export function evaluatePronaf(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params } = loadParams(bundle, referenceDateIso);
  const pr = params.pronaf;

  const possuiCaf = rawInput.possui_caf_ativo === undefined ? true : Boolean(rawInput.possui_caf_ativo);
  const rbafCents = toCents(rawInput.renda_bruta_anual_familiar ?? "0.00");
  const modulosRaw = String(rawInput.area_modulos_fiscais ?? "1.0");
  const maoFamiliar =
    rawInput.mao_de_obra_predominantemente_familiar === undefined
      ? true
      : Boolean(rawInput.mao_de_obra_predominantemente_familiar);
  const empPerm = Number(rawInput.empregados_permanentes ?? 0);
  const percRuralRaw = String(rawInput.percentual_renda_rural ?? "100.0");
  const prodAlimentos = Boolean(rawInput.producao_alimentos_cesta_basica_ou_organicos ?? false);
  const maqPequenas = Boolean(rawInput.aquisicao_maquinas_pequenas ?? false);
  const mulher = Boolean(rawInput.proponente_mulher ?? false);
  const idadeProp = rawInput.proponente_idade === undefined ? 35 : Number(rawInput.proponente_idade);
  const reformaAgraria = Boolean(rawInput.beneficiario_reforma_agraria_ou_credito_fundiario ?? false);
  const indigenaQuilombola = Boolean(rawInput.indigena_ou_quilombola ?? false);

  const limiteGeral = toCents(pr.limite_renda_bruta_anual_geral);
  const motivos = [];
  const pendencias = [];

  if (compareDecimal(modulosRaw, pr.max_modulos_fiscais) > 0) {
    motivos.push(
      `Área de ${modulosRaw} módulos fiscais excede o limite de ` +
        `${pr.max_modulos_fiscais} módulos fiscais (Lei nº 11.326/2006).`,
    );
  }
  if (!maoFamiliar) {
    motivos.push("Mão de obra precisa ser predominantemente da própria família.");
  }
  if (compareDecimal(percRuralRaw, pr.min_percentual_renda_rural) < 0) {
    motivos.push(
      `Percentual da renda familiar vinda do estabelecimento (${percRuralRaw}%) ` +
        `inferior ao mínimo de ${pr.min_percentual_renda_rural}%.`,
    );
  }
  if (rbafCents > limiteGeral) {
    motivos.push(
      `Renda Bruta Anual Familiar (${formatBrlFromCents(rbafCents)}) ` +
        `supera o teto do PRONAF (${formatBrlFromCents(limiteGeral)}).`,
    );
  }
  if (!possuiCaf) {
    pendencias.push(
      "CAF (Cadastro Nacional da Agricultura Familiar) ativo é obrigatório para contratar.",
    );
  }

  if (motivos.length > 0) {
    return {
      versao_parametros: params.meta.version,
      provisional: Boolean(params.meta.provisional),
      status: "ineligible",
      elegivel_enquadramento_geral: false,
      linhas_elegiveis: [],
      motivos_inelegibilidade: motivos,
      pendencias,
      base_legal: pr.legal_basis,
      resumo: `Não enquadrado nos critérios gerais do PRONAF: ${motivos.join(" ")}`,
      proximos_passos: [],
    };
  }

  const linhas = [];
  const limiteB = toCents(pr.pronaf_b_limite_renda_bruta_anual);
  if (rbafCents <= limiteB && empPerm === 0) {
    linhas.push({
      linha_id: "pronaf_b",
      nome: "PRONAF B (Microcrédito Rural)",
      elegivel: true,
      taxa_juros_anual: pr.pronaf_b_juros_anual,
      teto_financiamento: pr.pronaf_b_limite_familia,
      observacao:
        `RBAF <= ${formatBrlFromCents(limiteB)} sem empregados permanentes; ` +
        `juros de ${pr.pronaf_b_juros_anual}% a.a. e bônus de adimplência.`,
    });
  }

  if (reformaAgraria || indigenaQuilombola) {
    linhas.push({
      linha_id: "pronaf_a_ac",
      nome: "PRONAF A / A-C",
      elegivel: true,
      taxa_juros_anual: "0.50",
      teto_financiamento: null,
      observacao: "Linha estruturante para assentados PNRA/PNCF/PCRF, indígenas e quilombolas.",
    });
  }

  if (prodAlimentos) {
    linhas.push({
      linha_id: "pronaf_custeio_alimentos",
      nome: "PRONAF Custeio — Alimentos da Cesta Básica / Orgânicos",
      elegivel: true,
      taxa_juros_anual: pr.pronaf_custeio_alimentos_juros_anual,
      teto_financiamento: pr.pronaf_custeio_alimentos_limite,
      observacao:
        `Taxa reduzida de ${pr.pronaf_custeio_alimentos_juros_anual}% a.a. para arroz, ` +
        "feijão, mandioca, hortaliças, leite, orgânicos e sociobiodiversidade.",
    });
  } else {
    linhas.push({
      linha_id: "pronaf_custeio_geral",
      nome: "PRONAF Custeio Geral",
      elegivel: true,
      taxa_juros_anual: pr.pronaf_custeio_geral_juros_anual,
      teto_financiamento: pr.pronaf_custeio_alimentos_limite,
      observacao: `Custeio agrícola/pecuário com taxa de ${pr.pronaf_custeio_geral_juros_anual}% a.a.`,
    });
  }

  const taxaMais = maqPequenas
    ? pr.pronaf_mais_alimentos_maquinas_pequenas_juros_anual
    : pr.pronaf_mais_alimentos_geral_juros_anual;
  linhas.push({
    linha_id: "pronaf_mais_alimentos",
    nome: "PRONAF Mais Alimentos (Investimento)",
    elegivel: true,
    taxa_juros_anual: taxaMais,
    teto_financiamento: null,
    observacao:
      `Taxa de ${taxaMais}% a.a.` +
      (maqPequenas
        ? " (reduzida para máquinas/implementos de pequeno porte)."
        : " para modernização, irrigação e infraestrutura."),
  });

  if (idadeProp >= pr.pronaf_jovem_idade_min && idadeProp <= pr.pronaf_jovem_idade_max) {
    linhas.push({
      linha_id: "pronaf_jovem",
      nome: "PRONAF Jovem",
      elegivel: true,
      taxa_juros_anual: pr.pronaf_jovem_juros_anual,
      teto_financiamento: pr.pronaf_jovem_limite,
      observacao:
        `Jovem rural (${pr.pronaf_jovem_idade_min}-${pr.pronaf_jovem_idade_max} anos): ` +
        `juros de ${pr.pronaf_jovem_juros_anual}% a.a. até ${formatBrlStr(pr.pronaf_jovem_limite)}.`,
    });
  }

  if (mulher) {
    linhas.push({
      linha_id: "pronaf_mulher",
      nome: "PRONAF Mulher",
      elegivel: true,
      taxa_juros_anual: pr.pronaf_custeio_alimentos_juros_anual,
      teto_financiamento: null,
      observacao: "Linha específica para investimento/autonomia econômica de agricultoras.",
    });
  }

  const status = possuiCaf ? "eligible" : "eligible_pending_documentation";
  const passos = [
    "Procurar instituição financeira credenciada (Banco do Brasil, BNB, BASA, Caixa ou " +
      "cooperativa de crédito rural) com CAF ativo e projeto técnico/proposta.",
  ];
  if (!possuiCaf) {
    passos.unshift(
      "Emitir o CAF gratuitamente via entidade emissora (EMATER/sindicato/INCRA) no portal MDA.",
    );
  }

  return {
    versao_parametros: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    status,
    elegivel_enquadramento_geral: true,
    linhas_elegiveis: linhas,
    motivos_inelegibilidade: [],
    pendencias,
    base_legal: pr.legal_basis,
    resumo:
      `Enquadramento geral PRONAF atendido (${linhas.length} linha(s) compatível(is): ` +
      `${linhas.map((l) => l.nome).join(", ")}).`,
    proximos_passos: passos,
  };
}

// ---------------------------------------------------------------------------
// 7. Minha Casa, Minha Vida (MCMV 2026/2027) — Aritmética inteira 10^18
// ---------------------------------------------------------------------------

function simulateMcmvInstallments(principalCents, annualRateStr, prazoMeses) {
  if (principalCents <= 0n) {
    return { sacCents: 0n, priceCents: 0n };
  }
  const n = BigInt(prazoMeses);
  const taxaMilli = toScaled(annualRateStr, 3);
  const iScaled = (taxaMilli * SCALE18) / 1_200_000n;

  if (iScaled === 0n) {
    const uniform = (principalCents + n / 2n) / n;
    return { sacCents: uniform, priceCents: uniform };
  }

  const sacNum = principalCents * (SCALE18 + n * iScaled);
  const sacDen = n * SCALE18;
  const sacCents = (sacNum + sacDen / 2n) / sacDen;

  const factorScaled = powScaled18(SCALE18 + iScaled, prazoMeses);
  const priceNum = principalCents * iScaled * factorScaled;
  const priceDen = (factorScaled - SCALE18) * SCALE18;
  const priceCents = (priceNum + priceDen / 2n) / priceDen;

  return { sacCents, priceCents };
}

function midpointRateStr(taxaMinStr, taxaMaxStr) {
  const sumCents = toCents(taxaMinStr) + toCents(taxaMaxStr);
  if (sumCents % 2n === 0n) {
    return fromCents(sumCents / 2n);
  }
  return fromScaled((sumCents * 10n) / 2n, 3);
}

export function evaluateMcmv(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params } = loadParams(bundle, referenceDateIso);
  const m = params.mcmv;

  const area = rawInput.area === "rural" ? "rural" : "urbana";
  const regiaoRaw = String(rawInput.regiao ?? "sudeste");
  const validRegions = new Set(["norte", "nordeste", "centro_oeste", "sudeste", "sul"]);
  const regiao = validRegions.has(regiaoRaw) ? regiaoRaw : "sudeste";

  const exclMensalCents = toCents(rawInput.valor_beneficios_excluidos_mensal ?? "0.00");
  const imovelCents = toCents(rawInput.valor_imovel ?? "220000.00");
  const entradaCents = toCents(rawInput.valor_entrada_e_fgts ?? "20000.00");
  const prazoMeses = Math.trunc(Number(rawInput.prazo_meses ?? 360));
  if (imovelCents <= 0n) {
    throw new Error("Valor do imóvel deve ser positivo.");
  }
  if (exclMensalCents < 0n || entradaCents < 0n) {
    throw new Error("Valores monetários de benefícios excluídos e entrada não podem ser negativos.");
  }
  if (!Number.isInteger(prazoMeses) || prazoMeses < 12 || prazoMeses > 420) {
    throw new Error("Prazo em meses deve ficar entre 12 e 420.");
  }

  const possuiBfBpc = Boolean(rawInput.possui_bolsa_familia_ou_bpc ?? false);
  const cotista = Boolean(rawInput.cotista_fgts_36_meses ?? false);
  const primeiroImovel = Boolean(rawInput.primeiro_imovel ?? true);

  let rendaMensalCents;
  let rendaAnualCents;

  if (area === "urbana") {
    const brutaMensalCents = toCents(rawInput.renda_familiar_bruta_mensal ?? "0.00");
    if (brutaMensalCents < 0n) {
      throw new Error("Renda familiar bruta mensal não pode ser negativa.");
    }
    const diff = brutaMensalCents - exclMensalCents;
    rendaMensalCents = diff > 0n ? diff : 0n;
    rendaAnualCents = rendaMensalCents * 12n;
  } else {
    let brutaAnualCents;
    if (
      rawInput.renda_familiar_bruta_anual !== null &&
      rawInput.renda_familiar_bruta_anual !== undefined &&
      rawInput.renda_familiar_bruta_anual !== ""
    ) {
      brutaAnualCents = toCents(rawInput.renda_familiar_bruta_anual);
    } else {
      brutaAnualCents = toCents(rawInput.renda_familiar_bruta_mensal ?? "0.00") * 12n;
    }
    if (brutaAnualCents < 0n) {
      throw new Error("Renda familiar bruta anual não pode ser negativa.");
    }
    const diffAnual = brutaAnualCents - exclMensalCents * 12n;
    rendaAnualCents = diffAnual > 0n ? diffAnual : 0n;
    rendaMensalCents = perCapitaCents(rendaAnualCents, 12);
  }

  let faixa;
  let faixaDesc;
  if (area === "urbana") {
    if (rendaMensalCents <= toCents(m.urbano_faixa_1_limite)) {
      faixa = "faixa_1";
      faixaDesc = `Faixa 1 Urbana (até ${formatBrlStr(m.urbano_faixa_1_limite)}/mês)`;
    } else if (rendaMensalCents <= toCents(m.urbano_faixa_2_limite)) {
      faixa = "faixa_2";
      faixaDesc = `Faixa 2 Urbana (até ${formatBrlStr(m.urbano_faixa_2_limite)}/mês)`;
    } else if (rendaMensalCents <= toCents(m.urbano_faixa_3_limite)) {
      faixa = "faixa_3";
      faixaDesc = `Faixa 3 Urbana (até ${formatBrlStr(m.urbano_faixa_3_limite)}/mês)`;
    } else if (rendaMensalCents <= toCents(m.urbano_faixa_4_limite)) {
      faixa = "faixa_4";
      faixaDesc = `Faixa 4 Urbana — Classe Média (até ${formatBrlStr(m.urbano_faixa_4_limite)}/mês)`;
    } else {
      faixa = "fora_das_faixas";
      faixaDesc = `Acima do teto urbano do MCMV (${formatBrlStr(m.urbano_faixa_4_limite)}/mês)`;
    }
  } else {
    if (rendaAnualCents <= toCents(m.rural_faixa_1_limite_anual)) {
      faixa = "rural_1";
      faixaDesc = `Faixa Rural 1 (até ${formatBrlStr(m.rural_faixa_1_limite_anual)}/ano)`;
    } else if (rendaAnualCents <= toCents(m.rural_faixa_2_limite_anual)) {
      faixa = "rural_2";
      faixaDesc = `Faixa Rural 2 (até ${formatBrlStr(m.rural_faixa_2_limite_anual)}/ano)`;
    } else if (rendaAnualCents <= toCents(m.rural_faixa_3_limite_anual)) {
      faixa = "rural_3";
      faixaDesc = `Faixa Rural 3 (até ${formatBrlStr(m.rural_faixa_3_limite_anual)}/ano)`;
    } else {
      faixa = "fora_das_faixas";
      faixaDesc = `Acima do teto rural do MCMV (${formatBrlStr(m.rural_faixa_3_limite_anual)}/ano)`;
    }
  }

  const isNoNe = regiao === "norte" || regiao === "nordeste";
  const subsidioRegiaoStr =
    regiao === "norte" ? m.subsidio_teto_norte : m.subsidio_teto_demais_regioes;

  let tetoMin = null;
  let tetoMax = null;
  let taxaMin = null;
  let taxaMax = null;
  let subsidioMax = "0.00";
  let isencaoBfBpc = false;

  if (faixa === "faixa_1" || faixa === "rural_1") {
    tetoMin = m.teto_imovel_f1_f2_min;
    tetoMax = m.teto_imovel_f1_f2_max;
    subsidioMax = subsidioRegiaoStr;
    if (isNoNe) {
      taxaMin = cotista ? m.juros_f1_no_ne_cotista : m.juros_f1_no_ne_nao_cotista;
    } else {
      taxaMin = cotista ? m.juros_f1_demais_cotista : m.juros_f1_demais_nao_cotista;
    }
    taxaMax = taxaMin;
    isencaoBfBpc = possuiBfBpc && primeiroImovel;
  } else if (faixa === "faixa_2" || faixa === "rural_2") {
    tetoMin = m.teto_imovel_f1_f2_min;
    tetoMax = m.teto_imovel_f1_f2_max;
    subsidioMax = subsidioRegiaoStr;
    const baseMin = isNoNe ? m.juros_f2_no_ne_cotista_min : m.juros_f2_demais_cotista_min;
    const baseMax = isNoNe ? m.juros_f2_no_ne_cotista_max : m.juros_f2_demais_cotista_max;
    const addCents = cotista ? 0n : toCents(m.adicional_nao_cotista);
    taxaMin = fromCents(toCents(baseMin) + addCents);
    taxaMax = fromCents(toCents(baseMax) + addCents);
  } else if (faixa === "faixa_3" || faixa === "rural_3") {
    tetoMin = m.teto_imovel_f3;
    tetoMax = m.teto_imovel_f3;
    taxaMin = cotista ? m.juros_f3_cotista : m.juros_f3_nao_cotista;
    taxaMax = taxaMin;
  } else if (faixa === "faixa_4") {
    tetoMin = m.teto_imovel_f4;
    tetoMax = m.teto_imovel_f4;
    taxaMin = m.juros_f4_padrao;
    taxaMax = m.juros_f4_padrao;
  }

  const finBaseCents = imovelCents > entradaCents ? imovelCents - entradaCents : 0n;
  const parcelaMax30Cents = divHalfUpBigInt(
    rendaMensalCents * toCents(m.comprometimento_max_renda_percentual),
    10_000n,
  );

  const enquadradoRenda = faixa !== "fora_das_faixas";
  const imovelDentroTeto = tetoMax !== null && imovelCents <= toCents(tetoMax);

  const motivos = [];
  if (!primeiroImovel) {
    motivos.push(
      "O MCMV exige que o comprador não possua imóvel residencial nem financiamento habitacional ativo.",
    );
  }
  if (!enquadradoRenda) {
    if (area === "urbana") {
      motivos.push(
        `Renda considerada (${formatBrlFromCents(rendaMensalCents)}/mês) supera o teto da Faixa 4 (${formatBrlStr(m.urbano_faixa_4_limite)}/mês).`,
      );
    } else {
      motivos.push(
        `Renda considerada (${formatBrlFromCents(rendaAnualCents)}/ano) supera o teto Rural 3 (${formatBrlStr(m.rural_faixa_3_limite_anual)}/ano).`,
      );
    }
  }
  if (enquadradoRenda && tetoMax !== null && !imovelDentroTeto) {
    motivos.push(
      `Valor do imóvel (${formatBrlFromCents(imovelCents)}) excede o teto máximo da ${faixaDesc} (${formatBrlStr(tetoMax)}).`,
    );
  }

  const taxaSim = taxaMin !== null && taxaMax !== null ? midpointRateStr(taxaMin, taxaMax) : null;

  const alertas = [];
  if (exclMensalCents > 0n) {
    alertas.push(
      `Excluídos ${formatBrlFromCents(exclMensalCents)}/mês de benefícios (Bolsa Família/BPC/Seguro-Desemprego/Auxílio-Doença), conforme Lei nº 14.620/2023.`,
    );
  }

  const eligible = primeiroImovel && enquadradoRenda && imovelDentroTeto;
  let sacPrimeira = null;
  let priceParcela = null;
  let cabe30 = null;

  if (eligible && taxaSim !== null) {
    if (isencaoBfBpc) {
      sacPrimeira = "0.00";
      priceParcela = "0.00";
      cabe30 = true;
      alertas.push(
        "Beneficiários de Bolsa Família ou BPC têm 100% de isenção das parcelas nas linhas subsidiadas da Faixa 1 (FAR, FDS ou MCMV Rural).",
      );
    } else {
      const sim = simulateMcmvInstallments(finBaseCents, taxaSim, prazoMeses);
      sacPrimeira = fromCents(sim.sacCents);
      priceParcela = fromCents(sim.priceCents);
      cabe30 = sim.priceCents <= parcelaMax30Cents;
      if (!cabe30) {
        alertas.push(
          `Parcela Price estimada (${formatBrlFromCents(sim.priceCents)}) supera o limite de 30% da renda (${formatBrlFromCents(parcelaMax30Cents)}/mês); aumente a entrada/FGTS ou o prazo.`,
        );
      }
    }

    const maxFin80Cents = divHalfUpBigInt(
      imovelCents * toCents(m.percentual_financiamento_tipico_max),
      10_000n,
    );
    if (!isencaoBfBpc && finBaseCents > maxFin80Cents) {
      alertas.push(
        `Financiamento base (${formatBrlFromCents(finBaseCents)}) supera 80% do imóvel (${formatBrlFromCents(maxFin80Cents)}); a análise da Caixa pode exigir entrada, FGTS ou subsídio maior.`,
      );
    }

    if (tetoMin !== null && tetoMax !== null && imovelCents > toCents(tetoMin) && imovelCents <= toCents(tetoMax)) {
      alertas.push(
        `Imóvel entre ${formatBrlStr(tetoMin)} e ${formatBrlStr(tetoMax)}: enquadramento sujeito ao porte populacional do município/região metropolitana.`,
      );
    }
  }

  let status;
  let resumo;
  if (eligible) {
    status = "eligible";
    if (isencaoBfBpc) {
      resumo =
        `Enquadrado na ${faixaDesc} com isenção total de parcelas na modalidade subsidiada ` +
        `(Bolsa Família/BPC) ou financiamento FGTS de até ${taxaSim}% a.a.`;
    } else {
      const taxaStr = taxaMin === taxaMax ? `${taxaMin}% a.a.` : `${taxaMin}% a ${taxaMax}% a.a.`;
      const priceStr = priceParcela !== null ? formatBrlStr(priceParcela) : "-";
      resumo =
        `Enquadrado na ${faixaDesc}. Juros nominais estimados: ${taxaStr} ` +
        `(simulação em ${taxaSim}% a.a.); parcela Price estimada: ${priceStr}/mês em ${prazoMeses}x.`;
    }
  } else {
    status = "ineligible";
    resumo = `Não elegível ao MCMV pelos critérios atuais: ${motivos.join(" ")}`;
  }

  const proximosPassos = eligible
    ? [
        "Para Faixa 1 subsidiada (FAR/FDS/Rural), realizar inscrição na prefeitura local, CRAS ou entidade organizadora.",
        "Para financiamento via FGTS (Faixas 1 a 4), reunir comprovante de renda, extrato de FGTS e simular oficialmente em um correspondente Caixa.",
      ]
    : [
        "Revisar o valor do imóvel pretendido ou aguardar atualização de renda/faixas habitacionais locais.",
      ];

  return {
    versao_parametros: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    status,
    area,
    regiao,
    faixa,
    faixa_descricao: faixaDesc,
    renda_considerada_mensal: fromCents(rendaMensalCents),
    renda_considerada_anual: fromCents(rendaAnualCents),
    valor_beneficios_excluidos_mensal: fromCents(exclMensalCents),
    imovel_dentro_teto: imovelDentroTeto,
    teto_imovel_min: tetoMin,
    teto_imovel_max: tetoMax,
    subsidio_maximo_regiao: fromCents(toCents(subsidioMax)),
    isencao_parcelas_faixa_1_subsidiada: isencaoBfBpc,
    taxa_juros_anual_min: taxaMin,
    taxa_juros_anual_max: taxaMax,
    taxa_juros_anual_simulacao: taxaSim,
    valor_imovel: fromCents(imovelCents),
    valor_entrada_e_fgts: fromCents(entradaCents),
    valor_financiado_base: fromCents(finBaseCents),
    prazo_meses: prazoMeses,
    primeira_parcela_sac: sacPrimeira,
    parcela_price: priceParcela,
    parcela_maxima_renda_30: fromCents(parcelaMax30Cents),
    cabe_na_renda_30: cabe30,
    alertas,
    motivos_inelegibilidade: motivos,
    base_legal: m.legal_basis,
    resumo,
    proximos_passos: proximosPassos,
  };
}

// ---------------------------------------------------------------------------
// 7. Salário Líquido CLT, INSS Progressivo e IRRF 2026 (Lei nº 15.270/2025)
// ---------------------------------------------------------------------------

const PAA_MODALIDADE_LABELS = {
  compra_doacao_simultanea: "Compra com Doação Simultânea (CDS)",
  compra_direta: "Compra Direta da Agricultura Familiar (CDAF)",
  formacao_estoques: "Apoio à Formação de Estoques",
  paa_leite: "PAA-Leite (Incentivo à Produção e Consumo de Leite)",
  compra_institucional: "Compra Institucional",
};

export function evaluatePaa(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const effectiveRef =
    referenceDateIso && String(referenceDateIso).trim()
      ? String(referenceDateIso).trim()
      : rawInput.reference_date || null;
  const { params, refDate } = loadParams(bundle, effectiveRef);
  const p = params.paa;

  const modalidade = rawInput.modalidade ?? "compra_doacao_simultanea";
  const perfilFornecedor = rawInput.perfil_fornecedor ?? "unidade_familiar";
  const possuiCaf = rawInput.possui_caf_ativo ?? true;
  const possuiDap = Boolean(rawInput.possui_dap_ativa ?? false);
  const lei11326 = rawInput.agricultor_familiar_lei_11326 ?? true;
  const duplaCds = Boolean(rawInput.participacao_dupla_cds ?? false);
  const emergencial = Boolean(rawInput.situacao_emergencial_ou_especial ?? false);
  const primeiraOp = Boolean(rawInput.primeira_operacao_estoques ?? false);
  const numOrgaos = Math.max(1, Math.min(50, Number(rawInput.numero_orgaos_compradores ?? 1)));
  const vendidoCents = toCents(rawInput.valor_ja_vendido_ano ?? "0.00");
  if (vendidoCents < 0n) {
    throw new Error("Valor já vendido no ano não pode ser negativo.");
  }
  const organico = Boolean(rawInput.producao_organica_ou_agroecologica ?? false);
  const mulher = Boolean(rawInput.mulher_agricultora ?? false);
  const jovem = Boolean(rawInput.jovem_rural_18_29 ?? false);
  const indigenaTrad = Boolean(rawInput.povo_indigena_ou_comunidade_tradicional ?? false);
  const assentado = Boolean(rawInput.assentado_reforma_agraria ?? false);
  const cadunico = Boolean(rawInput.cadunico_ativo ?? false);
  const cozinhaSol = Boolean(rawInput.fornecimento_cozinha_solidaria ?? false);

  const motivos = [];
  const pendencias = [];
  const alerts = [];
  const prioridades = [];

  if (mulher) {
    prioridades.push(
      `Prioridade de gênero e reserva mínima de ${p.percentual_minimo_mulheres_pct}% ` +
        "de participação feminina no conjunto do PAA (art. 8º, parágrafo único).",
    );
  }
  if (jovem) {
    prioridades.push("Critério de pontuação/desempate para juventude rural (18 a 29 anos).");
  }
  if (indigenaTrad) {
    prioridades.push(
      "Critério prioritário para povos indígenas, quilombolas e povos e comunidades tradicionais.",
    );
  }
  if (assentado) {
    prioridades.push("Pontuação prioritária para assentados(as) da reforma agrária.");
  }
  if (cadunico) {
    prioridades.push("Público prioritário inscrito no Cadastro Único (CadÚnico).");
  }
  if (organico) {
    prioridades.push(
      `Produção orgânica/agroecológica permite preço de referência até ${p.acrescimo_max_organicos_pct}% ` +
        "superior ao convencional.",
    );
  }
  if (cozinhaSol) {
    prioridades.push(
      "Fornecimento a Cozinhas Solidárias conta com critérios diferenciados do GGPAA " +
        "(Decreto nº 13.099/2026).",
    );
  }

  const acrescimoOrgCents = organico ? toCents(p.acrescimo_max_organicos_pct) : 0n;

  if (!lei11326) {
    motivos.push(
      "É necessário enquadramento como agricultor(a) familiar, empreendedor(a) familiar rural, " +
        "agricultor(a) urbano/periurbano habilitado(a) ou beneficiário(a) do art. 3º da Lei nº 11.326/2006.",
    );
    return {
      parameter_version: params.meta.version,
      provisional: Boolean(params.meta.provisional),
      reference_date: refDate,
      status: "ineligible",
      elegivel: false,
      modalidade,
      perfil_fornecedor: perfilFornecedor,
      limite_anual_base: "0.00",
      limite_anual_aplicavel: "0.00",
      saldo_disponivel_ano: "0.00",
      excedeu_limite: false,
      acrescimo_organico_max_pct: fromCents(acrescimoOrgCents),
      prioridades_selecao: prioridades,
      motivos,
      pendencias,
      alerts,
      proximos_passos: [
        "Verificar os critérios de enquadramento da Lei nº 11.326/2006 junto à extensão rural ou sindicato para emissão do CAF.",
      ],
      audit_trail: [
        `Modalidade=${modalidade}, perfil=${perfilFornecedor}: enquadramento na Lei 11.326/2006 não atendido.`,
      ],
      legal_basis: p.legal_basis,
    };
  }

  let limiteBaseCents;
  let limiteAplicavelCents;

  if (perfilFornecedor === "unidade_familiar") {
    if (modalidade === "compra_doacao_simultanea") {
      limiteBaseCents = toCents(p.limite_familia_cds);
      const canalCents = emergencial
        ? toCents(p.limite_familia_emergencial_cds_cd)
        : toCents(p.limite_familia_cds);
      limiteAplicavelCents = duplaCds ? canalCents * 2n : canalCents;
      if (duplaCds) {
        alerts.push(
          "Na CDS, a participação individual e via organização fornecedora possui limites independentes (art. 6º, § 4º do Decreto nº 11.802/2023).",
        );
      }
    } else if (modalidade === "compra_direta") {
      limiteBaseCents = toCents(p.limite_familia_compra_direta);
      limiteAplicavelCents = emergencial
        ? toCents(p.limite_familia_emergencial_cds_cd)
        : limiteBaseCents;
    } else if (modalidade === "formacao_estoques") {
      limiteBaseCents = toCents(p.limite_familia_formacao_estoques);
      limiteAplicavelCents = limiteBaseCents;
      alerts.push(
        "A modalidade Apoio à Formação de Estoques exige intermediação de cooperativa ou associação formal (organização fornecedora), respeitado o teto por unidade familiar participante.",
      );
    } else if (modalidade === "paa_leite") {
      limiteBaseCents = toCents(p.limite_familia_paa_leite);
      limiteAplicavelCents = limiteBaseCents;
      alerts.push(
        "O PAA-Leite opera via termo de adesão estadual com laticínios cadastrados, com foco prioritário no Semiárido/Nordeste e Norte de MG.",
      );
    } else {
      limiteBaseCents = toCents(p.limite_familia_compra_institucional);
      limiteAplicavelCents = limiteBaseCents * BigInt(numOrgaos);
      alerts.push(
        `Compra Institucional: teto de ${formatBrlFromCents(limiteBaseCents)}/ano é contado por órgão comprador; órgãos federais devem destinar ao menos ${p.percentual_minimo_compra_institucional_federal_pct}% do orçamento alimentar para agricultura familiar (art. 4º).`,
      );
    }
  } else {
    if (modalidade === "compra_doacao_simultanea") {
      limiteBaseCents = toCents(p.limite_org_cds);
      limiteAplicavelCents = emergencial
        ? toCents(p.limite_org_emergencial_cds_cd)
        : limiteBaseCents;
    } else if (modalidade === "compra_direta") {
      limiteBaseCents = toCents(p.limite_org_compra_direta);
      limiteAplicavelCents = emergencial
        ? toCents(p.limite_org_emergencial_cds_cd)
        : limiteBaseCents;
    } else if (modalidade === "formacao_estoques") {
      limiteBaseCents = toCents(p.limite_org_formacao_estoques);
      limiteAplicavelCents = primeiraOp
        ? toCents(p.limite_org_formacao_estoques_primeira_op)
        : limiteBaseCents;
      if (primeiraOp) {
        alerts.push(
          `Na primeira operação de Formação de Estoques, o teto da organização é limitado a ${formatBrlFromCents(toCents(p.limite_org_formacao_estoques_primeira_op))} (art. 6º, § 1º), sem acumulação simultânea na modalidade.`,
        );
      }
    } else if (modalidade === "paa_leite") {
      limiteBaseCents = toCents(p.limite_familia_paa_leite);
      limiteAplicavelCents = limiteBaseCents;
      alerts.push(
        `No PAA-Leite, o Decreto nº 11.802/2023 fixa o limite anual por unidade familiar fornecedora (${formatBrlFromCents(limiteBaseCents)}), vinculado ao cadastramento prévio do laticínio/cooperativa no termo de adesão estadual.`,
      );
    } else {
      limiteBaseCents = toCents(p.limite_org_compra_institucional);
      limiteAplicavelCents = limiteBaseCents * BigInt(numOrgaos);
      alerts.push(
        `Órgãos federais devem destinar no mínimo ${p.percentual_minimo_compra_institucional_federal_pct}% das compras de alimentos à agricultura familiar com chamada pública (art. 4º).`,
      );
    }
  }

  const dispensaCpfColetiva = perfilFornecedor === "organizacao_fornecedora" && indigenaTrad;
  if (dispensaCpfColetiva) {
    alerts.push(
      "Organizações de povos indígenas e povos/comunidades tradicionais podem operar coletivamente com dispensa de identificação individual por CPF e teto proporcional ao número de famílias participantes (art. 2º § 2º e art. 6º § 5º).",
    );
  }

  const diffCents = limiteAplicavelCents - vendidoCents;
  const saldoCents = diffCents > 0n ? diffCents : 0n;
  const excedeu = vendidoCents >= limiteAplicavelCents;

  if (excedeu) {
    alerts.push(
      `O valor já comercializado no ano (${formatBrlFromCents(vendidoCents)}) atingiu ou superou o limite de ${formatBrlFromCents(limiteAplicavelCents)} nesta modalidade. Os limites das demais modalidades do PAA são independentes entre si (art. 6º, § 3º).`,
    );
  }

  if (
    emergencial &&
    (modalidade === "compra_doacao_simultanea" || modalidade === "compra_direta")
  ) {
    alerts.push(
      "Teto ampliado/emergencial (até R$ 30 mil por família / R$ 6 milhões por organização) depende de ato específico e justificado do GGPAA (art. 6º, § 6º, III-IV).",
    );
  }

  alerts.push(
    "Os tetos são apurados no ano-calendário (1º de janeiro a 31 de dezembro) e são independentes entre modalidades diferentes (art. 6º, §§ 3º e 7º).",
  );

  let status;
  let elegivel;
  let proximosPassos;
  if (!possuiCaf && !possuiDap && !dispensaCpfColetiva) {
    status = "eligible_pending_documentation";
    elegivel = false;
    pendencias.push(
      "É obrigatório apresentar CAF ativo (ou DAP vigente) para celebrar a venda ao PAA.",
    );
    proximosPassos = [
      "Solicitar ou atualizar o CAF na Emater, sindicato rural ou entidade do MDA.",
      "Acompanhar chamadas públicas da Conab, prefeituras (SISAN) ou órgãos compradores.",
    ];
  } else {
    status = "eligible";
    elegivel = true;
    const docMsg = dispensaCpfColetiva
      ? "participação coletiva indígena/tradicional"
      : possuiCaf
        ? "CAF ativo"
        : "DAP vigente";
    motivos.push(
      `Enquadrado(a) na modalidade ${PAA_MODALIDADE_LABELS[modalidade]} com ${docMsg} e limite anual aplicável de ${formatBrlFromCents(limiteAplicavelCents)}.`,
    );
    proximosPassos = [
      "Consultar editais/chamadas públicas vigentes no Portal da Conab, prefeitura (SISAN) ou Portal de Compras da Agricultura Familiar.",
      "Guardar notas fiscais e termos de recebimento/aceitabilidade após cada entrega.",
    ];
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    elegivel,
    modalidade,
    perfil_fornecedor: perfilFornecedor,
    limite_anual_base: fromCents(limiteBaseCents),
    limite_anual_aplicavel: fromCents(limiteAplicavelCents),
    saldo_disponivel_ano: fromCents(saldoCents),
    excedeu_limite: excedeu,
    acrescimo_organico_max_pct: fromCents(acrescimoOrgCents),
    prioridades_selecao: prioridades,
    motivos,
    pendencias,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: [
      `Modalidade=${modalidade}, perfil=${perfilFornecedor}, limite_base=${formatBrlFromCents(limiteBaseCents)}, ` +
        `limite_aplicavel=${formatBrlFromCents(limiteAplicavelCents)}, vendido_ano=${formatBrlFromCents(vendidoCents)}, ` +
        `saldo=${formatBrlFromCents(saldoCents)}, org_acrescimo=${fromCents(acrescimoOrgCents)}%.`,
    ],
    legal_basis: p.legal_basis,
  };
}

const ACREDITA_AVISO_BANCARIO =
  "A elegibilidade às diretrizes da Lei nº 14.995/2024 e à cobertura garantidora do FGO não " +
  "substitui a análise cadastral e de risco da instituição financeira parceira, que define " +
  "aprovação final, taxa efetiva, carência e prazo.";

export function evaluateAcredita(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const effectiveRef =
    referenceDateIso && String(referenceDateIso).trim()
      ? String(referenceDateIso).trim()
      : rawInput.reference_date || null;
  const { params, refDate } = loadParams(bundle, effectiveRef);
  const a = params.acredita;

  const perfil = rawInput.perfil_empreendedor ?? "mei";
  const idade = Number(rawInput.idade ?? 32);
  const cadunicoAtivo = Boolean(rawInput.cadunico_ativo ?? false);
  const cadunicoAtualizado = rawInput.cadunico_atualizado_24m ?? true;
  const bolsaFamilia = Boolean(rawInput.beneficiario_bolsa_familia ?? false);
  const faturamentoCents = toCents(rawInput.faturamento_bruto_anual_anterior ?? "0.00");
  if (faturamentoCents < 0n) {
    throw new Error("Faturamento anual anterior não pode ser negativo.");
  }
  const mulherLider = Boolean(rawInput.empresa_liderada_por_mulher ?? false);
  const mulherEmp = Boolean(rawInput.mulher_empreendedora ?? false);
  const ruralTrad = Boolean(rawInput.agricultor_familiar_ou_tradicional ?? false);
  const pcd = Boolean(rawInput.pessoa_com_deficiencia ?? false);
  const cnpjRegular = rawInput.cnpj_regular_e_declaracao_entregue ?? true;
  const rawSelic = rawInput.taxa_selic_referencia_aa_pct;
  const selicCents =
    rawSelic !== undefined && rawSelic !== null && String(rawSelic).trim() !== ""
      ? toCents(rawSelic)
      : null;

  const ppMotivos = [];
  const pcMotivos = [];
  const alerts = [];
  const prioridades = [];
  const proximosPassos = [];

  if (mulherLider || mulherEmp) {
    prioridades.push(
      `Público prioritário: ao menos ${a.primeiro_passo_cota_mulheres_min_pct}% das operações do Primeiro Passo são destinadas a mulheres e o ProCred 360 eleva o teto de ${a.procred360_percentual_geral_pct}% para ${a.procred360_percentual_mulher_pct}% do faturamento anual.`,
    );
  }
  if (bolsaFamilia) {
    prioridades.push("Beneficiário(a) do Bolsa Família tem prioridade no Acredita.");
  }
  if (ruralTrad) {
    prioridades.push("Prioridade para agricultura familiar e povos tradicionais.");
  }
  if (pcd) {
    prioridades.push("Prioridade de inclusão produtiva para pessoa com deficiência (PcD).");
  }

  let ppStatus;
  let ppVminCents = 0n;
  let ppVmaxCents = 0n;
  const ppMinCfgCents = toCents(a.primeiro_passo_valor_min);
  const ppMaxCfgCents = toCents(a.primeiro_passo_valor_max);
  const idadeMin = Number(a.primeiro_passo_idade_min);
  const idadeMax = Number(a.primeiro_passo_idade_max);
  const idadeMinCred = Number(a.primeiro_passo_idade_min_credito);

  if (!cadunicoAtivo) {
    ppStatus = "ineligible";
    ppMotivos.push(
      "O Acredita no Primeiro Passo exige inscrição ativa no Cadastro Único (CadÚnico).",
    );
  } else if (perfil !== "informal_pf" && perfil !== "mei") {
    ppStatus = "ineligible";
    ppMotivos.push(
      "Microcrédito orientado do Primeiro Passo destina-se a inscritos no CadÚnico que empreendem na informalidade ou como MEI.",
    );
  } else if (idade < idadeMin || idade > idadeMax) {
    ppStatus = "ineligible";
    ppMotivos.push(
      `Faixa etária do Primeiro Passo é de ${idadeMin} a ${idadeMax} anos (informada: ${idade}).`,
    );
  } else if (!cadunicoAtualizado) {
    ppStatus = "eligible_pending_cadunico";
    ppVminCents = ppMinCfgCents;
    ppVmaxCents = ppMaxCfgCents;
    ppMotivos.push(
      "Perfil no CadÚnico compatível, mas o cadastro está desatualizado (há 24 meses ou mais); atualize no CRAS para liberar a operação.",
    );
  } else if (idade < idadeMinCred) {
    ppStatus = "eligible_pending_documentation";
    ppMotivos.push(
      `Com ${idade} anos já há acesso aos cursos de qualificação e emprego do Primeiro Passo; o microcrédito exige ${idadeMinCred} anos ou emancipação civil.`,
    );
  } else {
    ppStatus = "eligible";
    ppVminCents = ppMinCfgCents;
    ppVmaxCents = ppMaxCfgCents;
    ppMotivos.push(
      `CadÚnico ativo e atualizado (${idade} anos): elegível ao microcrédito produtivo orientado de ${formatBrlFromCents(ppVminCents)} a ${formatBrlFromCents(ppVmaxCents)} com garantia FGO de até ${a.primeiro_passo_garantia_fgo_max_pct}%.`,
    );
  }

  if (
    bolsaFamilia &&
    (ppStatus === "eligible" ||
      ppStatus === "eligible_pending_cadunico" ||
      ppStatus === "eligible_pending_documentation")
  ) {
    alerts.push(
      "Contratar microcrédito ou formalizar-se como MEI NÃO cancela automaticamente o Bolsa Família: só há impacto se a renda per capita registrada ultrapassar o limite do programa (caso em que incide a Regra de Proteção).",
    );
  }

  const spreadCents = toCents(a.procred360_spread_max_aa_pct);
  const taxaMaxEstCents = selicCents !== null ? selicCents + spreadCents : null;
  const taxaFormula = `SELIC + até ${a.procred360_spread_max_aa_pct}% a.a.`;
  const faturamentoMaxCents = toCents(a.procred360_faturamento_max_anual);
  const tetoCnpjCents = toCents(a.procred360_teto_por_cnpj);

  let pcStatus;
  let pcPctCents = 0n;
  let pcLimiteCents = 0n;

  if (perfil === "informal_pf") {
    pcStatus = "ineligible";
    pcMotivos.push("ProCred 360 exige CNPJ ativo como MEI ou Microempresa (ME).");
  } else if (perfil === "epp_ou_maior") {
    pcStatus = "ineligible";
    pcMotivos.push(
      `ProCred 360 limita-se a MEI e Microempresas com receita bruta anual até ${formatBrlFromCents(faturamentoMaxCents)}. Para faturamento maior até R$ 4,8 milhões (EPP), verifique o Pronampe.`,
    );
  } else if (faturamentoCents > faturamentoMaxCents) {
    pcStatus = "ineligible";
    pcMotivos.push(
      `Faturamento anual (${formatBrlFromCents(faturamentoCents)}) supera o teto de ${formatBrlFromCents(faturamentoMaxCents)} do ProCred 360; considere o Pronampe (até R$ 4,8 milhões).`,
    );
  } else {
    const temBonusMulher = mulherLider || (perfil === "mei" && mulherEmp);
    pcPctCents = temBonusMulher
      ? toCents(a.procred360_percentual_mulher_pct)
      : toCents(a.procred360_percentual_geral_pct);
    const calculadoCents = divHalfUpBigInt(faturamentoCents * pcPctCents, 10000n);
    pcLimiteCents = calculadoCents < tetoCnpjCents ? calculadoCents : tetoCnpjCents;

    if (faturamentoCents === 0n) {
      pcStatus = "eligible_pending_documentation";
      pcLimiteCents = 0n;
      pcMotivos.push(
        "MEI ou Microempresa sem faturamento anual anterior informado (recém-aberta): verifique com o banco parceiro regras proporcionais ou o Acredita no Primeiro Passo (se inscrito no CadÚnico).",
      );
    } else if (!cnpjRegular) {
      pcStatus = "eligible_pending_documentation";
      pcMotivos.push(
        `Limite estimado de ${formatBrlFromCents(pcLimiteCents)} (${fromCents(pcPctCents)}% do faturamento, teto ${formatBrlFromCents(tetoCnpjCents)}), condicionado à entrega e compartilhamento do faturamento na Receita Federal (e-CAC / DASN-SIMEI).`,
      );
    } else {
      pcStatus = "eligible";
      pcMotivos.push(
        `Elegível ao ProCred 360 com limite estimado de até ${formatBrlFromCents(pcLimiteCents)} (${fromCents(pcPctCents)}% do faturamento anterior, teto ${formatBrlFromCents(tetoCnpjCents)} por CNPJ), juros máximos de ${taxaFormula} e até ${a.procred360_prazo_max_meses} meses.`,
      );
    }
  }

  const ppOk = ppStatus === "eligible";
  const pcOk = pcStatus === "eligible";
  let linhaRec;
  if (ppOk && pcOk) {
    linhaRec = "ambas";
  } else if (ppOk) {
    linhaRec = "primeiro_passo";
  } else if (pcOk) {
    linhaRec = "procred_360";
  } else if (perfil === "epp_ou_maior" || faturamentoCents > faturamentoMaxCents) {
    linhaRec = "pronampe_alternativo";
  } else {
    linhaRec = "nenhuma";
  }

  alerts.push(ACREDITA_AVISO_BANCARIO);
  if (pcStatus === "eligible" || pcStatus === "eligible_pending_documentation") {
    alerts.push(
      `No ProCred 360, o FGO pode garantir até ${a.procred360_garantia_fgo_op_max_pct}% de cada operação (com limite de ${a.procred360_garantia_fgo_carteira_max_pct}% da carteira do banco participante).`,
    );
  }

  if (ppStatus === "eligible" || ppStatus === "eligible_pending_cadunico") {
    proximosPassos.push(
      "Acessar o Portal Acredita no Primeiro Passo ou procurar agente de microcrédito orientado (Caixa/Conquista+, Banco do Nordeste/Crediamigo, BDMG ou PNMPO).",
    );
  }
  if (pcStatus === "eligible" || pcStatus === "eligible_pending_documentation") {
    proximosPassos.push(
      "Autorizar o compartilhamento de dados de faturamento no e-CAC (Receita Federal) para o banco habilitado no ProCred 360.",
    );
  }
  if (linhaRec === "pronampe_alternativo") {
    proximosPassos.push(
      "Consultar a linha Pronampe (EPP até R$ 4,8 milhões/ano) em instituição financeira habilitada com autorização de faturamento no e-CAC.",
    );
  }
  if (proximosPassos.length === 0) {
    proximosPassos.push(
      "Verificar inscrição no CadÚnico no CRAS (se família de baixa renda) ou regularização do CNPJ para acessar as linhas do Programa Acredita.",
    );
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    primeiro_passo_status: ppStatus,
    primeiro_passo_valor_min: fromCents(ppVminCents),
    primeiro_passo_valor_max: fromCents(ppVmaxCents),
    primeiro_passo_garantia_fgo_max_pct: fromCents(toCents(a.primeiro_passo_garantia_fgo_max_pct)),
    primeiro_passo_motivos: ppMotivos,
    procred360_status: pcStatus,
    procred360_percentual_faturamento_pct: fromCents(pcPctCents),
    procred360_limite_credito_estimado: fromCents(pcLimiteCents),
    procred360_taxa_juros_formula: taxaFormula,
    procred360_taxa_max_estimada_aa_pct: taxaMaxEstCents !== null ? fromCents(taxaMaxEstCents) : null,
    procred360_prazo_max_meses: Number(a.procred360_prazo_max_meses),
    procred360_carencia_max_meses: Number(a.procred360_carencia_max_meses),
    procred360_motivos: pcMotivos,
    linha_recomendada: linhaRec,
    prioridades,
    aviso_analise_bancaria: ACREDITA_AVISO_BANCARIO,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: [
      `Perfil=${perfil}, cadunico=${cadunicoAtivo ? "True" : "False"} ` +
        `(atualizado=${cadunicoAtualizado ? "True" : "False"}), ` +
        `faturamento=${formatBrlFromCents(faturamentoCents)}.`,
      `PrimeiroPasso=${ppStatus} (${formatBrlFromCents(ppVminCents)}..${formatBrlFromCents(ppVmaxCents)}) | ` +
        `ProCred360=${pcStatus} (${fromCents(pcPctCents)}% -> ${formatBrlFromCents(pcLimiteCents)}).`,
    ],
    legal_basis: a.legal_basis,
  };
}

const MOVE_AVISO_BANCARIO =
  "A aprovação da elegibilidade no Programa Move Brasil (resposta em até 10 dias úteis via " +
  "gov.br) não garante a aprovação do financiamento. A concessão do crédito, exigência de " +
  "entrada e valor final dependem da análise cadastral e de risco da instituição financeira " +
  "parceira.";

const MOVE_COMPATIBLE_PROFILES = {
  caminhoes_onibus: new Set(["caminhoneiro_autonomo", "cooperativado_carga", "empresa_transporte"]),
  aplicativos_taxistas: new Set(["motorista_aplicativo", "taxista", "cooperativa_taxi"]),
  entregadores_motoapps: new Set(["entregador_aplicativo", "entregador_clt"]),
};

const MOVE_SEMINOVOS_APPS_TETO_CENTS = 15000000n;

export function evaluateMoveBrasil(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const effectiveRef =
    referenceDateIso && String(referenceDateIso).trim()
      ? String(referenceDateIso).trim()
      : rawInput.reference_date || null;
  const { params, refDate } = loadParams(bundle, effectiveRef);
  const mb = params.move_brasil;

  const modalidade = rawInput.modalidade ?? "aplicativos_taxistas";
  const perfil = rawInput.perfil ?? "motorista_aplicativo";
  const mulher = Boolean(rawInput.mulher_condutora ?? false);
  const contaGovBr = rawInput.conta_gov_br_ativa ?? true;
  const mesesAtiv = Number(rawInput.meses_atividade_mesma_plataforma_ou_empresa ?? 12);
  const corridas = Number(rawInput.corridas_ou_entregas_periodo ?? 150);
  const platCred = rawInput.plataforma_credenciada_mdic ?? true;
  const rntrcReg = rawInput.rntrc_ou_licenca_regular ?? true;
  const cnhComp = rawInput.cnh_compativel ?? true;
  const veicNovo = rawInput.veiculo_novo ?? true;
  const listaMdic = rawInput.veiculo_nacional_ou_lista_mdic ?? true;
  const propulsaoOk = rawInput.propulsao_sustentavel_ou_elegivel ?? true;
  const valorVeicCents = toCents(rawInput.valor_veiculo ?? "100000.00");
  if (valorVeicCents < 0n) {
    throw new Error("Valor do veículo não pode ser negativo.");
  }
  const bikeEletrica = Boolean(rawInput.bicicleta_eletrica_ate_1000w ?? false);

  const motivos = [];
  const pendencias = [];
  const alerts = [];
  let checklist = [];
  let proximosPassos = [];
  const diasUteis = Number(mb.prazo_resposta_elegibilidade_dias_uteis);

  if (!MOVE_COMPATIBLE_PROFILES[modalidade]?.has(perfil)) {
    motivos.push(
      `O perfil '${perfil}' não pertence à modalidade '${modalidade}'. Ajuste a modalidade ou o perfil profissional para avaliar o enquadramento correto.`,
    );
    return {
      parameter_version: params.meta.version,
      provisional: Boolean(params.meta.provisional),
      reference_date: refDate,
      modalidade,
      perfil,
      status: "ineligible",
      elegivel_habilitacao: false,
      teto_financiamento_referencia: null,
      prazo_max_meses: 0,
      carencia_max_meses: 0,
      taxa_juros_max_aa_pct: "0.00",
      taxa_juros_max_am_pct: null,
      garantia_fundo_nome: "N/A",
      garantia_cobertura_op_pct: null,
      prazo_resposta_govbr_dias_uteis: diasUteis,
      checklist_documentos: [],
      motivos_inelegibilidade: motivos,
      pendencias: [],
      aviso_analise_bancaria: MOVE_AVISO_BANCARIO,
      alerts: [],
      proximos_passos: [
        "Selecionar a modalidade compatível com a sua categoria profissional.",
      ],
      audit_trail: [`Incompatibilidade modalidade=${modalidade} perfil=${perfil}.`],
      legal_basis: mb.legal_basis,
    };
  }

  let tetoRefCents = null;
  let prazoMax = 0;
  let carenciaMax = 0;
  let taxaAaCents = 0n;
  let taxaAmCents = null;
  let fundoNome = "FGI";
  let coberturaCents = null;

  if (modalidade === "caminhoes_onibus") {
    tetoRefCents = toCents(mb.caminhoes_teto_beneficiario);
    prazoMax = Number(mb.caminhoes_prazo_max_meses_autonomo);
    carenciaMax = Number(mb.caminhoes_carencia_max_meses_autonomo);
    taxaAaCents = toCents(mb.caminhoes_taxa_ref_aa_pct);
    taxaAmCents = null;
    fundoNome = "FGI (Fundo Garantidor para Investimentos)";
    coberturaCents = null;

    checklist = [
      "Documento de identificação e CPF (ou contrato social/balanço/DRE para PJ)",
      "RNTRC ativo e regular na ANTT",
      "CNH compatível com o veículo (categorias C, D ou E)",
      "Orçamento/proposta formal de veículo ou implemento nacional com Código CFI BNDES",
      "Comprovante de renda/faturamento (IR, extratos, CIOT ou contratos de frete)",
      "Consulta prévia ao CADIN e certidões negativas (tributárias e FGTS se PJ)",
    ];

    if (!rntrcReg) {
      pendencias.push("Regularize o RNTRC ativo na ANTT antes de protocolar no banco.");
    }
    if (!cnhComp) {
      motivos.push("CNH compatível (categoria C, D ou E) é exigida para operação.");
    }
    if (!listaMdic) {
      motivos.push(
        "O veículo, chassi, ônibus ou implemento precisa atender à fabricação nacional / código CFI credenciado pelo BNDES.",
      );
    }
    if (!veicNovo && perfil === "empresa_transporte") {
      motivos.push(
        "Empresas transportadoras (PJ) só podem adquirir caminhões, ônibus ou implementos novos; seminovos aplicam-se a autônomos e cooperativados.",
      );
    }
    if (valorVeicCents > tetoRefCents) {
      motivos.push(
        `Valor solicitado (${formatBrlFromCents(valorVeicCents)}) excede o teto por beneficiário de ${formatBrlFromCents(tetoRefCents)}.`,
      );
    }

    alerts.push(
      `Dotação anunciada em 2026: R$ ${mb.caminhoes_orcamento_total_bi} bi para caminhões, ônibus e implementos, com R$ ${mb.caminhoes_reserva_autonomos_bi} bi reservados a autônomos; verifique disponibilidade de limite na janela do agente BNDES.`,
    );
  } else if (modalidade === "aplicativos_taxistas") {
    tetoRefCents = toCents(mb.aplicativos_teto_veiculo);
    prazoMax = Number(mb.aplicativos_prazo_max_meses);
    carenciaMax = Number(mb.aplicativos_carencia_max_meses);
    taxaAaCents = toCents(
      mulher ? mb.aplicativos_taxa_max_aa_mulher_pct : mb.aplicativos_taxa_max_aa_geral_pct,
    );
    taxaAmCents = toCents(
      mulher ? mb.aplicativos_taxa_max_am_mulher_pct : mb.aplicativos_taxa_max_am_geral_pct,
    );
    fundoNome = "PEAC-FGI (BNDES)";
    coberturaCents = toCents(mb.aplicativos_garantia_fgi_op_pct);

    const minMesesApp = Number(mb.aplicativos_min_meses_atividade);
    const minCorrApp = Number(mb.aplicativos_min_corridas);

    if (perfil === "motorista_aplicativo") {
      checklist = [
        "Conta gov.br ativa para solicitação digital de elegibilidade",
        "CNH definitiva com observação Exerce Atividade Remunerada (EAR)",
        `Vínculo ativo >= ${minMesesApp} meses e >= ${minCorrApp} corridas na mesma plataforma credenciada`,
        "Escolha de veículo constante na lista oficial habilitada pelo MDIC",
      ];
      if (!platCred) {
        pendencias.push(
          "A plataforma de aplicativo deve estar credenciada e integrada ao MDIC para validar corridas e tempo de cadastro.",
        );
      }
      if (mesesAtiv < minMesesApp) {
        motivos.push(
          `Tempo mínimo exigido na mesma plataforma na data de referência (${refDate}): ${minMesesApp} meses (informado: ${mesesAtiv}).`,
        );
      }
      if (corridas < minCorrApp) {
        motivos.push(
          `Mínimo de ${minCorrApp} corridas na mesma plataforma (informado: ${corridas}).`,
        );
      }
    } else {
      checklist = [
        "Conta gov.br ativa e CPF/CNPJ regularizado na Receita Federal",
        "Registro e alvará/licença de táxi ativos",
        "Comprovação de pedido de isenção de IPI da categoria nos últimos 2 anos",
        "Cooperativas: limite de 1 veículo por cooperado participante",
      ];
      if (!rntrcReg) {
        pendencias.push(
          "Taxistas e cooperativas devem manter licença/alvará ativo e regularidade cadastral/fiscal na Receita Federal.",
        );
      }
    }

    if (!contaGovBr) {
      pendencias.push(
        "Crie ou ative sua conta gov.br para protocolar a verificação de elegibilidade.",
      );
    }
    if (!cnhComp) {
      motivos.push("CNH compatível (com EAR para app/táxi) é obrigatória.");
    }
    if (!listaMdic) {
      motivos.push("O modelo precisa constar na relação oficial habilitada pelo MDIC.");
    }
    if (!propulsaoOk) {
      motivos.push(
        "O veículo deve atender aos critérios de propulsão elegível (elétrico, híbrido, flex ou etanol).",
      );
    }
    if (!veicNovo) {
      if (valorVeicCents > MOVE_SEMINOVOS_APPS_TETO_CENTS) {
        motivos.push(
          `Veículos seminovos (fabricação >= 2024, elétricos/híbridos flex) observam teto específico de ${formatBrlFromCents(MOVE_SEMINOVOS_APPS_TETO_CENTS)}.`,
        );
      } else {
        pendencias.push(
          "Seminovos no Move Aplicativos exigem fabricação a partir de 2024 (elétrico ou híbrido flex) e oferta ativa pelo agente financeiro.",
        );
      }
    } else if (valorVeicCents > tetoRefCents) {
      motivos.push(
        `Valor do veículo (${formatBrlFromCents(valorVeicCents)}) supera o teto da modalidade (${formatBrlFromCents(tetoRefCents)}).`,
      );
    }

    if (mulher) {
      alerts.push(
        `Condutoras mulheres contam com taxa máxima reduzida (${fromCents(taxaAaCents)}% a.a. / ${fromCents(taxaAmCents)}% a.m.) e inclusão financiada de até ${mb.aplicativos_itens_seguranca_max_pct}% para seguro e itens de segurança.`,
      );
    }
    alerts.push(
      "É vedada a cobrança de tarifa de cadastro (Resolução CMN), e cada beneficiário pode financiar apenas 1 veículo.",
    );
  } else {
    tetoRefCents = null;
    prazoMax = Number(mb.entregadores_prazo_max_meses);
    carenciaMax = Number(mb.entregadores_carencia_max_meses);
    taxaAaCents = toCents(
      mulher ? mb.aplicativos_taxa_max_aa_mulher_pct : mb.aplicativos_taxa_max_aa_geral_pct,
    );
    taxaAmCents = toCents(
      mulher ? mb.aplicativos_taxa_max_am_mulher_pct : mb.aplicativos_taxa_max_am_geral_pct,
    );
    fundoNome = "FGO (Fundo Garantidor de Operações)";
    coberturaCents = toCents(mb.entregadores_garantia_fgo_op_pct);

    const minMesesEnt = Number(mb.entregadores_min_meses_atividade);
    const minEnt = Number(mb.entregadores_min_entregas);
    const minClt = Number(mb.entregadores_min_meses_clt);

    checklist = [
      "Conta gov.br ativa",
      "Moto/motoneta/ciclomotor flex <= 165cc nacional, elétrica <= 7.500W ou bike elétrica <= 1.000W da lista oficial MDIC (0 km)",
    ];
    if (bikeEletrica) {
      checklist.push("Bicicleta/autopropelido elétrico até 1.000W (dispensada CNH categoria A)");
    } else {
      checklist.push("CNH categoria A ativa (para motocicletas, motonetas e ciclomotores)");
    }

    if (perfil === "entregador_aplicativo") {
      checklist.push(
        `Cadastro ativo >= ${minMesesEnt} meses e >= ${minEnt} entregas na mesma plataforma credenciada`,
      );
      if (!platCred) {
        pendencias.push(
          "Plataforma de entregas deve estar credenciada ao MDIC para envio automático.",
        );
      }
      if (mesesAtiv < minMesesEnt) {
        motivos.push(
          `Tempo mínimo exigido na mesma plataforma na data de referência (${refDate}): ${minMesesEnt} meses.`,
        );
      }
      if (corridas < minEnt) {
        motivos.push(
          `Mínimo de ${minEnt} entregas na mesma plataforma (informado: ${corridas}).`,
        );
      }
    } else {
      checklist.push(
        `Carteira assinada (CLT) há >= ${minClt} meses na mesma empresa (ciclista, motofretista ou mototaxista)`,
      );
      if (mesesAtiv < minClt) {
        motivos.push(`Vínculo CLT exige ao menos ${minClt} meses na mesma empresa.`);
      }
    }

    if (!contaGovBr) {
      pendencias.push("Ative uma conta gov.br para solicitar a elegibilidade digital.");
    }
    if (!bikeEletrica && !cnhComp) {
      motivos.push("CNH categoria A é obrigatória para financiar motocicleta/motoneta.");
    }
    if (!veicNovo) {
      motivos.push(
        "Na modalidade Entregadores/Motoapps, somente veículos de duas rodas novos (0 km) podem ser financiados.",
      );
    }
    if (!listaMdic || !propulsaoOk) {
      motivos.push(
        `O veículo precisa estar na lista MDIC com produção/projeto nacional (flex até ${mb.entregadores_moto_flex_max_cc}cc, elétrico até ${mb.entregadores_moto_eletrica_max_w}W ou bike elétrica até ${mb.entregadores_bike_eletrica_max_w}W).`,
      );
    }

    alerts.push(
      `Entregadores contam com garantia FGO de até ${fromCents(coberturaCents)}% da operação (limitada a 50% da carteira do banco) e possibilidade de até 100% do bem sem tarifa de cadastro, sujeito à análise bancária.`,
    );
  }

  alerts.push(MOVE_AVISO_BANCARIO);

  let status;
  let elegivelHab;
  if (motivos.length > 0) {
    status = "ineligible";
    elegivelHab = false;
    proximosPassos = [
      "Sanar os requisitos impeditivos indicados antes de iniciar o pedido no gov.br.",
    ];
  } else if (pendencias.length > 0) {
    status = "eligible_pending_documentation";
    elegivelHab = false;
    proximosPassos = [
      "Concluir as pendências cadastrais/documentais listadas antes da validação no gov.br.",
    ];
  } else {
    status = "eligible";
    elegivelHab = true;
    proximosPassos = [
      `Solicitar confirmação de elegibilidade pela conta gov.br (resposta oficial em até ${diasUteis} dias úteis).`,
      "Comparar Custo Efetivo Total (CET), seguros e eventual entrada em pelo menos dois bancos credenciados antes de assinar.",
    ];
  }

  const tetoStr = tetoRefCents !== null ? formatBrlFromCents(tetoRefCents) : "lista_MDIC";
  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    modalidade,
    perfil,
    status,
    elegivel_habilitacao: elegivelHab,
    teto_financiamento_referencia: tetoRefCents !== null ? fromCents(tetoRefCents) : null,
    prazo_max_meses: prazoMax,
    carencia_max_meses: carenciaMax,
    taxa_juros_max_aa_pct: fromCents(taxaAaCents),
    taxa_juros_max_am_pct: taxaAmCents !== null ? fromCents(taxaAmCents) : null,
    garantia_fundo_nome: fundoNome,
    garantia_cobertura_op_pct: coberturaCents !== null ? fromCents(coberturaCents) : null,
    prazo_resposta_govbr_dias_uteis: diasUteis,
    checklist_documentos: checklist,
    motivos_inelegibilidade: motivos,
    pendencias,
    aviso_analise_bancaria: MOVE_AVISO_BANCARIO,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: [
      `Modalidade=${modalidade}, perfil=${perfil}, mulher=${mulher ? "True" : "False"}, meses=${mesesAtiv}, ` +
        `viagens=${corridas}, valor=${formatBrlFromCents(valorVeicCents)}, teto=${tetoStr}, ` +
        `prazo_max=${prazoMax}m, taxa_aa=${fromCents(taxaAaCents)}%.`,
    ],
    legal_basis: mb.legal_basis,
  };
}

// ---------------------------------------------------------------------------
// 19. Reforma Casa Brasil (MCID / Caixa / Fundo Social) — Aritmética 10^18
// ---------------------------------------------------------------------------

const RCB_LIMITE_OPERACIONAL_PAUSA_CAIXA_CENTS = 500_000n;

function simulateMonthlyRateInstallments(principalCents, monthlyRateStr, prazoMeses) {
  const taxaMilli = toScaled(monthlyRateStr, 3);
  const iScaled = (taxaMilli * SCALE18) / 100_000n;

  const factor12 = powScaled18(SCALE18 + iScaled, 12);
  const annualBp = ((factor12 - SCALE18) * 10_000n + SCALE18 / 2n) / SCALE18;
  const annualEquivStr = fromCents(annualBp);

  if (principalCents <= 0n || prazoMeses <= 0) {
    return { sacCents: 0n, priceCents: 0n, annualEquivStr };
  }

  const n = BigInt(prazoMeses);
  if (iScaled === 0n) {
    const uniform = (principalCents + n / 2n) / n;
    return { sacCents: uniform, priceCents: uniform, annualEquivStr };
  }

  const sacNum = principalCents * (SCALE18 + n * iScaled);
  const sacDen = n * SCALE18;
  const sacCents = (sacNum + sacDen / 2n) / sacDen;

  const factorN = powScaled18(SCALE18 + iScaled, prazoMeses);
  const priceNum = principalCents * iScaled * factorN;
  const priceDen = (factorN - SCALE18) * SCALE18;
  const priceCents = (priceNum + priceDen / 2n) / priceDen;

  return { sacCents, priceCents, annualEquivStr };
}

function maxPrincipalForPayment(
  parcelaMaxCents,
  monthlyRateStr,
  prazoMeses,
  sistema,
  valorCreditoMaxCents,
) {
  if (parcelaMaxCents <= 0n || prazoMeses <= 0) {
    return 0n;
  }
  const n = BigInt(prazoMeses);
  const taxaMilli = toScaled(monthlyRateStr, 3);
  const iScaled = (taxaMilli * SCALE18) / 100_000n;
  let maxCents;
  if (iScaled === 0n) {
    maxCents = parcelaMaxCents * n;
  } else if (sistema === "sac") {
    maxCents = (parcelaMaxCents * n * SCALE18) / (SCALE18 + n * iScaled);
  } else {
    const factorN = powScaled18(SCALE18 + iScaled, prazoMeses);
    maxCents = (parcelaMaxCents * (factorN - SCALE18) * SCALE18) / (iScaled * factorN);
  }
  if (maxCents < 0n) maxCents = 0n;
  return maxCents > valorCreditoMaxCents ? valorCreditoMaxCents : maxCents;
}

export function evaluateReformaCasaBrasil(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const effectiveRef =
    referenceDateIso && String(referenceDateIso).trim()
      ? String(referenceDateIso).trim()
      : rawInput.reference_date || null;
  const { params, refDate } = loadParams(bundle, effectiveRef);
  const r = params.reforma_casa_brasil;

  const rendaCents = toCents(rawInput.renda_familiar_bruta_mensal ?? "4500.00");
  const creditoCents = toCents(rawInput.valor_credito_solicitado ?? "20000.00");
  if (rendaCents < 0n || creditoCents < 0n) {
    throw new Error("Renda familiar e valor do crédito não podem ser negativos.");
  }

  const prazoMeses = Math.trunc(Number(rawInput.prazo_meses ?? 60));
  const idadeAnos = Math.trunc(Number(rawInput.idade_anos ?? 38));
  if (prazoMeses < 1 || prazoMeses > 120) {
    throw new Error("Prazo deve ficar entre 1 e 120 meses.");
  }
  if (idadeAnos < 18 || idadeAnos > 100) {
    throw new Error("Idade do(a) proponente deve ficar entre 18 e 100 anos.");
  }

  const sistema = rawInput.sistema_amortizacao === "sac" ? "sac" : "price";
  const areaUrbana = rawInput.area_urbana ?? true;
  const residenciaPropria = rawInput.imovel_residencial_ou_misto_residencia_propria ?? true;
  const alugadoTerceiros = Boolean(rawInput.imovel_alugado_para_terceiros ?? false);
  const areaRiscoEmbargo = Boolean(rawInput.area_risco_app_ou_embargada ?? false);
  const possuiMatricula = rawInput.possui_matricula_registro ?? true;
  const alugadoPeloProponente = Boolean(rawInput.imovel_alugado_pelo_proponente ?? false);
  const contratoAtivo = Boolean(rawInput.contrato_ativo_reforma_mesmo_cpf ?? false);
  const qtdServicos = Math.trunc(Number(rawInput.quantidade_servicos_selecionados ?? 2));
  if (qtdServicos < 1 || qtdServicos > 12) {
    throw new Error("Quantidade de serviços deve estar entre 1 e 12.");
  }
  const canal = rawInput.canal_solicitacao === "agencia_caixa" ? "agencia_caixa" : "digital_caixa_tem";
  const composicaoRenda = Boolean(rawInput.composicao_renda_familiar ?? false);
  const possuiGovBr = rawInput.possui_conta_gov_br ?? true;

  const faixa1MaxCents = toCents(r.faixa_1_renda_max);
  const faixa2MaxCents = toCents(r.faixa_2_renda_max);
  const rendaMaxCents = toCents(r.renda_maxima_mensal);
  const credMinCents = toCents(r.valor_credito_min);
  const credMaxCents = toCents(r.valor_credito_max);
  const prazoMin = Number(r.prazo_min_meses);
  const prazoMax = Number(r.prazo_max_meses);
  const compPctCents = toCents(r.comprometimento_renda_max_pct);
  const idadePrazoMaxAnos = Number(r.idade_mais_prazo_max_anos);
  const libIniPctCents = toCents(r.liberacao_inicial_pct);
  const prazoObraDias = Number(r.prazo_execucao_obra_dias);
  const maxServicos = Number(r.max_servicos_por_contrato);

  let faixa;
  let faixaDesc;
  let taxaMensal = null;
  let elegivelFghab = false;

  if (r.faixa_unica) {
    if (rendaCents <= rendaMaxCents) {
      faixa = "faixa_unica";
      faixaDesc = `Faixa Única (Portaria MCID nº 499/2026: até ${formatBrlFromCents(rendaMaxCents)}/mês)`;
      taxaMensal = r.taxa_mensal_faixa_1_pct;
      elegivelFghab = Boolean(r.permite_fghab_todas_faixas);
    } else {
      faixa = "fora_da_faixa";
      faixaDesc = `Acima do teto de renda familiar (${formatBrlFromCents(rendaMaxCents)}/mês)`;
    }
  } else if (rendaCents <= faixa1MaxCents) {
    faixa = "faixa_1";
    faixaDesc = `Faixa 1 (até ${formatBrlFromCents(faixa1MaxCents)}/mês)`;
    taxaMensal = r.taxa_mensal_faixa_1_pct;
    elegivelFghab = true;
  } else if (rendaCents <= faixa2MaxCents) {
    faixa = "faixa_2";
    faixaDesc = `Faixa 2 (de ${formatBrlFromCents(faixa1MaxCents + 1n)} até ${formatBrlFromCents(faixa2MaxCents)}/mês)`;
    taxaMensal = r.taxa_mensal_faixa_2_pct;
    elegivelFghab = Boolean(r.permite_fghab_todas_faixas);
  } else {
    faixa = "fora_da_faixa";
    faixaDesc = `Acima do teto de renda familiar (${formatBrlFromCents(faixa2MaxCents)}/mês)`;
  }

  const compMaxCents = divHalfUpBigInt(rendaCents * compPctCents, 10_000n);
  const libIniCents = divHalfUpBigInt(creditoCents * libIniPctCents, 10_000n);
  const libFinCents = creditoCents - libIniCents;

  const prazoMaxIdadeMeses = Math.max(0, (idadePrazoMaxAnos - idadeAnos) * 12);
  const somaIdadeMeses = BigInt(idadeAnos) * 12n + BigInt(prazoMeses);
  const somaIdadePrazoStr = fromCents(divHalfUpBigInt(somaIdadeMeses * 100n, 12n));

  let taxaAnualEquivStr = null;
  let sacCents = null;
  let priceCents = null;
  let parcelaRefCents = null;
  let credMaxRendaCents = null;

  if (taxaMensal !== null) {
    const sim = simulateMonthlyRateInstallments(creditoCents, taxaMensal, prazoMeses);
    sacCents = sim.sacCents;
    priceCents = sim.priceCents;
    taxaAnualEquivStr = sim.annualEquivStr;
    parcelaRefCents = sistema === "sac" ? sacCents : priceCents;
    credMaxRendaCents = maxPrincipalForPayment(
      compMaxCents,
      taxaMensal,
      prazoMeses,
      sistema,
      credMaxCents,
    );
  }

  const motivos = [];
  const pendencias = [];
  const alerts = [];

  if (faixa === "fora_da_faixa") {
    motivos.push(
      `Renda familiar (${formatBrlFromCents(rendaCents)}/mês) supera o teto vigente de ${formatBrlFromCents(rendaMaxCents)}/mês.`,
    );
  }
  if (!areaUrbana) {
    motivos.push(
      "O Reforma Casa Brasil aplica-se a imóveis localizados em área urbana ou região metropolitana.",
    );
  }
  if (!residenciaPropria) {
    motivos.push(
      "O imóvel deve ser residencial ou misto e constituir moradia efetiva do(a) proponente.",
    );
  }
  if (alugadoTerceiros) {
    motivos.push("Imóveis alugados exclusivamente para terceiros são inelegíveis no Reforma Casa Brasil.");
  }
  if (areaRiscoEmbargo) {
    motivos.push("Imóvel situado em área de risco geológico, APP ou sob embargo ambiental é inelegível.");
  }
  if (contratoAtivo) {
    motivos.push("É permitido apenas um contrato ativo por CPF no Programa Reforma Casa Brasil.");
  }
  if (qtdServicos > maxServicos) {
    motivos.push(
      `Quantidade de serviços (${qtdServicos}) excede o limite de ${maxServicos} serviços por contrato.`,
    );
  }
  if (creditoCents < credMinCents || creditoCents > credMaxCents) {
    motivos.push(
      `Valor do crédito (${formatBrlFromCents(creditoCents)}) fora da faixa vigente de ${formatBrlFromCents(credMinCents)} a ${formatBrlFromCents(credMaxCents)}.`,
    );
  }
  if (prazoMeses < prazoMin || prazoMeses > prazoMax) {
    motivos.push(
      `Prazo solicitado (${prazoMeses} meses) fora da faixa permitida de ${prazoMin} a ${prazoMax} meses.`,
    );
  }
  if (idadeAnos * 12 + prazoMeses > idadePrazoMaxAnos * 12) {
    motivos.push(
      `Soma da idade (${idadeAnos} anos) com o prazo (${prazoMeses} meses = ${somaIdadePrazoStr} anos) ultrapassa o limite de ${idadePrazoMaxAnos} anos (prazo máximo por idade: ${prazoMaxIdadeMeses} meses).`,
    );
  }
  if (parcelaRefCents !== null && parcelaRefCents > compMaxCents) {
    const capMsg =
      credMaxRendaCents !== null
        ? ` (crédito máximo comportado nesse prazo/sistema: ${formatBrlFromCents(credMaxRendaCents)})`
        : "";
    motivos.push(
      `Parcela estimada (${formatBrlFromCents(parcelaRefCents)}) supera o limite de ${r.comprometimento_renda_max_pct}% da renda (${formatBrlFromCents(compMaxCents)})${capMsg}.`,
    );
  }

  let canalRecomendado = canal;
  if (composicaoRenda && canal === "digital_caixa_tem") {
    canalRecomendado = "agencia_caixa";
    pendencias.push(
      "Composição de renda familiar exige contratação presencial em agência Caixa (o canal digital atende apenas proponente individual).",
    );
  }
  if (!possuiGovBr && canalRecomendado === "digital_caixa_tem") {
    pendencias.push("Necessário ativar conta gov.br para solicitar a reforma pelos canais digitais.");
  }
  if (alugadoPeloProponente) {
    pendencias.push(
      "Para morador(a) inquilino(a), manter anuência formal do proprietário e comprovante de residência atual no endereço reformado.",
    );
  }

  if (!possuiMatricula) {
    alerts.push(
      "A ausência de escritura/matrícula registrada não impede a contratação quando o(a) proponente reside no imóvel, bastando comprovação de posse e moradia.",
    );
  }
  alerts.push(
    "FGTS: os saldos de contas vinculadas do FGTS não podem ser utilizados para amortização ou quitação das parcelas do Reforma Casa Brasil.",
  );
  alerts.push(
    `Liberação em 2 etapas: ${r.liberacao_inicial_pct}% (${formatBrlFromCents(libIniCents)}) na contratação e ${r.liberacao_final_pct}% (${formatBrlFromCents(libFinCents)}) após comprovação fotográfica da conclusão dos serviços em até ${prazoObraDias} dias.`,
  );
  if (r.faixa_unica) {
    alerts.push(
      `Nota operacional Caixa (maio/2026): embora a Portaria MCID nº 499/2026 e a Resolução CMN nº 5.301/2026 unifiquem o teto em ${formatBrlFromCents(credMaxCents)} a ${r.taxa_mensal_faixa_1_pct}% a.m., a Caixa comunicou adequação gradual para operações acima de ${formatBrlFromCents(RCB_LIMITE_OPERACIONAL_PAUSA_CAIXA_CENTS)} vinculada à regulamentação da MP nº 1.382/2026.`,
    );
  }

  const elegivelPrograma = motivos.length === 0;
  let status;
  if (!elegivelPrograma) {
    status = "ineligible";
  } else if (pendencias.length > 0) {
    status = "eligible_pending_documentation";
  } else {
    status = "eligible";
  }

  const avisoBancario =
    `Simulação informativa sem vínculo contratual. A aprovação final depende de análise de crédito, consulta cadastral (CADIN/SCR/Serasa) pela Caixa Econômica Federal e envio das fotos georreferenciadas da reforma no prazo de ${prazoObraDias} dias após a liberação da 1ª parcela.`;

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    elegivel_programa: elegivelPrograma,
    faixa,
    faixa_descricao: faixaDesc,
    taxa_mensal_pct: taxaMensal,
    taxa_anual_equivalente_pct: taxaAnualEquivStr,
    sistema_amortizacao: sistema,
    prazo_meses: prazoMeses,
    prazo_min_meses: prazoMin,
    prazo_max_meses: prazoMax,
    prazo_max_por_idade_meses: prazoMaxIdadeMeses,
    soma_idade_mais_prazo_anos: somaIdadePrazoStr,
    idade_mais_prazo_max_anos: idadePrazoMaxAnos,
    valor_credito_solicitado: fromCents(creditoCents),
    valor_credito_min: fromCents(credMinCents),
    valor_credito_max: fromCents(credMaxCents),
    valor_credito_max_pela_renda: credMaxRendaCents !== null ? fromCents(credMaxRendaCents) : null,
    comprometimento_max_mensal: fromCents(compMaxCents),
    comprometimento_renda_max_pct: r.comprometimento_renda_max_pct,
    parcela_price_estimada: priceCents !== null ? fromCents(priceCents) : null,
    primeira_parcela_sac_estimada: sacCents !== null ? fromCents(sacCents) : null,
    parcela_referencia_sistema: parcelaRefCents !== null ? fromCents(parcelaRefCents) : null,
    liberacao_inicial_estimada: fromCents(libIniCents),
    liberacao_final_estimada: fromCents(libFinCents),
    prazo_execucao_obra_dias: prazoObraDias,
    elegivel_fghab: elegivelFghab,
    dispensa_matricula_escritura: true,
    canal_recomendado: canalRecomendado,
    fgts_amortizacao_permitida: false,
    motivos_inelegibilidade: motivos,
    pendencias,
    aviso_analise_bancaria: avisoBancario,
    alerts,
    proximos_passos: [
      "Selecionar até 3 serviços elegíveis dentre os 12 previstos e registrar fotos do 'antes' de cada ambiente.",
      "Contratar pelo app Caixa Tem / web Caixa (individual) ou em agência Caixa (se houver composição de renda familiar).",
      `Concluir a reforma e enviar as fotos finais em até ${prazoObraDias} dias para liberar os ${r.liberacao_final_pct}% restantes e manter os juros subsidiados.`,
    ],
    audit_trail: [
      `Versão normativa: ${params.meta.version} (data ref. ${refDate}); regra ${r.faixa_unica ? "faixa única pós-mai/2026" : "lançamento 2 faixas"}.`,
      `Enquadramento: ${faixaDesc}.`,
      `Margem 25% da renda: ${formatBrlFromCents(compMaxCents)}/mês; prazo ${prazoMeses}m (teto idade+prazo ${idadePrazoMaxAnos} anos = ${somaIdadePrazoStr} anos).`,
      taxaMensal !== null && priceCents !== null && sacCents !== null && taxaAnualEquivStr !== null
        ? `Parcela Price=${formatBrlFromCents(priceCents)} | 1ª SAC=${formatBrlFromCents(sacCents)} (taxa ${taxaMensal}% a.m. / equiv. ${taxaAnualEquivStr}% a.a.).`
        : "Taxa e parcelas não simuladas porque a renda supera o teto do programa.",
    ],
    legal_basis: r.legal_basis,
  };
}

// ---------------------------------------------------------------------------
// 20. FGTS Saque-Aniversário vs. Saque-Rescisão (Lei nº 8.036/1990)
// ---------------------------------------------------------------------------
