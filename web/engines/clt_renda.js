// Motor de domínio modular (INSS/IRPF progressivo, Salário Líquido, Rescisão, Férias, 13º, MEI & CLT x PJ).

import {
  assertZeroPii,
  divHalfUpBigInt,
  formatBrlFromCents,
  formatBrlStr,
  fromCents,
  loadParams,
  mulDecimalHalfUp,
  parseDecimalParts,
  parseNonNegativeCents,
  parsePositiveCentsRequired,
  percentFromCents,
  toCents,
  toIntInRange,
  toScaled,
} from "./core.js";

export function computeInssProgressivo(brutoCents, inssCfg) {
  if (brutoCents <= 0n) {
    return { inssCents: 0n, inssAliqEfetiva: "0.00", inssNoTeto: false, inssFaixas: [] };
  }
  const tetoInssCents = toCents(inssCfg.faixa_4_limite);
  const inssNoTeto = brutoCents > tetoInssCents;
  const baseInssCents = brutoCents < tetoInssCents ? brutoCents : tetoInssCents;

  const limites = [
    [1, 0n, toCents(inssCfg.faixa_1_limite), inssCfg.faixa_1_aliquota],
    [2, toCents(inssCfg.faixa_1_limite), toCents(inssCfg.faixa_2_limite), inssCfg.faixa_2_aliquota],
    [3, toCents(inssCfg.faixa_2_limite), toCents(inssCfg.faixa_3_limite), inssCfg.faixa_3_aliquota],
    [4, toCents(inssCfg.faixa_3_limite), tetoInssCents, inssCfg.faixa_4_aliquota],
  ];

  const inssFaixas = [];
  let rawTotalScale5 = 0n;
  for (const [faixaNum, pisoAntCents, tetoFaixaCents, aliqStr] of limites) {
    if (baseInssCents <= pisoAntCents) {
      break;
    }
    const capCents = baseInssCents < tetoFaixaCents ? baseInssCents : tetoFaixaCents;
    const baseFaixaCents = capCents - pisoAntCents;
    const aliqMilli = toScaled(aliqStr, 3);
    const rawFaixaScale5 = baseFaixaCents * aliqMilli;
    rawTotalScale5 += rawFaixaScale5;
    inssFaixas.push({
      faixa: faixaNum,
      aliquota_percentual: fromCents(aliqMilli * 10n),
      base_na_faixa: fromCents(baseFaixaCents),
      contribuicao: fromCents(divHalfUpBigInt(rawFaixaScale5, 1000n)),
    });
  }
  const inssCents = divHalfUpBigInt(rawTotalScale5, 1000n);
  return {
    inssCents,
    inssAliqEfetiva: percentFromCents(inssCents, brutoCents),
    inssNoTeto,
    inssFaixas,
  };
}

export function computeIrrf2026(
  rendimentoCents,
  inssDedutivelCents,
  numeroDependentes,
  pensaoCents,
  outrasLegaisCents,
  irrfCfg,
) {
  const deducaoDepsCents = BigInt(numeroDependentes) * toCents(irrfCfg.deducao_por_dependente);
  const deducoesLegaisCents =
    inssDedutivelCents + deducaoDepsCents + pensaoCents + outrasLegaisCents;
  const descontoSimplificadoCents = toCents(irrfCfg.desconto_simplificado_mensal);

  let metodoDeducao;
  let deducaoAplicadaCents;
  if (descontoSimplificadoCents > deducoesLegaisCents) {
    metodoDeducao = "simplificado";
    deducaoAplicadaCents = descontoSimplificadoCents;
  } else {
    metodoDeducao = "legal";
    deducaoAplicadaCents = deducoesLegaisCents;
  }

  const baseCalculoCents =
    rendimentoCents > deducaoAplicadaCents ? rendimentoCents - deducaoAplicadaCents : 0n;

  let irrfAliqStr;
  let irrfDedStr;
  if (baseCalculoCents <= toCents(irrfCfg.faixa_1_limite)) {
    irrfAliqStr = irrfCfg.faixa_1_aliquota;
    irrfDedStr = irrfCfg.faixa_1_deducao;
  } else if (baseCalculoCents <= toCents(irrfCfg.faixa_2_limite)) {
    irrfAliqStr = irrfCfg.faixa_2_aliquota;
    irrfDedStr = irrfCfg.faixa_2_deducao;
  } else if (baseCalculoCents <= toCents(irrfCfg.faixa_3_limite)) {
    irrfAliqStr = irrfCfg.faixa_3_aliquota;
    irrfDedStr = irrfCfg.faixa_3_deducao;
  } else if (baseCalculoCents <= toCents(irrfCfg.faixa_4_limite)) {
    irrfAliqStr = irrfCfg.faixa_4_aliquota;
    irrfDedStr = irrfCfg.faixa_4_deducao;
  } else {
    irrfAliqStr = irrfCfg.faixa_5_aliquota;
    irrfDedStr = irrfCfg.faixa_5_deducao;
  }

  const irrfAliqMilli = toScaled(irrfAliqStr, 3);
  const irrfAliqMarginalPct = fromCents(irrfAliqMilli * 10n);
  const irrfDedCents = toCents(irrfDedStr);
  const rawTabelaCents = divHalfUpBigInt(
    baseCalculoCents * irrfAliqMilli - irrfDedCents * 1000n,
    1000n,
  );
  const irrfTabelaCents = rawTabelaCents > 0n ? rawTabelaCents : 0n;

  const limIsencaoCents = toCents(irrfCfg.reducao_isencao_limite_rendimento);
  const limGradualCents = toCents(irrfCfg.reducao_gradual_limite_rendimento);

  let reducaoFaixa;
  let reducaoPotencialCents;
  if (rendimentoCents <= limIsencaoCents) {
    reducaoFaixa = "isencao_total";
    reducaoPotencialCents = toCents(irrfCfg.reducao_isencao_teto);
  } else if (rendimentoCents <= limGradualCents) {
    reducaoFaixa = "reducao_gradual";
    const fator = parseDecimalParts(irrfCfg.reducao_gradual_fator);
    const denom = 10n ** BigInt(fator.scale);
    const rawRedCents = divHalfUpBigInt(
      toCents(irrfCfg.reducao_gradual_constante) * denom - rendimentoCents * fator.intVal,
      denom,
    );
    reducaoPotencialCents = rawRedCents > 0n ? rawRedCents : 0n;
  } else {
    reducaoFaixa = "sem_reducao";
    reducaoPotencialCents = 0n;
  }

  const reducaoAplicadaCents =
    irrfTabelaCents < reducaoPotencialCents ? irrfTabelaCents : reducaoPotencialCents;
  const irrfDevidoCents = irrfTabelaCents - reducaoAplicadaCents;
  return {
    deducoesLegaisCents,
    descontoSimplificadoCents,
    metodoDeducao,
    deducaoAplicadaCents,
    baseCalculoCents,
    irrfAliqMarginalPct,
    irrfDedStr,
    irrfTabelaCents,
    reducaoFaixa,
    reducaoAplicadaCents,
    irrfDevidoCents,
    irrfAliqEfetiva: percentFromCents(irrfDevidoCents, rendimentoCents),
  };
}

export function evaluateSalarioLiquido(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const inssCfg = params.inss_contribuicao;
  const irrfCfg = params.irrf;

  const brutoCents = parsePositiveCentsRequired(rawInput.salario_bruto, "Salário bruto");
  const numeroDependentes = toIntInRange(rawInput.numero_dependentes, 0, 0, 30, "Número de dependentes");

  const pensaoCents = parseNonNegativeCents(rawInput.pensao_alimenticia, "0.00", "Pensão alimentícia");
  const outrasLegaisCents = parseNonNegativeCents(
    rawInput.outras_deducoes_legais,
    "0.00",
    "Outras deduções legais",
  );
  const outrosFolhaCents = parseNonNegativeCents(
    rawInput.outros_descontos_folha,
    "0.00",
    "Outros descontos",
  );

  const hasManualInss =
    rawInput.inss_manual !== undefined &&
    rawInput.inss_manual !== null &&
    String(rawInput.inss_manual).trim() !== "";
  let inssManualCents = null;
  if (hasManualInss) {
    inssManualCents = toCents(rawInput.inss_manual);
    if (inssManualCents < 0n) {
      throw new Error("INSS manual não pode ser negativo.");
    }
  }

  let inssFaixas;
  let inssDescontadoCents;
  let inssNoTeto;
  let inssAliqEfetiva;

  if (inssManualCents !== null) {
    inssDescontadoCents = inssManualCents;
    inssNoTeto = false;
    inssFaixas = [];
    inssAliqEfetiva = percentFromCents(inssDescontadoCents, brutoCents);
  } else {
    const inssRes = computeInssProgressivo(brutoCents, inssCfg);
    inssDescontadoCents = inssRes.inssCents;
    inssNoTeto = inssRes.inssNoTeto;
    inssFaixas = inssRes.inssFaixas;
    inssAliqEfetiva = inssRes.inssAliqEfetiva;
  }

  const irrf = computeIrrf2026(
    brutoCents,
    inssDescontadoCents,
    numeroDependentes,
    pensaoCents,
    outrasLegaisCents,
    irrfCfg,
  );
  const economiaAnualCents = irrf.reducaoAplicadaCents * 13n;

  const fgtsDepositoCents = mulDecimalHalfUp(brutoCents, inssCfg.fgts_aliquota);
  const outrosDescontosCents = pensaoCents + outrosFolhaCents;
  const totalDescontosCents = inssDescontadoCents + irrf.irrfDevidoCents + outrosDescontosCents;

  const benCfg = params.inss_beneficios;
  const dependentesSf = toIntInRange(
    rawInput.dependentes_salario_familia,
    0,
    0,
    30,
    "Dependentes Salário-Família",
  );
  const sfLimiteCents = toCents(benCfg.salario_familia_limite_renda);
  const sfCotaCents = toCents(benCfg.salario_familia_cota);
  let salarioFamiliaElegivel = false;
  let salarioFamiliaCotas = 0;
  let salarioFamiliaValorCents = 0n;
  if (dependentesSf > 0 && brutoCents <= sfLimiteCents) {
    salarioFamiliaElegivel = true;
    salarioFamiliaCotas = dependentesSf;
    salarioFamiliaValorCents = sfCotaCents * BigInt(dependentesSf);
  }

  const rawLiqPlusSf = brutoCents - totalDescontosCents + salarioFamiliaValorCents;
  const salarioLiquidoCents = rawLiqPlusSf > 0n ? rawLiqPlusSf : 0n;

  const alerts = [];
  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: faixas de INSS e IRRF aguardam " +
        "atualização oficial de janeiro.",
    );
  }
  if (inssManualCents !== null) {
    alerts.push(
      `INSS informado manualmente (${formatBrlFromCents(inssDescontadoCents)}) em vez do cálculo ` +
        "progressivo automático.",
    );
  } else if (inssNoTeto) {
    alerts.push(
      `Salário bruto acima do teto do RGPS (${formatBrlStr(inssCfg.faixa_4_limite)}): ` +
        `desconto do INSS limitado a ${formatBrlFromCents(inssDescontadoCents)}.`,
    );
  }
  if (irrf.reducaoFaixa === "isencao_total" && irrf.reducaoAplicadaCents > 0n) {
    alerts.push(
      "Isenção total de IRRF pela Lei nº 15.270/2025 (rendimento bruto até " +
        `${formatBrlStr(irrfCfg.reducao_isencao_limite_rendimento)}): redução de ` +
        `${formatBrlFromCents(irrf.reducaoAplicadaCents)} zera o imposto.`,
    );
  } else if (irrf.reducaoFaixa === "reducao_gradual" && irrf.reducaoAplicadaCents > 0n) {
    alerts.push(
      "Redução gradual da Lei nº 15.270/2025 aplicada sobre rendimentos de " +
        `${formatBrlStr(irrfCfg.reducao_isencao_limite_rendimento)} a ` +
        `${formatBrlStr(irrfCfg.reducao_gradual_limite_rendimento)}: desconto de ` +
        `${formatBrlFromCents(irrf.reducaoAplicadaCents)} no IRRF.`,
    );
  }
  if (irrf.metodoDeducao === "simplificado") {
    alerts.push(
      `Desconto simplificado mensal (${formatBrlFromCents(irrf.descontoSimplificadoCents)}) superou as ` +
        `deduções legais (${formatBrlFromCents(irrf.deducoesLegaisCents)}) e foi aplicado automaticamente.`,
    );
  } else {
    alerts.push(
      `Deduções legais (${formatBrlFromCents(irrf.deducoesLegaisCents)}) superaram o desconto ` +
        `simplificado (${formatBrlFromCents(irrf.descontoSimplificadoCents)}) e foram aplicadas na base do IRRF.`,
    );
  }
  if (salarioFamiliaElegivel) {
    alerts.push(
      `Salário-Família elegível (${dependentesSf} cota(s) de ${formatBrlFromCents(sfCotaCents)}): ` +
        `+${formatBrlFromCents(salarioFamiliaValorCents)} acrescidos ao salário líquido ` +
        `(isento de INSS e IRRF).`,
    );
  } else if (dependentesSf > 0) {
    alerts.push(
      `Salário bruto (${formatBrlFromCents(brutoCents)}) excede o limite de ` +
        `${formatBrlFromCents(sfLimiteCents)} para recebimento de Salário-Família.`,
    );
  }

  const inssAudit =
    inssManualCents !== null
      ? `INSS manual considerado na folha: ${formatBrlFromCents(inssDescontadoCents)} ` +
        `(${inssAliqEfetiva}% efetiva).`
      : `INSS progressivo (teto ${formatBrlStr(inssCfg.faixa_4_limite)}): ` +
        `${formatBrlFromCents(inssDescontadoCents)} (${inssAliqEfetiva}% efetiva).`;

  const auditTrail = [
    `Salário bruto informado: ${formatBrlFromCents(brutoCents)}.`,
    inssAudit,
    `Deduções legais (${formatBrlFromCents(irrf.deducoesLegaisCents)}) vs. desconto simplificado ` +
      `(${formatBrlFromCents(irrf.descontoSimplificadoCents)}) -> aplicado método ${irrf.metodoDeducao}: ` +
      `${formatBrlFromCents(irrf.deducaoAplicadaCents)}.`,
    `Base de cálculo IRRF: ${formatBrlFromCents(irrf.baseCalculoCents)} -> tabela progressiva ` +
      `(${irrf.irrfAliqMarginalPct}%): ${formatBrlFromCents(irrf.irrfTabelaCents)}.`,
    `Redução Lei nº 15.270/2025 (${irrf.reducaoFaixa}) sobre bruto ${formatBrlFromCents(brutoCents)}: ` +
      `-${formatBrlFromCents(irrf.reducaoAplicadaCents)} -> IRRF devido: ${formatBrlFromCents(irrf.irrfDevidoCents)} ` +
      `(${irrf.irrfAliqEfetiva}% efetiva).`,
    `Total descontos: ${formatBrlFromCents(totalDescontosCents)} -> Salário líquido: ` +
      `${formatBrlFromCents(salarioLiquidoCents)} (FGTS patronal 8% informativo: ${formatBrlFromCents(fgtsDepositoCents)}).`,
  ];
  if (salarioFamiliaElegivel) {
    auditTrail.push(
      `Salário-Família (limite ${formatBrlFromCents(sfLimiteCents)}): ` +
        `+${formatBrlFromCents(salarioFamiliaValorCents)} (${dependentesSf} cota(s)).`,
    );
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    salario_bruto: fromCents(brutoCents),
    inss_descontado: fromCents(inssDescontadoCents),
    inss_aliquota_efetiva_percentual: inssAliqEfetiva,
    inss_no_teto: inssNoTeto,
    inss_faixas: inssFaixas,
    deducoes_legais_total: fromCents(irrf.deducoesLegaisCents),
    desconto_simplificado: fromCents(irrf.descontoSimplificadoCents),
    metodo_deducao: irrf.metodoDeducao,
    deducao_aplicada: fromCents(irrf.deducaoAplicadaCents),
    base_calculo_irrf: fromCents(irrf.baseCalculoCents),
    irrf_aliquota_marginal_percentual: irrf.irrfAliqMarginalPct,
    irrf_parcela_deduzir: irrf.irrfDedStr,
    irrf_tabela_progressiva: fromCents(irrf.irrfTabelaCents),
    reducao_lei_15270_faixa: irrf.reducaoFaixa,
    reducao_lei_15270_aplicada: fromCents(irrf.reducaoAplicadaCents),
    irrf_devido: fromCents(irrf.irrfDevidoCents),
    irrf_aliquota_efetiva_percentual: irrf.irrfAliqEfetiva,
    economia_anual_lei_15270: fromCents(economiaAnualCents),
    fgts_deposito_empregador: fromCents(fgtsDepositoCents),
    outros_descontos: fromCents(outrosDescontosCents),
    total_descontos: fromCents(totalDescontosCents),
    salario_familia_elegivel: salarioFamiliaElegivel,
    salario_familia_cotas: salarioFamiliaCotas,
    salario_familia_valor: fromCents(salarioFamiliaValorCents),
    salario_liquido: fromCents(salarioLiquidoCents),
    alerts,
    legal_basis: [inssCfg.legal_basis, irrfCfg.legal_basis],
    audit_trail: auditTrail,
  };
}

// ---------------------------------------------------------------------------
// 8. Rescisão CLT, Férias com Abono Pecuniário e 13º Salário (2026/2027)
// ---------------------------------------------------------------------------

const VALID_RESCISAO_TIPOS = new Set([
  "sem_justa_causa",
  "pedido_demissao",
  "justa_causa",
  "acordo_mutuo",
  "termino_contrato_prazo",
]);

const VALID_AVISO_MODES = new Set(["indenizado", "trabalhado", "dispensado", "nao_cumprido"]);

export function evaluateRescisaoClt(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const inssCfg = params.inss_contribuicao;
  const irrfCfg = params.irrf;

  const brutoCents = parsePositiveCentsRequired(rawInput.salario_bruto, "Salário bruto");
  const tipoRescisao = rawInput.tipo_rescisao ?? "sem_justa_causa";
  if (!VALID_RESCISAO_TIPOS.has(tipoRescisao)) {
    throw new Error(`Modalidade de rescisão inválida: '${tipoRescisao}'.`);
  }
  const avisoPrevio = rawInput.aviso_previo ?? "indenizado";
  if (!VALID_AVISO_MODES.has(avisoPrevio)) {
    throw new Error(`Regime de aviso prévio inválido: '${avisoPrevio}'.`);
  }

  const diasTrabalhados = toIntInRange(rawInput.dias_trabalhados_no_mes, 15, 0, 31, "Dias trabalhados");
  const anosEmpresa = toIntInRange(rawInput.anos_completos_empresa, 2, 0, 60, "Anos na empresa");
  const meses13 = toIntInRange(rawInput.meses_trabalhados_no_ano, 6, 0, 12, "Meses de 13º no ano");
  const feriasVencidasPeriodos = toIntInRange(
    rawInput.ferias_vencidas_periodos,
    0,
    0,
    3,
    "Períodos de férias vencidas",
  );
  const mesesFeriasProp = toIntInRange(
    rawInput.meses_ferias_proporcionais,
    6,
    0,
    12,
    "Meses de férias proporcionais",
  );
  const saldoFgtsCents = parseNonNegativeCents(rawInput.saldo_fgts, "0.00", "Saldo FGTS");
  const numeroDependentes = toIntInRange(rawInput.numero_dependentes, 0, 0, 30, "Número de dependentes");
  const pensaoCents = parseNonNegativeCents(rawInput.pensao_alimenticia, "0.00", "Pensão alimentícia");
  const adiant13SolCents = parseNonNegativeCents(
    rawInput.adiantamento_13_recebido,
    "0.00",
    "Adiantamento de 13º",
  );
  const incluirProjecao = Boolean(rawInput.incluir_projecao_aviso_previo ?? true);

  const alerts = [];
  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: faixas de INSS e IRRF aguardam " +
        "atualização oficial de janeiro.",
    );
  }

  // 1) Saldo de salário
  const saldoSalarioCents = divHalfUpBigInt(brutoCents * BigInt(diasTrabalhados), 30n);

  // 2) Aviso prévio (Lei nº 12.506/2011; CLT art. 484-A e art. 487)
  let diasAvisoLei;
  if (tipoRescisao === "sem_justa_causa" || tipoRescisao === "acordo_mutuo") {
    diasAvisoLei = Math.min(90, 30 + 3 * anosEmpresa);
  } else if (tipoRescisao === "pedido_demissao") {
    diasAvisoLei = 30;
  } else {
    diasAvisoLei = 0;
  }

  let avisoIndenizadoCents = 0n;
  let descontoAvisoCents = 0n;
  let avosProjecao = 0;

  if (tipoRescisao === "sem_justa_causa" && avisoPrevio === "indenizado") {
    avisoIndenizadoCents = divHalfUpBigInt(brutoCents * BigInt(diasAvisoLei), 30n);
    if (incluirProjecao) {
      avosProjecao = Math.floor(diasAvisoLei / 30);
    }
  } else if (tipoRescisao === "acordo_mutuo" && avisoPrevio === "indenizado") {
    const avisoIntegralCents = divHalfUpBigInt(brutoCents * BigInt(diasAvisoLei), 30n);
    avisoIndenizadoCents = divHalfUpBigInt(avisoIntegralCents, 2n);
    if (incluirProjecao) {
      avosProjecao = Math.floor(diasAvisoLei / 30);
    }
    alerts.push(
      "Acordo mútuo (CLT art. 484-A): aviso prévio indenizado pago pela metade (50%), " +
        "multa FGTS de 20% e saque limitado a 80% da conta vinculada.",
    );
  } else if (tipoRescisao === "pedido_demissao" && avisoPrevio === "nao_cumprido") {
    descontoAvisoCents = brutoCents;
    alerts.push(
      "Pedido de demissão sem cumprimento de aviso prévio: aplicado desconto legal de " +
        `1 salário (${formatBrlFromCents(descontoAvisoCents)}, CLT art. 487, par. 2º).`,
    );
  } else if (tipoRescisao === "acordo_mutuo") {
    alerts.push(
      "Acordo mútuo (CLT art. 484-A): multa FGTS de 20% e saque de até 80% do FGTS, " +
        "sem direito ao Seguro-Desemprego.",
    );
  }

  // 3) 13º proporcional
  let decimoAvos;
  let decimoPropCents;
  if (tipoRescisao === "justa_causa") {
    decimoAvos = 0;
    decimoPropCents = 0n;
  } else {
    const rawDecimoAvos = meses13 + avosProjecao;
    if (rawDecimoAvos > 12) {
      alerts.push(
        `Soma de 13º (${meses13}) + projeção do aviso (${avosProjecao}) excede 12 avos e foi limitada a 12/12 no ano-calendário.`,
      );
    }
    decimoAvos = Math.min(12, rawDecimoAvos);
    decimoPropCents = divHalfUpBigInt(brutoCents * BigInt(decimoAvos), 12n);
  }

  // 4) Férias vencidas e proporcionais + 1/3
  const feriasVencidasCents = brutoCents * BigInt(feriasVencidasPeriodos);
  const tercoFeriasVencidasCents = divHalfUpBigInt(feriasVencidasCents, 3n);

  let feriasPropAvos;
  let feriasPropCents;
  let tercoFeriasPropCents;
  if (tipoRescisao === "justa_causa") {
    feriasPropAvos = 0;
    feriasPropCents = 0n;
    tercoFeriasPropCents = 0n;
    alerts.push(
      "Dispensa por justa causa (CLT art. 482): assegura apenas saldo de salário e " +
        "eventuais férias vencidas + 1/3 (sem 13º proporcional, férias proporcionais, " +
        "multa FGTS ou Seguro-Desemprego).",
    );
  } else {
    const rawFeriasAvos = mesesFeriasProp + avosProjecao;
    if (rawFeriasAvos > 12) {
      alerts.push(
        `Férias proporcionais (${mesesFeriasProp}) + projeção do aviso (${avosProjecao}) ultrapassa 12/12 avos: considere registrar 1 período adicional em férias vencidas se completar novo período aquisitivo.`,
      );
    }
    feriasPropAvos = Math.min(12, rawFeriasAvos);
    feriasPropCents = divHalfUpBigInt(brutoCents * BigInt(feriasPropAvos), 12n);
    tercoFeriasPropCents = divHalfUpBigInt(feriasPropCents, 3n);
  }

  // 5) Tributação separada: Saldo vs 13º proporcional
  const inssSaldoCents = computeInssProgressivo(saldoSalarioCents, inssCfg).inssCents;
  const irrfSaldoCents = computeIrrf2026(
    saldoSalarioCents,
    inssSaldoCents,
    numeroDependentes,
    pensaoCents,
    0n,
    irrfCfg,
  ).irrfDevidoCents;

  const inss13Cents = computeInssProgressivo(decimoPropCents, inssCfg).inssCents;
  const irrf13Cents = computeIrrf2026(
    decimoPropCents,
    inss13Cents,
    numeroDependentes,
    0n,
    0n,
    irrfCfg,
  ).irrfDevidoCents;

  if (adiant13SolCents > decimoPropCents) {
    alerts.push(
      `Adiantamento de 13º informado (${formatBrlFromCents(adiant13SolCents)}) supera o 13º ` +
        `proporcional devido (${formatBrlFromCents(decimoPropCents)}); desconto limitado ao bruto do 13º.`,
    );
  }
  const descontoAdiant13Cents =
    decimoPropCents < adiant13SolCents ? decimoPropCents : adiant13SolCents;

  const totalProventosCents =
    saldoSalarioCents +
    avisoIndenizadoCents +
    decimoPropCents +
    feriasVencidasCents +
    tercoFeriasVencidasCents +
    feriasPropCents +
    tercoFeriasPropCents;
  const totalDescontosCents =
    inssSaldoCents +
    irrfSaldoCents +
    inss13Cents +
    irrf13Cents +
    descontoAvisoCents +
    descontoAdiant13Cents;
  const liquidoTrctCents =
    totalProventosCents > totalDescontosCents ? totalProventosCents - totalDescontosCents : 0n;

  // 6) FGTS rescisório + Multa + Seguro-Desemprego
  const fgtsBaseCents = saldoSalarioCents + decimoPropCents + avisoIndenizadoCents;
  const fgtsDepositoRescisaoCents = mulDecimalHalfUp(fgtsBaseCents, inssCfg.fgts_aliquota);
  const baseMultaFgtsCents = saldoFgtsCents + fgtsDepositoRescisaoCents;

  let multaRatio;
  let fgtsSaquePermitido;
  let fgtsSaquePct;
  let direitoSd;
  if (tipoRescisao === "sem_justa_causa") {
    multaRatio = "0.40";
    fgtsSaquePermitido = true;
    fgtsSaquePct = 100;
    direitoSd = true;
  } else if (tipoRescisao === "acordo_mutuo") {
    multaRatio = "0.20";
    fgtsSaquePermitido = true;
    fgtsSaquePct = 80;
    direitoSd = false;
  } else if (tipoRescisao === "termino_contrato_prazo") {
    multaRatio = "0.00";
    fgtsSaquePermitido = true;
    fgtsSaquePct = 100;
    direitoSd = false;
  } else {
    multaRatio = "0.00";
    fgtsSaquePermitido = false;
    fgtsSaquePct = 0;
    direitoSd = false;
  }

  const fgtsMultaAliqPctStr = fromCents(toCents(multaRatio) * 100n);
  const fgtsMultaRescisoriaCents = mulDecimalHalfUp(baseMultaFgtsCents, multaRatio);
  const fgtsContaTotalCents = baseMultaFgtsCents + fgtsMultaRescisoriaCents;
  const fgtsTotalSaqueCents = fgtsSaquePermitido
    ? divHalfUpBigInt(fgtsContaTotalCents * BigInt(fgtsSaquePct), 100n)
    : 0n;
  const totalGeralCents = liquidoTrctCents + fgtsTotalSaqueCents;

  const feriasTotalTrctCents =
    feriasVencidasCents + tercoFeriasVencidasCents + feriasPropCents + tercoFeriasPropCents;

  const auditTrail = [
    `Modalidade: ${tipoRescisao} | Aviso: ${avisoPrevio} (${diasAvisoLei}d Lei 12.506, +${avosProjecao} avo(s)).`,
    `Proventos TRCT: Saldo ${formatBrlFromCents(saldoSalarioCents)} + Aviso ind. ` +
      `${formatBrlFromCents(avisoIndenizadoCents)} + 13º (${decimoAvos}/12) ${formatBrlFromCents(decimoPropCents)} + ` +
      `Férias c/ 1/3 ${formatBrlFromCents(feriasTotalTrctCents)} = ${formatBrlFromCents(totalProventosCents)}.`,
    `Descontos TRCT separados: Saldo (${formatBrlFromCents(inssSaldoCents)} / ` +
      `${formatBrlFromCents(irrfSaldoCents)}) + 13º (${formatBrlFromCents(inss13Cents)} / ${formatBrlFromCents(irrf13Cents)}) + ` +
      `Aviso/Adiant. ${formatBrlFromCents(descontoAvisoCents + descontoAdiant13Cents)} ` +
      `= ${formatBrlFromCents(totalDescontosCents)}.`,
    `Líquido TRCT: ${formatBrlFromCents(liquidoTrctCents)} | FGTS mês ` +
      `${formatBrlFromCents(fgtsDepositoRescisaoCents)} + Multa (${fgtsMultaAliqPctStr}%): ` +
      `${formatBrlFromCents(fgtsMultaRescisoriaCents)} | Saque FGTS: ` +
      `${formatBrlFromCents(fgtsTotalSaqueCents)} -> Total geral: ${formatBrlFromCents(totalGeralCents)}.`,
  ];

  const legalBasis = [
    "CLT (arts. 477, 482, 484-A e 487) e Lei nº 12.506/2011 (aviso prévio proporcional até 90 dias)",
    "Lei nº 8.036/1990 (FGTS 8% e multa de 40%/20%) e Súmula 305 TST",
    inssCfg.legal_basis,
    irrfCfg.legal_basis,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    tipo_rescisao: tipoRescisao,
    aviso_previo_dias_lei_12506: diasAvisoLei,
    avos_projecao_aviso: avosProjecao,
    saldo_salario: fromCents(saldoSalarioCents),
    aviso_previo_indenizado: fromCents(avisoIndenizadoCents),
    desconto_aviso_previo: fromCents(descontoAvisoCents),
    decimo_terceiro_avos: decimoAvos,
    decimo_terceiro_proporcional: fromCents(decimoPropCents),
    ferias_vencidas: fromCents(feriasVencidasCents),
    terco_ferias_vencidas: fromCents(tercoFeriasVencidasCents),
    ferias_proporcionais_avos: feriasPropAvos,
    ferias_proporcionais: fromCents(feriasPropCents),
    terco_ferias_proporcionais: fromCents(tercoFeriasPropCents),
    total_proventos_trct: fromCents(totalProventosCents),
    inss_sobre_saldo_salario: fromCents(inssSaldoCents),
    irrf_sobre_saldo_salario: fromCents(irrfSaldoCents),
    inss_sobre_decimo_terceiro: fromCents(inss13Cents),
    irrf_sobre_decimo_terceiro: fromCents(irrf13Cents),
    desconto_adiantamento_13: fromCents(descontoAdiant13Cents),
    total_descontos_trct: fromCents(totalDescontosCents),
    liquido_rescisao_trct: fromCents(liquidoTrctCents),
    fgts_deposito_rescisao: fromCents(fgtsDepositoRescisaoCents),
    fgts_multa_aliquota_percentual: fgtsMultaAliqPctStr,
    fgts_multa_rescisoria: fromCents(fgtsMultaRescisoriaCents),
    fgts_saque_permitido: fgtsSaquePermitido,
    fgts_saque_percentual: fgtsSaquePct,
    fgts_total_estimado_saque: fromCents(fgtsTotalSaqueCents),
    total_geral_com_fgts: fromCents(totalGeralCents),
    direito_seguro_desemprego: direitoSd,
    alerts,
    legal_basis: legalBasis,
    audit_trail: auditTrail,
  };
}

export function evaluateFerias(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const inssCfg = params.inss_contribuicao;
  const irrfCfg = params.irrf;

  const brutoCents = parsePositiveCentsRequired(rawInput.salario_bruto, "Salário bruto");
  const variaveisCents = parseNonNegativeCents(rawInput.media_variaveis, "0.00", "Média de variáveis");
  const diasGozo = toIntInRange(rawInput.dias_gozo, 30, 5, 30, "Dias de gozo");
  const diasAbono = toIntInRange(rawInput.dias_abono_pecuniario, 0, 0, 10, "Dias de abono");
  if (diasGozo + diasAbono > 30) {
    throw new Error("A soma de dias_gozo e dias_abono_pecuniario não pode ultrapassar 30 dias.");
  }
  const adiantar13 = Boolean(rawInput.adiantar_primeira_parcela_13 ?? false);
  const numeroDependentes = toIntInRange(rawInput.numero_dependentes, 0, 0, 30, "Número de dependentes");
  const pensaoCents = parseNonNegativeCents(rawInput.pensao_alimenticia, "0.00", "Pensão alimentícia");
  const outrasLegaisCents = parseNonNegativeCents(
    rawInput.outras_deducoes_legais,
    "0.00",
    "Outras deduções legais",
  );

  const remuneracaoBaseCents = brutoCents + variaveisCents;
  const alerts = [];
  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: faixas de INSS e IRRF aguardam " +
        "atualização oficial de janeiro.",
    );
  }

  const valorFeriasGozadasCents = divHalfUpBigInt(remuneracaoBaseCents * BigInt(diasGozo), 30n);
  const tercoFeriasGozadasCents = divHalfUpBigInt(valorFeriasGozadasCents, 3n);
  const baseTributavelCents = valorFeriasGozadasCents + tercoFeriasGozadasCents;

  const valorAbonoCents = divHalfUpBigInt(remuneracaoBaseCents * BigInt(diasAbono), 30n);
  const tercoAbonoCents = divHalfUpBigInt(valorAbonoCents, 3n);
  const totalAbonoIsentoCents = valorAbonoCents + tercoAbonoCents;
  if (diasAbono > 0) {
    alerts.push(
      `Abono pecuniário (${diasAbono}d) e seu terço constitucional ` +
        `(${formatBrlFromCents(totalAbonoIsentoCents)}) são isentos de INSS e IRRF (CLT art. 143/144).`,
    );
  }

  const adiantamento13Cents = adiantar13 ? divHalfUpBigInt(remuneracaoBaseCents, 2n) : 0n;
  if (adiantamento13Cents > 0n) {
    alerts.push(
      `Adiantamento de 1ª parcela do 13º (${formatBrlFromCents(adiantamento13Cents)}) não sofre ` +
        "desconto de INSS ou IRRF nas férias; os tributos incidem sobre o 13º na 2ª parcela.",
    );
  }

  const totalBrutoCents = baseTributavelCents + totalAbonoIsentoCents + adiantamento13Cents;
  const inssDescontadoCents = computeInssProgressivo(baseTributavelCents, inssCfg).inssCents;
  const irrf = computeIrrf2026(
    baseTributavelCents,
    inssDescontadoCents,
    numeroDependentes,
    pensaoCents,
    outrasLegaisCents,
    irrfCfg,
  );
  const totalDescontosCents = inssDescontadoCents + irrf.irrfDevidoCents + pensaoCents;
  const valorLiquidoCents =
    totalBrutoCents > totalDescontosCents ? totalBrutoCents - totalDescontosCents : 0n;

  const auditTrail = [
    `Remuneração base: ${formatBrlFromCents(remuneracaoBaseCents)} | Férias (${diasGozo}d) ` +
      `${formatBrlFromCents(valorFeriasGozadasCents)} + 1/3 ${formatBrlFromCents(tercoFeriasGozadasCents)} ` +
      `= Base tributável ${formatBrlFromCents(baseTributavelCents)}.`,
    `Abono pecuniário (${diasAbono}d c/ 1/3 isento): ` +
      `${formatBrlFromCents(totalAbonoIsentoCents)} | Adiant. 13º: ${formatBrlFromCents(adiantamento13Cents)} -> ` +
      `Total bruto: ${formatBrlFromCents(totalBrutoCents)}.`,
    `INSS ${formatBrlFromCents(inssDescontadoCents)} + IRRF (${irrf.metodoDeducao}, ` +
      `redução -${formatBrlFromCents(irrf.reducaoAplicadaCents)}) ` +
      `${formatBrlFromCents(irrf.irrfDevidoCents)} + Pensão ${formatBrlFromCents(pensaoCents)} ` +
      `= Líquido férias: ${formatBrlFromCents(valorLiquidoCents)}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    remuneracao_base: fromCents(remuneracaoBaseCents),
    dias_gozo: diasGozo,
    dias_abono_pecuniario: diasAbono,
    valor_ferias_gozadas: fromCents(valorFeriasGozadasCents),
    terco_ferias_gozadas: fromCents(tercoFeriasGozadasCents),
    base_tributavel: fromCents(baseTributavelCents),
    valor_abono_pecuniario: fromCents(valorAbonoCents),
    terco_abono_pecuniario: fromCents(tercoAbonoCents),
    total_abono_isento: fromCents(totalAbonoIsentoCents),
    adiantamento_primeira_parcela_13: fromCents(adiantamento13Cents),
    total_bruto: fromCents(totalBrutoCents),
    inss_descontado: fromCents(inssDescontadoCents),
    metodo_deducao_irrf: irrf.metodoDeducao,
    base_calculo_irrf: fromCents(irrf.baseCalculoCents),
    irrf_tabela_progressiva: fromCents(irrf.irrfTabelaCents),
    reducao_lei_15270_aplicada: fromCents(irrf.reducaoAplicadaCents),
    irrf_devido: fromCents(irrf.irrfDevidoCents),
    pensao_alimenticia: fromCents(pensaoCents),
    total_descontos: fromCents(totalDescontosCents),
    valor_liquido: fromCents(valorLiquidoCents),
    alerts,
    legal_basis: [
      "CLT (arts. 129 a 145) e CF/1988 art. 7º, XVII (adicional de 1/3); Súmula 386 STJ",
      inssCfg.legal_basis,
      irrfCfg.legal_basis,
    ],
    audit_trail: auditTrail,
  };
}

export function evaluateDecimoTerceiro(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const inssCfg = params.inss_contribuicao;
  const irrfCfg = params.irrf;

  const brutoCents = parsePositiveCentsRequired(rawInput.salario_bruto, "Salário bruto");
  const variaveisCents = parseNonNegativeCents(rawInput.media_variaveis, "0.00", "Média de variáveis");
  const mesesTrabalhados = toIntInRange(rawInput.meses_trabalhados, 12, 1, 12, "Meses trabalhados");
  const numeroDependentes = toIntInRange(rawInput.numero_dependentes, 0, 0, 30, "Número de dependentes");
  const pensaoCents = parseNonNegativeCents(rawInput.pensao_alimenticia, "0.00", "Pensão alimentícia");
  const outrasLegaisCents = parseNonNegativeCents(
    rawInput.outras_deducoes_legais,
    "0.00",
    "Outras deduções legais",
  );

  const remuneracaoBaseCents = brutoCents + variaveisCents;
  const alerts = [];
  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: faixas de INSS e IRRF aguardam " +
        "atualização oficial de janeiro.",
    );
  }

  const valorBrutoTotalCents = divHalfUpBigInt(
    remuneracaoBaseCents * BigInt(mesesTrabalhados),
    12n,
  );
  const hasAdiantamento =
    rawInput.adiantamento_ja_recebido !== undefined &&
    rawInput.adiantamento_ja_recebido !== null &&
    String(rawInput.adiantamento_ja_recebido).trim() !== "";
  const primeiraParcelaCents = hasAdiantamento
    ? parseNonNegativeCents(rawInput.adiantamento_ja_recebido, "0.00", "Adiantamento já recebido")
    : divHalfUpBigInt(valorBrutoTotalCents, 2n);

  const inssDescontadoCents = computeInssProgressivo(valorBrutoTotalCents, inssCfg).inssCents;
  const irrf = computeIrrf2026(
    valorBrutoTotalCents,
    inssDescontadoCents,
    numeroDependentes,
    pensaoCents,
    outrasLegaisCents,
    irrfCfg,
  );
  const totalDescontosCents = inssDescontadoCents + irrf.irrfDevidoCents + pensaoCents;
  const valorLiquidoTotalCents =
    valorBrutoTotalCents > totalDescontosCents ? valorBrutoTotalCents - totalDescontosCents : 0n;

  if (primeiraParcelaCents > valorLiquidoTotalCents) {
    alerts.push(
      `Adiantamento da 1ª parcela (${formatBrlFromCents(primeiraParcelaCents)}) supera o líquido ` +
        `total apurado (${formatBrlFromCents(valorLiquidoTotalCents)}); 2ª parcela ajustada para R$ 0,00.`,
    );
  }
  const segundaParcelaLiquidaCents =
    valorLiquidoTotalCents > primeiraParcelaCents
      ? valorLiquidoTotalCents - primeiraParcelaCents
      : 0n;
  const fgtsTotalCents = mulDecimalHalfUp(valorBrutoTotalCents, inssCfg.fgts_aliquota);

  if (irrf.reducaoAplicadaCents > 0n) {
    alerts.push(
      `Redução Lei nº 15.270/2025 (${irrf.reducaoFaixa}, art. 3º-A par. 3º) ` +
        `aplicada no IRRF exclusivo do 13º: -${formatBrlFromCents(irrf.reducaoAplicadaCents)}.`,
    );
  }

  const auditTrail = [
    `13º bruto (${mesesTrabalhados}/12 de ${formatBrlFromCents(remuneracaoBaseCents)}): ` +
      `${formatBrlFromCents(valorBrutoTotalCents)} | 1ª parcela: ${formatBrlFromCents(primeiraParcelaCents)}.`,
    `Descontos na 2ª parcela: INSS ${formatBrlFromCents(inssDescontadoCents)} + IRRF exclusivo ` +
      `(${irrf.metodoDeducao}, redução -${formatBrlFromCents(irrf.reducaoAplicadaCents)}) ` +
      `${formatBrlFromCents(irrf.irrfDevidoCents)} + Pensão ${formatBrlFromCents(pensaoCents)}.`,
    `Líquido total: ${formatBrlFromCents(valorLiquidoTotalCents)} | 2ª parcela líquida: ` +
      `${formatBrlFromCents(segundaParcelaLiquidaCents)} | FGTS patronal (8%): ${formatBrlFromCents(fgtsTotalCents)}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    remuneracao_base: fromCents(remuneracaoBaseCents),
    meses_trabalhados: mesesTrabalhados,
    valor_bruto_total: fromCents(valorBrutoTotalCents),
    primeira_parcela: fromCents(primeiraParcelaCents),
    inss_descontado: fromCents(inssDescontadoCents),
    metodo_deducao_irrf: irrf.metodoDeducao,
    base_calculo_irrf: fromCents(irrf.baseCalculoCents),
    irrf_tabela_progressiva: fromCents(irrf.irrfTabelaCents),
    reducao_lei_15270_faixa: irrf.reducaoFaixa,
    reducao_lei_15270_aplicada: fromCents(irrf.reducaoAplicadaCents),
    irrf_devido: fromCents(irrf.irrfDevidoCents),
    pensao_alimenticia: fromCents(pensaoCents),
    total_descontos: fromCents(totalDescontosCents),
    valor_liquido_total: fromCents(valorLiquidoTotalCents),
    segunda_parcela_liquida: fromCents(segundaParcelaLiquidaCents),
    fgts_total_empregador: fromCents(fgtsTotalCents),
    alerts,
    legal_basis: [
      "Lei nº 4.090/1962 e Lei nº 4.749/1965 (13º salário e adiantamento da 1ª parcela)",
      inssCfg.legal_basis,
      irrfCfg.legal_basis,
    ],
    audit_trail: auditTrail,
  };
}

// ---------------------------------------------------------------------------
// 11. MEI 2026/2027 (DAS, Teto, Excesso 20%, IRPF) & Comparador CLT x PJ
// ---------------------------------------------------------------------------

const VALID_MEI_CATEGORIAS = new Set([
  "comercio_industria",
  "servicos",
  "comercio_e_servicos",
  "caminhoneiro_icms",
  "caminhoneiro_iss",
  "caminhoneiro_ambos",
]);

const VALID_REGIMES_PJ = new Set([
  "simples_fator_r",
  "simples_anexo_3",
  "simples_anexo_5",
  "mei",
]);

function selectSimplesBracket(rbt12Cents, anexo, sn) {
  const prefix = anexo === "anexo_3" ? "anexo_3" : "anexo_5";
  const brackets = [
    [sn[`${prefix}_faixa_1_limite`], sn[`${prefix}_faixa_1_aliquota`], sn[`${prefix}_faixa_1_deducao`]],
    [sn[`${prefix}_faixa_2_limite`], sn[`${prefix}_faixa_2_aliquota`], sn[`${prefix}_faixa_2_deducao`]],
    [sn[`${prefix}_faixa_3_limite`], sn[`${prefix}_faixa_3_aliquota`], sn[`${prefix}_faixa_3_deducao`]],
    [sn[`${prefix}_faixa_4_limite`], sn[`${prefix}_faixa_4_aliquota`], sn[`${prefix}_faixa_4_deducao`]],
    [sn[`${prefix}_faixa_5_limite`], sn[`${prefix}_faixa_5_aliquota`], sn[`${prefix}_faixa_5_deducao`]],
    [sn[`${prefix}_faixa_6_limite`], sn[`${prefix}_faixa_6_aliquota`], sn[`${prefix}_faixa_6_deducao`]],
  ];
  for (const [limiteStr, aliqStr, dedStr] of brackets) {
    if (rbt12Cents <= toCents(limiteStr)) {
      return { aliqStr, dedCents: toCents(dedStr) };
    }
  }
  const last = brackets[brackets.length - 1];
  return { aliqStr: last[1], dedCents: toCents(last[2]) };
}

export function evaluateMei(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const meiCfg = params.mei;
  const smCents = toCents(params.salario_minimo.valor);
  const alerts = [];

  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: teto de faturamento da LC nº 238/2026 " +
        "e salário mínimo aguardam regulamentação/decreto de 2027.",
    );
  }

  const categoria = rawInput.categoria ?? "servicos";
  if (!VALID_MEI_CATEGORIAS.has(categoria)) {
    throw new Error(`Categoria MEI inválida: '${categoria}'.`);
  }
  const mesesAtividade = toIntInRange(
    rawInput.meses_atividade_no_ano,
    12,
    1,
    12,
    "Meses de atividade no ano",
  );
  const fatCents = parseNonNegativeCents(
    rawInput.faturamento_anual_acumulado,
    "0.00",
    "Faturamento anual acumulado",
  );
  const despCents = parseNonNegativeCents(
    rawInput.despesas_comprovadas_anuais,
    "0.00",
    "Despesas comprovadas anuais",
  );

  const isCaminhoneiro = categoria.startsWith("caminhoneiro_");
  const inssAliqStr = isCaminhoneiro
    ? meiCfg.inss_aliquota_caminhoneiro
    : meiCfg.inss_aliquota_geral;
  const dasInssCents = mulDecimalHalfUp(smCents, inssAliqStr);
  const hasIcms =
    categoria === "comercio_industria" ||
    categoria === "comercio_e_servicos" ||
    categoria === "caminhoneiro_icms" ||
    categoria === "caminhoneiro_ambos";
  const hasIss =
    categoria === "servicos" ||
    categoria === "comercio_e_servicos" ||
    categoria === "caminhoneiro_iss" ||
    categoria === "caminhoneiro_ambos";
  const dasIcmsCents = hasIcms ? toCents(meiCfg.icms_fixo) : 0n;
  const dasIssCents = hasIss ? toCents(meiCfg.iss_fixo) : 0n;
  const dasMensalCents = dasInssCents + dasIcmsCents + dasIssCents;
  const dasAnualCents = dasMensalCents * BigInt(mesesAtividade);

  const limIntegralCents = toCents(
    isCaminhoneiro ? meiCfg.limite_anual_caminhoneiro : meiCfg.limite_anual_geral,
  );
  const limMensalMedioCents = divHalfUpBigInt(limIntegralCents, 12n);
  const limPropCents = divHalfUpBigInt(limIntegralCents * BigInt(mesesAtividade), 12n);

  const tolParts = parseDecimalParts(meiCfg.tolerancia_excesso_percentual);
  const tolScale = 10n ** BigInt(tolParts.scale);
  const limTol20Cents = divHalfUpBigInt(limPropCents * (tolScale + tolParts.intVal), tolScale);

  const percUso = percentFromCents(fatCents, limPropCents);
  const excedenteCents = fatCents > limPropCents ? fatCents - limPropCents : 0n;

  let status;
  if (fatCents <= limPropCents) {
    status = "regular";
  } else if (fatCents <= limTol20Cents) {
    status = "excesso_ate_20_porcento";
    alerts.push(
      `Faturamento (${formatBrlFromCents(fatCents)}) excedeu o teto (${formatBrlFromCents(limPropCents)}) em até ` +
        `20%: permanece MEI até 31/12 com guia DAS complementar sobre o excesso e migra para ` +
        `ME do Simples Nacional em 1º de janeiro seguinte.`,
    );
  } else {
    status = "desenquadramento_retroativo";
    alerts.push(
      `Faturamento (${formatBrlFromCents(fatCents)}) superou a tolerância de 20% ` +
        `(${formatBrlFromCents(limTol20Cents)}): desenquadramento retroativo ao início do período ` +
        `com recolhimento pelo Simples Nacional.`,
    );
  }

  let presuncaoRatioStr;
  if (categoria === "servicos") {
    presuncaoRatioStr = meiCfg.presuncao_isencao_servicos;
  } else {
    presuncaoRatioStr = meiCfg.presuncao_isencao_comercio;
    if (categoria === "comercio_e_servicos") {
      alerts.push(
        "Para atividade mista (Comércio e Serviços), a parcela isenta no IRPF usa 8% sobre " +
          "vendas/transporte carga e 32% apenas sobre receitas de serviços segregadas.",
      );
    }
  }

  const presuncaoPctCents = mulDecimalHalfUp(10_000n, presuncaoRatioStr);
  const presuncaoPct = fromCents(presuncaoPctCents);
  const lucroEvidenciadoCents = fatCents > despCents ? fatCents - despCents : 0n;
  const parcelaPresumidaCents = mulDecimalHalfUp(fatCents, presuncaoRatioStr);
  const parcelaIsentaCents =
    lucroEvidenciadoCents < parcelaPresumidaCents ? lucroEvidenciadoCents : parcelaPresumidaCents;
  const parcelaTributavelCents =
    lucroEvidenciadoCents > parcelaIsentaCents ? lucroEvidenciadoCents - parcelaIsentaCents : 0n;

  const cobertura = [
    `Aposentadoria por idade (1 SM = ${formatBrlFromCents(smCents)} via guia DAS ` +
      `${formatBrlFromCents(dasInssCents)}; requer 15 anos + idade mínima).`,
    "Auxílio por incapacidade temporária (carência de 12 contribuições mensais em dia).",
    "Salário-maternidade (10 contribuições mensais; isento de carência para CLT).",
    "Pensão por morte e auxílio-reclusão para dependentes (após 24 meses ou regra geral).",
    "Aposentadoria por tempo de contribuição requer complementação opcional para 20% " +
      "(+15% na guia GPS código 1910, exceto caminheiro 12% +8% = 20%).",
  ];

  const auditTrail = [
    `Categoria ${categoria}: INSS ${formatBrlFromCents(dasInssCents)} + ICMS ${formatBrlFromCents(dasIcmsCents)} ` +
      `+ ISS ${formatBrlFromCents(dasIssCents)} = DAS mensal ${formatBrlFromCents(dasMensalCents)} ` +
      `(anual ${mesesAtividade}m: ${formatBrlFromCents(dasAnualCents)}).`,
    `Limite proporcional (${mesesAtividade}/12): ${formatBrlFromCents(limPropCents)} ` +
      `(tolerância +20%: ${formatBrlFromCents(limTol20Cents)}) | Receita ${formatBrlFromCents(fatCents)} ` +
      `(${percUso}% -> status: ${status}).`,
    `Lucro evidenciado IRPF: ${formatBrlFromCents(lucroEvidenciadoCents)} | Parcela isenta ` +
      `(${presuncaoPct}%): ${formatBrlFromCents(parcelaIsentaCents)} | Parcela tributável: ` +
      `${formatBrlFromCents(parcelaTributavelCents)}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    categoria,
    das_inss: fromCents(dasInssCents),
    das_icms: fromCents(dasIcmsCents),
    das_iss: fromCents(dasIssCents),
    das_mensal_total: fromCents(dasMensalCents),
    das_anual_estimado: fromCents(dasAnualCents),
    limite_anual_integral: fromCents(limIntegralCents),
    limite_mensal_medio: fromCents(limMensalMedioCents),
    limite_proporcional: fromCents(limPropCents),
    limite_tolerancia_20_porcento: fromCents(limTol20Cents),
    faturamento_anual_acumulado: fromCents(fatCents),
    percentual_uso_limite: percUso,
    valor_excedente: fromCents(excedenteCents),
    enquadramento_status: status,
    max_empregados: Number(meiCfg.max_empregados),
    presuncao_isencao_percentual: presuncaoPct,
    lucro_evidenciado: fromCents(lucroEvidenciadoCents),
    parcela_isenta_irpf: fromCents(parcelaIsentaCents),
    parcela_tributavel_irpf: fromCents(parcelaTributavelCents),
    cobertura_previdenciaria: cobertura,
    alerts,
    legal_basis: [meiCfg.legal_basis],
    audit_trail: auditTrail,
  };
}

export function evaluateComparadorCltPj(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const sn = params.simples_nacional;
  const meiCfg = params.mei;
  const smCents = toCents(params.salario_minimo.valor);
  const alerts = [];

  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: valores de SM, MEI e faixas de " +
        "INSS/IRRF aguardam consolidação oficial de 2027.",
    );
  }

  const salarioCltBrutoCents = parsePositiveCentsRequired(
    rawInput.salario_clt_bruto,
    "Salário bruto CLT",
  );
  const beneficiosCltCents = parseNonNegativeCents(
    rawInput.beneficios_clt_mensais,
    "0.00",
    "Benefícios CLT mensais",
  );
  const fatMensalCents = parsePositiveCentsRequired(
    rawInput.faturamento_pj_mensal,
    "Faturamento PJ mensal",
  );
  const regimePj = rawInput.regime_pj ?? "simples_fator_r";
  if (!VALID_REGIMES_PJ.has(regimePj)) {
    throw new Error(`Regime PJ inválido: '${regimePj}'.`);
  }
  const custosFixosCents = parseNonNegativeCents(
    rawInput.custos_fixos_pj_mensais,
    "300.00",
    "Custos fixos PJ",
  );
  const numeroDependentes = toIntInRange(
    rawInput.numero_dependentes,
    0,
    0,
    30,
    "Número de dependentes",
  );
  const pensaoCents = parseNonNegativeCents(rawInput.pensao_alimenticia, "0.00", "Pensão alimentícia");
  const hasProLabore =
    rawInput.pro_labore_mensal !== undefined &&
    rawInput.pro_labore_mensal !== null &&
    String(rawInput.pro_labore_mensal).trim() !== "";
  const proLaboreInputCents = hasProLabore
    ? parseNonNegativeCents(rawInput.pro_labore_mensal, "0.00", "Pró-labore mensal")
    : null;
  const incluirFgts =
    rawInput.incluir_fgts_no_comparativo === undefined
      ? true
      : Boolean(rawInput.incluir_fgts_no_comparativo);

  const cltMes = evaluateSalarioLiquido(
    bundle,
    {
      salario_bruto: fromCents(salarioCltBrutoCents),
      numero_dependentes: numeroDependentes,
      pensao_alimenticia: fromCents(pensaoCents),
    },
    refDate,
  );
  const cltFerias = evaluateFerias(
    bundle,
    {
      salario_bruto: fromCents(salarioCltBrutoCents),
      dias_gozo: 30,
      dias_abono_pecuniario: 0,
      numero_dependentes: numeroDependentes,
      pensao_alimenticia: fromCents(pensaoCents),
    },
    refDate,
  );
  const clt13 = evaluateDecimoTerceiro(
    bundle,
    {
      salario_bruto: fromCents(salarioCltBrutoCents),
      meses_trabalhados: 12,
      numero_dependentes: numeroDependentes,
      pensao_alimenticia: fromCents(pensaoCents),
    },
    refDate,
  );

  const cltMesLiquidoCents = toCents(cltMes.salario_liquido);
  const cltFeriasLiquidasCents = toCents(cltFerias.valor_liquido);
  const clt13LiquidoCents = toCents(clt13.valor_liquido_total);
  const cltRendaLiquidaAnualCents =
    cltMesLiquidoCents * 11n + cltFeriasLiquidasCents + clt13LiquidoCents;
  const fgtsTercoFeriasCents = mulDecimalHalfUp(
    toCents(cltFerias.terco_ferias_gozadas),
    params.inss_contribuicao.fgts_aliquota,
  );
  const cltFgtsAnualCents =
    toCents(cltMes.fgts_deposito_empregador) * 12n +
    toCents(clt13.fgts_total_empregador) +
    fgtsTercoFeriasCents;
  const cltBeneficiosAnuaisCents = beneficiosCltCents * 12n;
  const cltTotalAnualCents =
    cltRendaLiquidaAnualCents + cltBeneficiosAnuaisCents + (incluirFgts ? cltFgtsAnualCents : 0n);
  const cltEquivMensalCents = divHalfUpBigInt(cltTotalAnualCents, 12n);

  const rbt12Cents = fatMensalCents * 12n;

  let pjAnexo;
  let pjFatorRPct;
  let pjAliqEfetivaPct;
  let pjDasMensalCents;
  let pjProLaboreCents;
  let pjInssPlCents;
  let pjIrrfPlCents;

  if (regimePj === "mei") {
    pjAnexo = "mei";
    pjDasMensalCents =
      mulDecimalHalfUp(smCents, meiCfg.inss_aliquota_geral) + toCents(meiCfg.iss_fixo);
    pjAliqEfetivaPct = percentFromCents(pjDasMensalCents, fatMensalCents);
    pjProLaboreCents = 0n;
    pjInssPlCents = 0n;
    pjIrrfPlCents = 0n;
    pjFatorRPct = "0.00";
    const tetoMeiCents = toCents(meiCfg.limite_anual_geral);
    if (rbt12Cents > tetoMeiCents) {
      alerts.push(
        `Atenção: faturamento anual estimado (${formatBrlFromCents(rbt12Cents)}) excede o teto geral ` +
          `do MEI (${formatBrlFromCents(tetoMeiCents)}). Simule também no Simples ` +
          `Nacional (Anexo III ou Anexo V).`,
      );
    }
  } else {
    if (proLaboreInputCents !== null) {
      pjProLaboreCents = proLaboreInputCents;
    } else if (regimePj === "simples_fator_r") {
      const pct28Cents = mulDecimalHalfUp(fatMensalCents, sn.fator_r_limite);
      pjProLaboreCents = smCents > pct28Cents ? smCents : pct28Cents;
    } else {
      pjProLaboreCents = smCents;
    }

    pjFatorRPct = percentFromCents(pjProLaboreCents, fatMensalCents);
    if (
      regimePj === "simples_anexo_3" ||
      (regimePj === "simples_fator_r" && pjProLaboreCents * 100n >= fatMensalCents * 28n)
    ) {
      pjAnexo = "anexo_3";
    } else {
      pjAnexo = "anexo_5";
      if (regimePj === "simples_fator_r") {
        alerts.push(
          `Pró-labore informado (${formatBrlFromCents(pjProLaboreCents)}, Fator R ${pjFatorRPct}%) ` +
            `ficou abaixo de 28%; receita tributada no Anexo V.`,
        );
      }
    }

    const tetoSimplesCents = toCents(sn.teto_anual_simples);
    const sublimiteCents = toCents(sn.sublimite_iss_icms);
    if (rbt12Cents > tetoSimplesCents) {
      alerts.push(
        `Faturamento anual (${formatBrlFromCents(rbt12Cents)}) excede o teto de ` +
          `${formatBrlFromCents(tetoSimplesCents)} do Simples Nacional ` +
          `(exigirá Lucro Presumido ou Lucro Real).`,
      );
    } else if (rbt12Cents > sublimiteCents) {
      alerts.push(
        `Faturamento anual acima do sublimite de ${formatBrlFromCents(sublimiteCents)}: ` +
          `ISS passa a ser recolhido em guia municipal fora do DAS.`,
      );
    }

    const { aliqStr, dedCents } = selectSimplesBracket(rbt12Cents, pjAnexo, sn);
    const aliqMilli = toScaled(aliqStr, 3);
    const numScale5 = rbt12Cents * aliqMilli - dedCents * 1000n;
    pjDasMensalCents = numScale5 > 0n ? divHalfUpBigInt(numScale5, 12_000n) : 0n;
    pjAliqEfetivaPct =
      numScale5 > 0n ? fromCents(divHalfUpBigInt(numScale5 * 10n, rbt12Cents)) : "0.00";

    const tetoInssCents = toCents(params.inss_contribuicao.faixa_4_limite);
    const baseInssPlCents = pjProLaboreCents < tetoInssCents ? pjProLaboreCents : tetoInssCents;
    pjInssPlCents = mulDecimalHalfUp(baseInssPlCents, sn.inss_pro_labore_aliquota);
    pjIrrfPlCents = computeIrrf2026(
      pjProLaboreCents,
      pjInssPlCents,
      numeroDependentes,
      pensaoCents,
      0n,
      params.irrf,
    ).irrfDevidoCents;
  }

  const pjTotalImpostosCents = pjDasMensalCents + pjInssPlCents + pjIrrfPlCents;
  const pjCargaTribPct = percentFromCents(pjTotalImpostosCents, fatMensalCents);
  const rawPjLiqCents = fatMensalCents - pjTotalImpostosCents - custosFixosCents - pensaoCents;
  const pjLiquidoMensalCents = rawPjLiqCents > 0n ? rawPjLiqCents : 0n;
  const pjLiquidoAnualCents = pjLiquidoMensalCents * 12n;

  const difMensalCents = pjLiquidoMensalCents - cltEquivMensalCents;
  const difAnualCents = pjLiquidoAnualCents - cltTotalAnualCents;
  const razaoPct = percentFromCents(pjLiquidoAnualCents, cltTotalAnualCents);
  const vantagem = difAnualCents > 0n ? "pj" : difAnualCents < 0n ? "clt" : "empate";

  const auditTrail = [
    `CLT equivalente: líquido mensal ${formatBrlFromCents(cltMesLiquidoCents)} | ` +
      `Total anual (11m + férias + 13º + FGTS/benef.): ${formatBrlFromCents(cltTotalAnualCents)} ` +
      `(${formatBrlFromCents(cltEquivMensalCents)}/mês).`,
    `PJ (${pjAnexo}, RBT12 ${formatBrlFromCents(rbt12Cents)}, Fator R ${pjFatorRPct}%): DAS ` +
      `${formatBrlFromCents(pjDasMensalCents)} (${pjAliqEfetivaPct}%) + INSS pró-labore ` +
      `${formatBrlFromCents(pjInssPlCents)} + IRRF ${formatBrlFromCents(pjIrrfPlCents)} + Custos ` +
      `${formatBrlFromCents(custosFixosCents)} -> Líquido ${formatBrlFromCents(pjLiquidoMensalCents)}/mês.`,
    `Resultado: vantagem ${vantagem.toUpperCase()} (${formatBrlFromCents(difMensalCents)}/mês | ` +
      `${formatBrlFromCents(difAnualCents)}/ano | PJ = ${razaoPct}% da CLT).`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    clt_salario_bruto: cltMes.salario_bruto,
    clt_salario_liquido_mensal: cltMes.salario_liquido,
    clt_inss_mensal: cltMes.inss_descontado,
    clt_irrf_mensal: cltMes.irrf_devido,
    clt_ferias_liquidas: cltFerias.valor_liquido,
    clt_decimo_terceiro_liquido: clt13.valor_liquido_total,
    clt_fgts_anual: fromCents(cltFgtsAnualCents),
    clt_beneficios_anuais: fromCents(cltBeneficiosAnuaisCents),
    clt_total_anual: fromCents(cltTotalAnualCents),
    clt_equivalente_mensal: fromCents(cltEquivMensalCents),
    pj_faturamento_mensal: fromCents(fatMensalCents),
    pj_rbt12_estimado: fromCents(rbt12Cents),
    pj_regime_solicitado: regimePj,
    pj_anexo_aplicado: pjAnexo,
    pj_fator_r_percentual: pjFatorRPct,
    pj_aliquota_efetiva_das_percentual: pjAliqEfetivaPct,
    pj_das_mensal: fromCents(pjDasMensalCents),
    pj_pro_labore_mensal: fromCents(pjProLaboreCents),
    pj_inss_pro_labore_mensal: fromCents(pjInssPlCents),
    pj_irrf_pro_labore_mensal: fromCents(pjIrrfPlCents),
    pj_total_impostos_mensal: fromCents(pjTotalImpostosCents),
    pj_custos_fixos_mensais: fromCents(custosFixosCents),
    pj_carga_tributaria_efetiva_percentual: pjCargaTribPct,
    pj_liquido_mensal: fromCents(pjLiquidoMensalCents),
    pj_liquido_anual: fromCents(pjLiquidoAnualCents),
    diferenca_mensal_pj_menos_clt: fromCents(difMensalCents),
    diferenca_anual_pj_menos_clt: fromCents(difAnualCents),
    razao_pj_sobre_clt_percentual: razaoPct,
    regime_mais_vantajoso: vantagem,
    alerts,
    legal_basis: [sn.legal_basis, meiCfg.legal_basis, params.irrf.legal_basis],
    audit_trail: auditTrail,
  };
}

// ---------------------------------------------------------------------------
// 12. Benefícios INSS (Incapacidade Temporária, Maternidade, Pensão por Morte)
// ---------------------------------------------------------------------------
