// Motor web deterministico em BigInt (Zero-PII) para Mobilidade (ANTT),
// Transito (CTB) e Prioridades/Meia-Entrada (v0.23.0).

import {
  assertZeroPii,
  formatBrlFromCents,
  fromCents,
  loadParams,
  parseDecimalParts,
  toCents,
} from "../engine.js";

export const AVISO_LEGAL_MOBILIDADE_CIDADANIA =
  "Resultado informativo baseado exclusivamente nas normas federais vigentes da ANTT (Resolução nº 6.033/2023 e Lei nº 11.975/2009), do CTB (Lei nº 9.503/1997, Leis nº 14.071/2020 e nº 14.229/2021), da Lei nº 10.048/2000 (redação Lei nº 14.626/2023), da Lei nº 12.933/2013, do Estatuto da Pessoa Idosa (Lei nº 10.741/2003 e Lei nº 13.466/2017), do CPC art. 1.048 e da Lei nº 9.784/1999 art. 69-A aplicáveis aos dados anônimos declarados. Regras estaduais/municipais (transporte intermunicipal/urbano, meia-entrada local de doadores ou professores) e notificações concretas devem ser confirmadas no Detran/JARI, ANTT, Procon ou Defensoria Pública; não substitui análise oficial nem parecer jurídico.";

const URL_ANTT_RES_6033 =
  "https://www.gov.br/antt/pt-br/assuntos/passageiros/novo-marco-regulatorio-do-trip";
const URL_ANTT_OUVIDORIA = "https://www.gov.br/antt/pt-br/canais_atendimento/ouvidoria";
const URL_LEI_11975 = "https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2009/lei/l11975.htm";
const URL_LEI_8899 = "https://www.planalto.gov.br/ccivil_03/leis/l8899.htm";
const URL_CTB = "https://www.planalto.gov.br/ccivil_03/leis/l9503compilado.htm";
const URL_SNE = "https://www.gov.br/transportes/pt-br/assuntos/transito/conteudo-senatran/sne";
const URL_LEI_10048 = "https://www.planalto.gov.br/ccivil_03/leis/l10048.htm";
const URL_LEI_14626 = "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/lei/l14626.htm";
const URL_LEI_10741 = "https://www.planalto.gov.br/ccivil_03/leis/2003/l10.741.htm";
const URL_LEI_12933 = "https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2013/lei/l12933.htm";
const URL_CPC = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105.htm";
const URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/";

function divHalfUpBigInt(numerator, denominator) {
  if (denominator <= 0n) {
    throw new Error("Denominador deve ser positivo.");
  }
  const negative = numerator < 0n;
  const absNum = negative ? -numerator : numerator;
  const quotient = absNum / denominator;
  const remainder = absNum % denominator;
  const rounded = remainder * 2n >= denominator ? quotient + 1n : quotient;
  return negative ? -rounded : rounded;
}

function mulScaledHalfUp(cents, factorRaw) {
  const factor = parseDecimalParts(factorRaw);
  const denom = 10n ** BigInt(factor.scale);
  return divHalfUpBigInt(cents * factor.intVal, denom);
}

function mulPctHalfUp(cents, pctRaw) {
  const pct = parseDecimalParts(pctRaw);
  const denom = 100n * (10n ** BigInt(pct.scale));
  return divHalfUpBigInt(cents * pct.intVal, denom);
}

function compareDecimalStr(rawA, rawB) {
  const a = parseDecimalParts(rawA);
  const b = parseDecimalParts(rawB);
  const maxScale = Math.max(a.scale, b.scale);
  const aScaled = a.intVal * (10n ** BigInt(maxScale - a.scale));
  const bScaled = b.intVal * (10n ** BigInt(maxScale - b.scale));
  if (aScaled < bScaled) return -1;
  if (aScaled > bScaled) return 1;
  return 0;
}

function normalizeDecimalStr(raw, defaultValue) {
  if (raw === undefined || raw === null || String(raw).trim() === "") {
    return String(defaultValue);
  }
  const str = String(raw).trim();
  const parsed = parseDecimalParts(str);
  if (parsed.intVal < 0n) {
    throw new Error("Valor não pode ser negativo.");
  }
  return str;
}

function normalizeNonNegativeMoneyCents(raw, defaultValue) {
  const str = normalizeDecimalStr(raw, defaultValue);
  const cents = toCents(str);
  if (cents < 0n) {
    throw new Error("Valor monetário não pode ser negativo.");
  }
  return cents;
}

function normalizeInt(raw, defaultValue, minVal = 0, maxVal = 100000) {
  if (raw === undefined || raw === null || String(raw).trim() === "") {
    return defaultValue;
  }
  const parsed = Number.parseInt(String(raw).trim(), 10);
  if (!Number.isFinite(parsed)) {
    return defaultValue;
  }
  return Math.max(minVal, Math.min(maxVal, parsed));
}

function normalizeBool(raw, defaultValue) {
  if (raw === undefined || raw === null) {
    return defaultValue;
  }
  return Boolean(raw);
}

export function evaluateOnibusAntt(paramsBundle, rawInput = {}, referenceDate = null) {
  assertZeroPii(rawInput);
  const input = rawInput || {};
  const { params, refDate } = loadParams(paramsBundle, referenceDate);
  const cfg = params.onibus_antt;
  const smCents = toCents(params.salario_minimo.valor);

  const cenario = String(input.cenario || "gratuidade_desconto").trim();
  const tarifaCents = normalizeNonNegativeMoneyCents(input.valor_tarifa, "180.00");
  const perfilPassageiro = String(input.perfil_passageiro || "idoso_60_mais").trim();
  const idadeAnos = normalizeInt(input.idade_anos, 65, 0, 130);
  const rendaRefCents = normalizeNonNegativeMoneyCents(input.renda_referencia_mensal, "1621.00");
  const cadunicoAtivo = normalizeBool(input.cadunico_ativo, true);
  const servicoConvencional = normalizeBool(input.servico_convencional, true);
  const vagasGratuitasEsgotadas = normalizeBool(input.vagas_gratuitas_esgotadas, false);
  const horasAntesEmbarqueStr = normalizeDecimalStr(input.horas_antes_embarque, "6.0");
  const compraOnlineAte7d = normalizeBool(input.compra_online_ate_7d, false);
  const horasAtrasoStr = normalizeDecimalStr(input.horas_atraso, "0.0");
  const pernoiteNecessario = normalizeBool(input.pernoite_necessario, false);
  const pesoBagageiroStr = normalizeDecimalStr(input.peso_bagageiro_kg, "20.0");
  const pesoPortaEmbrulhosStr = normalizeDecimalStr(input.peso_porta_embrulhos_kg, "4.0");
  const ocorrenciaBagagem = String(input.ocorrencia_bagagem || "nenhuma").trim();
  const valorDeclaradoCents = normalizeNonNegativeMoneyCents(
    input.valor_bagagem_declarado,
    "0.00",
  );
  const equipamentoLocomocaoPcd = normalizeBool(input.equipamento_locomocao_pcd, false);

  const tetoJecSemCents = smCents * BigInt(params.inquilinato.jec_sem_advogado_sm);
  const tetoJecComCents = smCents * BigInt(params.inquilinato.jec_com_advogado_sm);

  const alertas = [];
  let direitoGratuidade = false;
  let direitoMeia = false;

  if (perfilPassageiro === "crianca_ate_5") {
    if (idadeAnos <= Number(cfg.crianca_colo_idade_max_anos)) {
      direitoGratuidade = true;
      alertas.push(
        "Crianca ate 5 anos (6 anos incompletos) viaja gratuitamente no colo, sem ocupar " +
          "poltrona propria (Res. ANTT no 6.033/2023).",
      );
    } else {
      alertas.push(
        "A partir dos 6 anos completos, e obrigatoria a aquisicao de passagem em poltrona.",
      );
    }
  } else if (perfilPassageiro === "idoso_60_mais") {
    const tetoRendaIdosoCents = mulScaledHalfUp(smCents, cfg.idoso_renda_max_sm);
    if (idadeAnos < Number(cfg.idoso_idade_min_anos)) {
      alertas.push("Gratuidade de idoso exige idade igual ou superior a 60 anos.");
    } else if (rendaRefCents > tetoRendaIdosoCents) {
      alertas.push(
        `Renda individual (${formatBrlFromCents(rendaRefCents)}) supera o teto legal de 2 SM ` +
          `(${formatBrlFromCents(tetoRendaIdosoCents)}) para gratuidade interestadual.`,
      );
    } else if (!servicoConvencional) {
      alertas.push(
        "Gratuidade (2 vagas) e desconto minimo de 50% do Estatuto da Pessoa Idosa aplicam-se " +
          "ao servico convencional interestadual aprovado pela ANTT.",
      );
    } else if (!vagasGratuitasEsgotadas) {
      direitoGratuidade = true;
    } else {
      direitoMeia = true;
      alertas.push(
        "Com as 2 vagas gratuitas esgotadas no servico convencional, o Estatuto da Pessoa Idosa " +
          "garante desconto minimo de 50% na passagem (art. 40, II, Lei 10.741/2003).",
      );
    }
  } else if (perfilPassageiro === "id_jovem") {
    const tetoRendaJovemCents = mulScaledHalfUp(smCents, cfg.id_jovem_renda_familiar_max_sm);
    const idadeOk =
      idadeAnos >= Number(cfg.id_jovem_idade_min_anos) &&
      idadeAnos <= Number(cfg.id_jovem_idade_max_anos);
    if (!idadeOk) {
      alertas.push("ID Jovem atende jovens de 15 a 29 anos completos.");
    } else if (!cadunicoAtivo) {
      alertas.push("ID Jovem exige inscricao ativa e atualizada no CadUnico.");
    } else if (rendaRefCents > tetoRendaJovemCents) {
      alertas.push(
        `Renda familiar (${formatBrlFromCents(rendaRefCents)}) supera o limite de 2 SM ` +
          `(${formatBrlFromCents(tetoRendaJovemCents)}) do Decreto no 8.537/2015.`,
      );
    } else if (!servicoConvencional) {
      alertas.push(
        "Vagas do ID Jovem (2 gratuitas + 2 com 50%) aplicam-se somente ao servico convencional " +
          "interestadual (Res. ANTT no 5.063/2016).",
      );
    } else if (!vagasGratuitasEsgotadas) {
      direitoGratuidade = true;
    } else {
      direitoMeia = true;
      alertas.push(
        "Apos preenchidas as 2 vagas gratuitas, o Decreto no 8.537/2015 assegura 2 vagas com " +
          "50% de desconto na tarifa no servico convencional.",
      );
    }
  } else if (perfilPassageiro === "pcd_passe_livre") {
    const tetoPcdCents = smCents;
    if (!cadunicoAtivo) {
      alertas.push(
        "Passe Livre PcD exige comprovacao de carência (ate 1 SM per capita via CadUnico ou " +
          "API de renda do INSS).",
      );
    } else if (rendaRefCents > tetoPcdCents) {
      alertas.push(
        `Renda per capita (${formatBrlFromCents(rendaRefCents)}) acima do teto legal de 1 SM ` +
          `(${formatBrlFromCents(tetoPcdCents)}) para o Passe Livre Federal.`,
      );
    } else if (!servicoConvencional) {
      alertas.push("Passe Livre Federal (Lei no 8.899/1994) aplica-se ao servico convencional.");
    } else if (!vagasGratuitasEsgotadas) {
      direitoGratuidade = true;
    } else {
      alertas.push(
        "No Passe Livre PcD nao ha cota fixa de 50%: se as vagas reservadas estiverem " +
          "ocupadas, a empresa deve emitir em outro horario/viagem convencional.",
      );
    }
  }

  let percentualDescStr;
  let valorPassagemEstimadoCents;
  if (direitoGratuidade) {
    percentualDescStr = "100.00";
    valorPassagemEstimadoCents = 0n;
  } else if (direitoMeia) {
    percentualDescStr = fromCents(toCents(cfg.idoso_desconto_excedente_pct));
    const descPctParts = parseDecimalParts(cfg.idoso_desconto_excedente_pct);
    const scalePow = 10n ** BigInt(descPctParts.scale);
    const payFactor = 100n * scalePow - descPctParts.intVal;
    valorPassagemEstimadoCents = divHalfUpBigInt(tarifaCents * payFactor, 100n * scalePow);
  } else {
    percentualDescStr = "0.00";
    valorPassagemEstimadoCents = tarifaCents;
  }

  if (
    (perfilPassageiro === "idoso_60_mais" ||
      perfilPassageiro === "id_jovem" ||
      perfilPassageiro === "pcd_passe_livre") &&
    compareDecimalStr(horasAntesEmbarqueStr, String(cfg.antecedencia_reserva_gratuidade_horas)) < 0 &&
    cenario === "gratuidade_desconto"
  ) {
    alertas.push(
      `O pedido de gratuidade deve ser feito com pelo menos ` +
        `${cfg.antecedencia_reserva_gratuidade_horas}h de antecedencia da partida inicial; no ` +
        `embarque, compareca ate ${cfg.antecedencia_embarque_gratuidade_min} minutos antes.`,
    );
  }

  const podeCancelarComReembolso =
    compareDecimalStr(horasAntesEmbarqueStr, String(cfg.antecedencia_cancelamento_horas)) >= 0;
  let multaMaxPctStr;
  let valorMultaMaxCents;
  let valorReembolsoCents;
  if (podeCancelarComReembolso) {
    multaMaxPctStr = compraOnlineAte7d
      ? "0.00"
      : fromCents(toCents(cfg.multa_cancelamento_max_pct));
    valorMultaMaxCents = mulPctHalfUp(tarifaCents, multaMaxPctStr);
    valorReembolsoCents = tarifaCents - valorMultaMaxCents;
  } else {
    multaMaxPctStr = fromCents(toCents(cfg.multa_remarcacao_pos_prazo_max_pct));
    valorMultaMaxCents = mulPctHalfUp(tarifaCents, multaMaxPctStr);
    valorReembolsoCents = 0n;
    if (cenario === "cancelamento_remarcacao") {
      alertas.push(
        `Com menos de ${cfg.antecedencia_cancelamento_horas}h antes do embarque nao ha ` +
          `reembolso automatico pela regra ANTT, mas o bilhete segue valido por ` +
          `${cfg.validade_bilhete_meses} meses para remarcacao no mesmo itinerario (multa ` +
          `maxima de ${cfg.multa_remarcacao_pos_prazo_max_pct}%).`,
      );
    }
  }

  if (compraOnlineAte7d && !podeCancelarComReembolso) {
    alertas.push(
      "Para compra fora da agencia ha ate 7 dias, invoque o direito de arrependimento (CDC art. " +
        "49) antes da partida; apos perder o embarque, viações aplicam a regra ANTT.",
    );
  }

  const direitoReacomodacao =
    compareDecimalStr(horasAtrasoStr, String(cfg.atraso_reacomodacao_horas)) > 0;
  const direitoAlimentacao =
    compareDecimalStr(horasAtrasoStr, String(cfg.atraso_assistencia_alimentacao_horas)) > 0;
  const direitoHospedagem = direitoAlimentacao && pernoiteNecessario;

  const maxBagageiroKg = Number(cfg.bagagem_bagageiro_max_kg);
  let excessoKg = 0;
  if (compareDecimalStr(pesoBagageiroStr, String(maxBagageiroKg)) > 0) {
    const pParts = parseDecimalParts(pesoBagageiroStr);
    const scalePow = 10n ** BigInt(pParts.scale);
    const diffScaled = pParts.intVal - BigInt(maxBagageiroKg) * scalePow;
    excessoKg = Number(diffScaled / scalePow);
  }
  const bagPctParts = parseDecimalParts(cfg.bagagem_excesso_pct_tarifa_por_kg);
  const valorExcessoBagagemCents = divHalfUpBigInt(
    tarifaCents * BigInt(excessoKg) * bagPctParts.intVal,
    100n * (10n ** BigInt(bagPctParts.scale)),
  );

  const portaEmbrulhosAcima =
    compareDecimalStr(pesoPortaEmbrulhosStr, String(cfg.bagagem_porta_embrulhos_max_kg)) > 0;
  if (portaEmbrulhosAcima) {
    alertas.push(
      `Bagagem de mao (${pesoPortaEmbrulhosStr} kg) acima do limite padrao de ` +
        `${cfg.bagagem_porta_embrulhos_max_kg} kg no porta-embrulhos.`,
    );
  }
  if (equipamentoLocomocaoPcd) {
    alertas.push(
      "Cadeira de rodas e equipamentos indispensaveis a locomocao PcD devem ser transportados " +
        "gratuitamente pela empresa, sem descontar da franquia de 30 kg.",
    );
  }

  const umrpParts = parseDecimalParts(cfg.umrp_valor_brl);
  const umrpDenom = 10n ** BigInt(umrpParts.scale);
  let tetoIndenizacaoCents = 0n;
  if (ocorrenciaBagagem === "dano_parcial") {
    tetoIndenizacaoCents = divHalfUpBigInt(
      umrpParts.intVal * BigInt(cfg.indenizacao_dano_parcial_umrp) * 100n,
      umrpDenom,
    );
  } else if (ocorrenciaBagagem === "dano_integral_extravio") {
    tetoIndenizacaoCents = divHalfUpBigInt(
      umrpParts.intVal * BigInt(cfg.indenizacao_extravio_umrp) * 100n,
      umrpDenom,
    );
  }

  let valorIndenizacaoRefCents;
  if (ocorrenciaBagagem === "nenhuma") {
    valorIndenizacaoRefCents = 0n;
  } else if (valorDeclaradoCents > 0n) {
    valorIndenizacaoRefCents = valorDeclaradoCents;
  } else {
    valorIndenizacaoRefCents = tetoIndenizacaoCents;
  }

  let statusEnq;
  if (cenario === "gratuidade_desconto") {
    if (direitoGratuidade || direitoMeia) {
      statusEnq = "direito_configurado";
    } else if (vagasGratuitasEsgotadas) {
      statusEnq = "alerta_cobranca_ou_prazo";
    } else {
      statusEnq = "informativo";
    }
  } else if (cenario === "cancelamento_remarcacao") {
    statusEnq = podeCancelarComReembolso ? "direito_configurado" : "alerta_cobranca_ou_prazo";
  } else if (cenario === "atraso_interrupcao") {
    statusEnq = direitoReacomodacao || direitoAlimentacao ? "direito_configurado" : "informativo";
  } else {
    if (ocorrenciaBagagem !== "nenhuma") {
      statusEnq = "direito_configurado";
    } else if (excessoKg > 0 || portaEmbrulhosAcima) {
      statusEnq = "alerta_cobranca_ou_prazo";
    } else {
      statusEnq = "informativo";
    }
  }

  let resumo;
  if (cenario === "gratuidade_desconto") {
    resumo =
      `Tarifa base ${formatBrlFromCents(tarifaCents)}: desconto aplicavel ${percentualDescStr}% ` +
      `-> passagem estimada em ${formatBrlFromCents(valorPassagemEstimadoCents)}.`;
  } else if (cenario === "cancelamento_remarcacao") {
    if (podeCancelarComReembolso) {
      resumo =
        `Cancelamento/reembolso assegurado ate ${cfg.antecedencia_cancelamento_horas}h antes: ` +
        `retencao maxima de ${multaMaxPctStr}% (${formatBrlFromCents(valorMultaMaxCents)}) e ` +
        `reembolso de ${formatBrlFromCents(valorReembolsoCents)} em ate ` +
        `${cfg.prazo_reembolso_dias} dias.`;
    } else {
      resumo =
        `Prazo de reembolso (< ${cfg.antecedencia_cancelamento_horas}h) expirado; bilhete mantem ` +
        `validade de ${cfg.validade_bilhete_meses} meses para remarcacao com multa maxima de ` +
        `${multaMaxPctStr}% (${formatBrlFromCents(valorMultaMaxCents)}).`;
    }
  } else if (cenario === "atraso_interrupcao") {
    const reacMsg = direitoReacomodacao
      ? "direito a reacomodacao ou reembolso integral (>1h)"
      : "abaixo do gatilho de 1h";
    const alimMsg = direitoAlimentacao
      ? "alimentacao devida (>3h)"
      : "sem gatilho de alimentacao (>3h)";
    const hospMsg = direitoHospedagem ? " e hospedagem pelo pernoite" : "";
    resumo = `Atraso de ${horasAtrasoStr}h: ${reacMsg}; ${alimMsg}${hospMsg}.`;
  } else {
    resumo =
      `Bagagem: excesso ${excessoKg} kg (${formatBrlFromCents(valorExcessoBagagemCents)}); ` +
      `indenizacao de referencia ${formatBrlFromCents(valorIndenizacaoRefCents)} ` +
      `(teto ANTT ${formatBrlFromCents(tetoIndenizacaoCents)}).`;
  }

  return {
    versao_parametros: params.meta.version,
    data_referencia: refDate,
    cenario,
    status_enquadramento: statusEnq,
    resumo,
    direito_gratuidade_integral: direitoGratuidade,
    direito_desconto_50_pct: direitoMeia,
    percentual_desconto_aplicavel: percentualDescStr,
    valor_passagem_estimado: fromCents(valorPassagemEstimadoCents),
    pode_cancelar_com_reembolso: podeCancelarComReembolso,
    multa_maxima_pct: multaMaxPctStr,
    valor_multa_maxima: fromCents(valorMultaMaxCents),
    valor_reembolso_estimado: fromCents(valorReembolsoCents),
    validade_bilhete_meses: Number(cfg.validade_bilhete_meses),
    direito_reacomodacao_ou_reembolso: direitoReacomodacao,
    direito_alimentacao: direitoAlimentacao,
    direito_hospedagem: direitoHospedagem,
    excesso_bagagem_kg: excessoKg,
    valor_excesso_bagagem: fromCents(valorExcessoBagagemCents),
    teto_indenizacao_bagagem_antt: fromCents(tetoIndenizacaoCents),
    valor_indenizacao_referencia: fromCents(valorIndenizacaoRefCents),
    teto_jec_sem_advogado: fromCents(tetoJecSemCents),
    teto_jec_com_advogado: fromCents(tetoJecComCents),
    alertas,
    citacoes: [
      {
        norma: "Resolucao ANTT no 6.033/2023 (Marco Regulatorio TRIP)",
        dispositivo: "Embarque, assistencia (>1h / >3h) e bagagem (3.000/10.000 UMRP)",
        url_oficial: URL_ANTT_RES_6033,
        resumo:
          "Franquia de 30 kg no bagageiro + 5 kg no porta-embrulhos; atraso >1h da direito a " +
          "reacomodacao/devolucao e >3h exige alimentacao (e hospedagem se pernoite).",
      },
      {
        norma: "Lei no 11.975/2009",
        dispositivo: "Arts. 1o e 2o",
        url_oficial: URL_LEI_11975,
        resumo:
          "Bilhete rodoviario vale por 1 ano da emissao; reembolso ate 3h antes admite retencao " +
          "de ate 5% (remarcacao apos embarque ate 20%).",
      },
      {
        norma: "Lei no 10.741/2003, Decreto no 8.537/2015 e Lei no 8.899/1994",
        dispositivo: "Idoso 60+ (art. 40), ID Jovem (Dec. 8.537) e Passe Livre PcD",
        url_oficial: URL_LEI_8899,
        resumo:
          "Reserva obrigatoria de 2 vagas gratuitas + desconto 50% (Idoso / ID Jovem) no servico " +
          "convencional interestadual ate 3h antes.",
      },
    ],
    prazos: [
      {
        descricao: "Antecedencia minima para cancelar com reembolso ou reservar gratuidade",
        prazo_quantidade: Number(cfg.antecedencia_cancelamento_horas),
        unidade: "horas",
        data_limite: null,
        base_legal: "Lei no 11.975/2009 art. 2o e Res. ANTT no 6.033/2023",
      },
      {
        descricao: "Validade do bilhete para remarcacao no mesmo itinerario",
        prazo_quantidade: Number(cfg.validade_bilhete_meses),
        unidade: "meses",
        data_limite: null,
        base_legal: "Lei no 11.975/2009 art. 1o",
      },
      {
        descricao: "Prazo maximo de reembolso da passagem ou indenizacao de bagagem",
        prazo_quantidade: Number(cfg.prazo_reembolso_dias),
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "Res. ANTT no 6.033/2023",
      },
    ],
    passos_acao: [
      {
        ordem: 1,
        canal: "Guiche / SAC da Viacao ou Ouvidoria ANTT (166)",
        acao:
          "Protocole solicitacao no guiche antes do embarque (3h) ou registre dano/extravio de " +
          "bagagem imediatamente no desembarque com o motorista ou agencia.",
        documentos_sugeridos: [
          "Bilhete de passagem (sem expor localizador/numero em simulacoes)",
          "Etiqueta/tiquete de despacho de bagagem",
          "Documento oficial com foto e comprovante de renda/Passe Livre/ID Jovem",
        ],
        url_oficial: URL_ANTT_OUVIDORIA,
      },
      {
        ordem: 2,
        canal: "Consumidor.gov.br / Procon / JEC (Lei no 9.099/1995)",
        acao:
          `Se houver recusa injustificada de reembolso, gratuidade ou reparacao de bagagem acima ` +
          `do teto regulamentar, registre reclamacao ou acione o JEC (ate ` +
          `${formatBrlFromCents(tetoJecSemCents)} sem advogado; ate ` +
          `${formatBrlFromCents(tetoJecComCents)} com advogado).`,
        documentos_sugeridos: [
          "Protocolo da empresa e da Ouvidoria ANTT (166)",
          "Notas fiscais de alimentacao/hospedagem ou bens extraviados",
        ],
        url_oficial: URL_CONSUMIDOR_GOV,
      },
    ],
    aviso_legal: AVISO_LEGAL_MOBILIDADE_CIDADANIA,
  };
}

export function evaluateTransitoCtb(paramsBundle, rawInput = {}, referenceDate = null) {
  assertZeroPii(rawInput);
  const input = rawInput || {};
  const { params, refDate } = loadParams(paramsBundle, referenceDate);
  const cfg = params.transito_ctb;

  const gravidade = String(input.gravidade_infracao || "media").trim();
  const fatorInformado = normalizeInt(input.fator_multiplicador, 1, 1, 60);
  const infracaoAutossuspensiva = normalizeBool(input.infracao_autossuspensiva, false);
  const pontosAcumulados = normalizeInt(input.pontos_acumulados_12m, 12, 0, 200);
  const qtdGravissimas12m = normalizeInt(input.qtd_gravissimas_12m, 0, 0, 50);
  const qtdMedias12m = normalizeInt(input.qtd_medias_12m, 0, 0, 50);
  const ear = normalizeBool(input.exerce_atividade_remunerada_ear, false);
  const cnhPpd = normalizeBool(input.cnh_provisoria_ppd, false);
  const semOutras12m = normalizeBool(input.sem_outras_infracoes_12m, false);
  const adesaoSne = normalizeBool(input.adesao_sne_cdt, true);
  const orgaoAderenteSne = normalizeBool(input.orgao_autuador_aderente_sne, true);
  const diasNa = normalizeInt(input.dias_expedicao_na, 15, 0, 3650);
  const apresentouDefesa = normalizeBool(input.apresentou_defesa_previa, false);
  const hasDiasNp =
    input.dias_expedicao_np !== undefined &&
    input.dias_expedicao_np !== null &&
    String(input.dias_expedicao_np).trim() !== "";
  const diasNp = hasDiasNp ? normalizeInt(input.dias_expedicao_np, 0, 0, 3650) : null;

  const alertas = [];
  let valorBaseStr;
  let pontosAtual;
  if (gravidade === "leve") {
    valorBaseStr = cfg.multa_leve;
    pontosAtual = Number(cfg.pontos_leve);
  } else if (gravidade === "media") {
    valorBaseStr = cfg.multa_media;
    pontosAtual = Number(cfg.pontos_media);
  } else if (gravidade === "grave") {
    valorBaseStr = cfg.multa_grave;
    pontosAtual = Number(cfg.pontos_grave);
  } else {
    valorBaseStr = cfg.multa_gravissima;
    pontosAtual = Number(cfg.pontos_gravissima);
  }

  let fatorAplicado;
  if (gravidade === "gravissima") {
    fatorAplicado = fatorInformado;
  } else {
    fatorAplicado = 1;
    if (fatorInformado > 1) {
      alertas.push(
        "Fatores multiplicadores (2x a 60x) aplicam-se apenas a infracoes gravissimas previstas " +
          "no CTB; considerado fator 1x.",
      );
    }
  }

  const valorBaseCents = toCents(valorBaseStr);
  const valorCheioCents = valorBaseCents * BigInt(fatorAplicado);
  const payPct20 = 100n * 100n - toCents(cfg.desconto_pagamento_vencimento_pct);
  const payPct40 = 100n * 100n - toCents(cfg.desconto_sne_pct);
  const valorDesc20Cents = divHalfUpBigInt(valorCheioCents * payPct20, 10000n);
  const valorDesc40Cents = divHalfUpBigInt(valorCheioCents * payPct40, 10000n);
  const economiaSneCents = valorCheioCents - valorDesc40Cents;

  const elegivelArt267 =
    (gravidade === "leve" || gravidade === "media") && semOutras12m && !infracaoAutossuspensiva;

  const totalGravissimas = qtdGravissimas12m + (gravidade === "gravissima" ? 1 : 0);
  let tetoCnh;
  if (ear) {
    tetoCnh = Number(cfg.teto_pontos_ear);
  } else if (totalGravissimas === 0) {
    tetoCnh = Number(cfg.teto_pontos_zero_gravissima);
  } else if (totalGravissimas === 1) {
    tetoCnh = Number(cfg.teto_pontos_uma_gravissima);
  } else {
    tetoCnh = Number(cfg.teto_pontos_duas_ou_mais_gravissimas);
  }

  const pontosApos = pontosAcumulados + pontosAtual;
  const margemRestante = Math.max(0, tetoCnh - pontosApos);
  const riscoSuspensao = infracaoAutossuspensiva || pontosApos >= tetoCnh;

  const riscoPerdaPpd =
    cnhPpd &&
    (gravidade === "grave" ||
      gravidade === "gravissima" ||
      (gravidade === "media" && qtdMedias12m >= 1));

  const minRecEar = Number(cfg.reciclagem_preventiva_ear_min_pontos);
  const maxRecEar = Number(cfg.reciclagem_preventiva_ear_max_pontos);
  const elegivelReciclagem =
    ear && pontosApos >= minRecEar && pontosApos <= maxRecEar && !infracaoAutossuspensiva;

  const prazoNa = Number(cfg.prazo_expedicao_na_dias);
  const decadenciaNa = diasNa > prazoNa;
  const prazoLimiteNp = apresentouDefesa
    ? Number(cfg.prazo_expedicao_np_com_defesa_dias)
    : Number(cfg.prazo_expedicao_np_sem_defesa_dias);
  const decadenciaNp = diasNp !== null && diasNp > prazoLimiteNp;

  if (decadenciaNa) {
    alertas.push(
      `Notificacao de Autuacao (NA) expedida apos ${prazoNa} dias (${diasNa}d): arquivamento ` +
        "por decadencia (CTB art. 281 II).",
    );
  }
  if (decadenciaNp) {
    alertas.push(
      `Notificacao de Penalidade (NP) expedida apos ${prazoLimiteNp} dias (${diasNp}d): cabe ` +
        "cancelamento por decadencia (CTB art. 282 par. 6o).",
    );
  }
  if (elegivelArt267) {
    alertas.push(
      "Art. 267 CTB (Lei 14.071/2020): imposicao OBRIGATORIA de advertencia por escrito (zera " +
        "multa e pontos) se nao houver outra infracao nos ultimos 12 meses. Evite pagar com 40% " +
        "SNE antes da conversao, pois implica renuncia a recurso.",
    );
  }
  if ((riscoSuspensao || riscoPerdaPpd) && adesaoSne && orgaoAderenteSne) {
    alertas.push(
      "ATENCAO SNE 40%: optar pelo desconto de 40% exige renuncia irrevogavel a defesa e recurso " +
        "(CTB art. 284 par. 1o), consolidando pontos e risco de suspensao/perda de PPD.",
    );
  }
  if (riscoPerdaPpd) {
    alertas.push(
      "CNH Provisoria (PPD): infracao grave, gravissima ou reincidencia em media impede a " +
        "obtencao da CNH definitiva (CTB art. 148 par. 3o).",
    );
  }
  if (elegivelReciclagem && !elegivelArt267 && !riscoSuspensao) {
    alertas.push(
      `Condutor EAR atingiu ${pontosApos} pontos (faixa ${minRecEar}-${maxRecEar}): pode realizar ` +
        "curso preventivo de reciclagem para zerar pontuacao a cada 12 meses (CTB art. 261 par. 5o).",
    );
  }

  let estrategia;
  if (decadenciaNa || decadenciaNp) {
    estrategia = "arquivamento_decadencia";
  } else if (elegivelArt267) {
    estrategia = "conversao_advertencia_art267";
  } else if (riscoSuspensao || riscoPerdaPpd) {
    estrategia = "defesa_ou_recurso_preservar_cnh";
  } else if (elegivelReciclagem) {
    estrategia = "reciclagem_preventiva_ear";
  } else if (adesaoSne && orgaoAderenteSne) {
    estrategia = "avaliar_sne_40_sem_recurso";
  } else {
    estrategia = "pagamento_20_ou_defesa";
  }

  const resumo =
    `Multa ${gravidade} (${fatorAplicado}x): ${formatBrlFromCents(valorCheioCents)} ` +
    `(20%=${formatBrlFromCents(valorDesc20Cents)}; 40% SNE=${formatBrlFromCents(valorDesc40Cents)}). ` +
    `Pontuacao: ${pontosApos}/${tetoCnh} pts (estrategia: ${estrategia}).`;

  return {
    versao_parametros: params.meta.version,
    data_referencia: refDate,
    gravidade_infracao: gravidade,
    fator_multiplicador_aplicado: fatorAplicado,
    valor_multa_cheio: fromCents(valorCheioCents),
    valor_com_desconto_20: fromCents(valorDesc20Cents),
    valor_com_desconto_40_sne: fromCents(valorDesc40Cents),
    economia_sne_40: fromCents(economiaSneCents),
    pontos_infracao_atual: pontosAtual,
    pontos_apos_infracao: pontosApos,
    teto_pontos_cnh: tetoCnh,
    margem_pontos_restante: margemRestante,
    risco_suspensao_cnh: riscoSuspensao,
    risco_perda_ppd: riscoPerdaPpd,
    elegivel_reciclagem_preventiva_ear: elegivelReciclagem,
    elegivel_advertencia_obrigatoria_art267: elegivelArt267,
    decadencia_notificacao_autuacao: decadenciaNa,
    decadencia_notificacao_penalidade: decadenciaNp,
    prazo_limite_np_dias: prazoLimiteNp,
    estrategia_recomendada: estrategia,
    resumo,
    alertas,
    citacoes: [
      {
        norma: "Codigo de Transito Brasileiro (Lei no 9.503/1997)",
        dispositivo: "Arts. 258, 259, 261, 267, 281 II, 282 par. 6o e 284",
        url_oficial: URL_CTB,
        resumo:
          "Define valores/pontos por gravidade, teto escalonado 20/30/40 (e 40 EAR com reciclagem " +
          "aos 30 pts), advertencia obrigatoria art. 267 e prazos 30d/180d/360d.",
      },
      {
        norma: "Sistema de Notificacao Eletronica (SNE / CDT)",
        dispositivo: "CTB arts. 282-A e 284 par. 1o",
        url_oficial: URL_SNE,
        resumo:
          "Permite desconto de 40% ate o vencimento mediante notificacao eletronica e " +
          "reconhecimento sem apresentacao de defesa previa ou recurso.",
      },
    ],
    prazos: [
      {
        descricao: "Prazo maximo para expedicao da Notificacao de Autuacao (NA)",
        prazo_quantidade: Number(cfg.prazo_expedicao_na_dias),
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "CTB art. 281, paragrafo unico, inciso II",
      },
      {
        descricao: "Prazo minimo para indicar real condutor e apresentar defesa previa",
        prazo_quantidade: Number(cfg.prazo_minimo_defesa_e_condutor_dias),
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "CTB art. 257 par. 7o e art. 281-A",
      },
      {
        descricao: "Prazo maximo para expedicao da Notificacao de Penalidade (NP)",
        prazo_quantidade: prazoLimiteNp,
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "CTB art. 282 par. 6o (Lei no 14.229/2021)",
      },
    ],
    passos_acao: [
      {
        ordem: 1,
        canal: "Carteira Digital de Transito (CDT) / Portal Detran ou Orgao Autuador",
        acao:
          "Conferir datas exatas da infracao, expedicao da NA e historico de pontos em 12 meses " +
          "antes de escolher entre SNE 40%, indicacao de condutor ou defesa previa.",
        documentos_sugeridos: [
          "Notificacao de Autuacao (NA) e Notificacao de Penalidade (NP)",
          "Extrato de pontuacao dos ultimos 12 meses na CNH",
        ],
        url_oficial: URL_SNE,
      },
      {
        ordem: 2,
        canal: "Defesa Previa / JARI / CETRAN (ou Reciclagem Preventiva EAR)",
        acao:
          "Protocolar defesa por decadencia/art. 267 ou recurso a JARI no prazo minimo de 30 dias; " +
          "se EAR entre 30 e 39 pontos, solicitar curso preventivo no Detran.",
        documentos_sugeridos: [
          "Comprovante de postagem/expedicao fora de 30d/180d/360d",
          "Certidao de prontuario sem infracoes nos 12 meses anteriores (art. 267)",
        ],
        url_oficial: URL_CTB,
      },
    ],
    aviso_legal: AVISO_LEGAL_MOBILIDADE_CIDADANIA,
  };
}

export function evaluatePrioridadesMeiaEntrada(
  paramsBundle,
  rawInput = {},
  referenceDate = null,
) {
  assertZeroPii(rawInput);
  const input = rawInput || {};
  const { params, refDate } = loadParams(paramsBundle, referenceDate);
  const cfg = params.prioridades_meia_entrada;
  const smCents = toCents(params.salario_minimo.valor);

  const idadeAnos = normalizeInt(input.idade_anos, 65, 0, 130);
  const pcd = normalizeBool(input.pcd, false);
  const teaAutismo = normalizeBool(input.tea_autismo, false);
  const gestante = normalizeBool(input.gestante, false);
  const lactante = normalizeBool(input.lactante, false);
  const criancaDeColo = normalizeBool(input.crianca_de_colo, false);
  const obesidade = normalizeBool(input.obesidade, false);
  const mobilidadeReduzida = normalizeBool(input.mobilidade_reduzida, false);
  const doadorSangue = normalizeBool(input.doador_sangue, false);
  const diasDoacao = normalizeInt(input.dias_desde_doacao_sangue, 30, 0, 3650);
  const doencaGrave = normalizeBool(input.doenca_grave_lei_7713, false);
  const violenciaDomestica = normalizeBool(input.vitima_violencia_domestica, false);
  const estudanteComCie = normalizeBool(input.estudante_com_cie, false);
  const cadunicoAtivo = normalizeBool(input.cadunico_ativo, false);
  const rendaFamiliarCents = normalizeNonNegativeMoneyCents(
    input.renda_familiar_mensal,
    "2000.00",
  );
  const precisaAcompanhante = normalizeBool(input.precisa_acompanhante, false);
  const valorIngressoCents = normalizeNonNegativeMoneyCents(
    input.valor_ingresso_inteira,
    "100.00",
  );

  const ehIdoso60 = idadeAnos >= Number(cfg.idoso_idade_min_anos);
  const temSuper80 = idadeAnos >= Number(cfg.superprioridade_idade_min_anos);
  const ehPcdOuTea = pcd || teaAutismo;
  const doadorValido =
    doadorSangue && diasDoacao <= Number(cfg.doador_sangue_validade_comprovante_dias);

  const gruposPresencial = [];
  if (temSuper80) {
    gruposPresencial.push("Pessoa idosa com 80 anos ou mais (superprioridade — Lei no 13.466/2017)");
  } else if (ehIdoso60) {
    gruposPresencial.push("Pessoa idosa (60 anos ou mais — Lei no 10.741/2003 / Lei no 10.048/2000)");
  }
  if (pcd) {
    gruposPresencial.push("Pessoa com deficiencia (Lei no 10.048/2000 e LBI)");
  }
  if (teaAutismo) {
    gruposPresencial.push("Pessoa com Transtorno do Espectro Autista — TEA (Lei no 14.626/2023)");
  }
  if (gestante) {
    gruposPresencial.push("Gestante (Lei no 10.048/2000)");
  }
  if (lactante) {
    gruposPresencial.push("Lactante (Lei no 10.048/2000)");
  }
  if (criancaDeColo) {
    gruposPresencial.push("Pessoa com crianca de colo (Lei no 10.048/2000)");
  }
  if (obesidade) {
    gruposPresencial.push("Pessoa obesa (Lei no 10.048/2000)");
  }
  if (mobilidadeReduzida) {
    gruposPresencial.push("Pessoa com mobilidade reduzida (Lei no 14.626/2023)");
  }
  const temCaput = gruposPresencial.length > 0;
  if (doadorValido) {
    gruposPresencial.push(
      "Doador de sangue com comprovante ate 120 dias (apos prioridades do caput — Lei no 14.626/2023)",
    );
  }

  let nivelPresencial;
  if (temSuper80) {
    nivelPresencial = "superprioridade_80_mais";
  } else if (temCaput) {
    nivelPresencial = "prioridade_legal_caput";
  } else if (doadorValido) {
    nivelPresencial = "prioridade_doador_sangue";
  } else {
    nivelPresencial = "fila_comum";
  }

  const fundamentosTramitacao = [];
  let temPrioJudicial = false;
  let temPrioAdmin = false;
  if (temSuper80) {
    fundamentosTramitacao.push(
      "Superprioridade especial sobre demais idosos (80+ anos — art. 71 par. 5o Estatuto)",
    );
    temPrioJudicial = true;
    temPrioAdmin = true;
  } else if (ehIdoso60) {
    fundamentosTramitacao.push(
      "Pessoa idosa (60+ anos — CPC art. 1.048 I, Estatuto art. 71 e Lei 9.784 art. 69-A)",
    );
    temPrioJudicial = true;
    temPrioAdmin = true;
  }
  if (ehPcdOuTea) {
    fundamentosTramitacao.push(
      "Pessoa com deficiencia / TEA (LBI art. 9o VII e Lei no 9.784/1999 art. 69-A)",
    );
    temPrioJudicial = true;
    temPrioAdmin = true;
  }
  if (doencaGrave) {
    fundamentosTramitacao.push(
      "Portador de doenca grave (CPC art. 1.048 I e Lei no 9.784/1999 art. 69-A)",
    );
    temPrioJudicial = true;
    temPrioAdmin = true;
  }
  if (violenciaDomestica) {
    fundamentosTramitacao.push("Vitima de violencia domestica e familiar (CPC art. 1.048 III)");
    temPrioJudicial = true;
  }

  const tetoJovemCents = mulScaledHalfUp(smCents, cfg.id_jovem_renda_familiar_max_sm);
  const ehIdJovem =
    idadeAnos >= Number(cfg.id_jovem_idade_min_anos) &&
    idadeAnos <= Number(cfg.id_jovem_idade_max_anos) &&
    cadunicoAtivo &&
    rendaFamiliarCents <= tetoJovemCents;

  const modalidadesMeia = [];
  if (ehIdoso60) {
    modalidadesMeia.push("Pessoa idosa (60+ anos · art. 23 Lei no 10.741/2003 — sem cota de 40%)");
  }
  if (estudanteComCie) {
    modalidadesMeia.push("Estudante com CIE (Lei no 12.933/2013 — sujeita a cota de 40%)");
  }
  if (ehPcdOuTea) {
    modalidadesMeia.push("Pessoa com deficiencia / TEA (Lei no 12.933/2013 — sujeita a cota de 40%)");
  }
  if (ehIdJovem) {
    modalidadesMeia.push(
      "Jovem baixa renda / ID Jovem (15-29 anos, CadUnico <= 2 SM — sujeito a cota de 40%)",
    );
  }

  const elegivelMeia = modalidadesMeia.length > 0;
  const meiaAcompanhante = ehPcdOuTea && precisaAcompanhante;
  const sujeitoCota40 = elegivelMeia && !ehIdoso60;

  let valorMeiaCents;
  let economiaIngressoCents;
  if (elegivelMeia) {
    const descParts = parseDecimalParts(cfg.meia_entrada_desconto_pct);
    const scalePow = 10n ** BigInt(descParts.scale);
    const payFactor = 100n * scalePow - descParts.intVal;
    valorMeiaCents = divHalfUpBigInt(valorIngressoCents * payFactor, 100n * scalePow);
    economiaIngressoCents = valorIngressoCents - valorMeiaCents;
  } else {
    valorMeiaCents = valorIngressoCents;
    economiaIngressoCents = 0n;
  }
  const valorTotalAcompCents = meiaAcompanhante ? valorMeiaCents * 2n : valorMeiaCents;

  const direitoEstac = ehIdoso60 || ehPcdOuTea;
  let tipoCred;
  if (ehIdoso60 && ehPcdOuTea) {
    tipoCred = "Idoso (5%) e PcD/TEA (2%) · app CDT";
  } else if (ehIdoso60) {
    tipoCred = "Idoso (5% vagas · app CDT)";
  } else if (ehPcdOuTea) {
    tipoCred = "PcD / TEA (2% vagas · app CDT)";
  } else {
    tipoCred = "Nao aplicavel";
  }

  const transporteUrbano65 = idadeAnos >= Number(cfg.transporte_urbano_gratuito_federal_idade_anos);

  const alertas = [];
  if (doadorSangue && !doadorValido) {
    alertas.push(
      `Comprovante de doacao de sangue tem validade federal de ` +
        `${cfg.doador_sangue_validade_comprovante_dias} dias para prioridade presencial ` +
        `(Lei no 14.626/2023); informado ${diasDoacao} dias.`,
    );
  }
  if (ehIdoso60 && !transporteUrbano65) {
    alertas.push(
      "Gratuidade urbana obrigatoria na legislacao federal inicia aos 65 anos (Estatuto art. 39); " +
        "entre 60 e 64 anos depende de lei do municipio ou estado.",
    );
  }
  if (temCaput || doadorValido) {
    alertas.push(
      "Na ausencia de guiche exclusivo, a Lei no 14.626/2023 garante atendimento imediato logo " +
        "apos o atendimento em curso; acompanhantes de PcD/TEA compartilham a prioridade.",
    );
  }

  const meiaResumo = elegivelMeia
    ? `meia-entrada federal aplicavel (${formatBrlFromCents(valorMeiaCents)})`
    : "sem meia-entrada federal";
  const tramResumo = temPrioJudicial
    ? "tramitacao prioritaria garantida."
    : "tramitacao ordinaria.";
  const resumo = `Atendimento: ${nivelPresencial}; ${meiaResumo}; ${tramResumo}`;

  return {
    versao_parametros: params.meta.version,
    data_referencia: refDate,
    nivel_prioridade_presencial: nivelPresencial,
    tem_superprioridade_80_mais: temSuper80,
    grupos_prioridade_presencial: gruposPresencial,
    doador_sangue_comprovante_valido: doadorValido,
    tem_prioridade_processual_judicial: temPrioJudicial,
    tem_prioridade_administrativa_federal: temPrioAdmin,
    fundamentos_tramitacao_prioritaria: fundamentosTramitacao,
    elegivel_meia_entrada_federal: elegivelMeia,
    modalidades_meia_entrada: modalidadesMeia,
    meia_entrada_acompanhante: meiaAcompanhante,
    sujeito_cota_40_pct: sujeitoCota40,
    valor_meia_entrada: fromCents(valorMeiaCents),
    economia_por_ingresso: fromCents(economiaIngressoCents),
    valor_total_com_acompanhante: fromCents(valorTotalAcompCents),
    direito_vaga_estacionamento_especial: direitoEstac,
    tipo_credencial_estacionamento: tipoCred,
    transporte_urbano_gratuito_federal: transporteUrbano65,
    resumo,
    alertas,
    citacoes: [
      {
        norma: "Lei no 10.048/2000 (redacao Lei no 14.626/2023)",
        dispositivo: "Arts. 1o e 2o",
        url_oficial: URL_LEI_14626,
        resumo:
          "Atendimento prioritario para PcD, TEA, idosos 60+, gestantes, lactantes, crianca de " +
          "colo, obesos, mobilidade reduzida e doadores de sangue (120 dias apos caput).",
      },
      {
        norma: "Estatuto da Pessoa Idosa (Lei no 10.741/2003 + Lei no 13.466/2017)",
        dispositivo: "Arts. 3o par. 2o, 15 par. 7o, 23, 39 e 71 par. 5o",
        url_oficial: URL_LEI_10741,
        resumo:
          "Superprioridade para maiores de 80 anos, meia-entrada sem cota (60+), transporte " +
          "urbano gratuito (65+) e prioridade judicial/administrativa.",
      },
      {
        norma: "Lei da Meia-Entrada (Lei no 12.933/2013)",
        dispositivo: "Art. 1o",
        url_oficial: URL_LEI_12933,
        resumo:
          "Garante 50% de desconto a estudantes (CIE), PcD (+1 acompanhante quando necessario) e " +
          "jovens baixa renda (15-29 anos), com cota de 40% por evento.",
      },
      {
        norma: "CPC (Lei no 13.105/2015) e Processo Administrativo Federal (Lei no 9.784/1999)",
        dispositivo: "CPC art. 1.048 e Lei no 9.784/1999 art. 69-A",
        url_oficial: URL_CPC,
        resumo: "Assegura prioridade na tramitacao de processos judiciais e administrativos.",
      },
    ],
    prazos: [
      {
        descricao: "Validade do comprovante de doacao de sangue para prioridade presencial",
        prazo_quantidade: Number(cfg.doador_sangue_validade_comprovante_dias),
        unidade: "dias_corridos",
        data_limite: null,
        base_legal: "Lei no 10.048/2000 art. 1o par. 2o (redacao Lei no 14.626/2023)",
      },
    ],
    passos_acao: [
      {
        ordem: 1,
        canal: "Atendimento Presencial / Bilheteria / Aplicativo CDT",
        acao:
          "Apresente documento com foto, CIPTEA/laudo ou CIE digital/ID Jovem; solicite " +
          "credencial digital de vaga especial (5% idoso / 2% PcD) diretamente pelo app CDT.",
        documentos_sugeridos: [
          "Documento oficial com foto (comprova idade 60+/65+/80+)",
          "CIPTEA, laudo PcD, CIE estudantil, ID Jovem ou comprovante de doacao (120d)",
        ],
        url_oficial: URL_LEI_10048,
      },
      {
        ordem: 2,
        canal: "Secretaria da Vara / Orgao Administrativo / Procon",
        acao:
          "Requeira anotacao de tramitacao prioritaria (CPC art. 1.048 / art. 69-A Lei 9.784/99) " +
          "nos autos ou denuncie recusa de atendimento/meia-entrada ao Procon.",
        documentos_sugeridos: [
          "Peticao simples ou requerimento administrativo de prioridade (60+/80+/doenca)",
          "Print ou recibo de negativa de meia-entrada ou prioridade",
        ],
        url_oficial: URL_CONSUMIDOR_GOV,
      },
    ],
    aviso_legal: AVISO_LEGAL_MOBILIDADE_CIDADANIA,
  };
}
