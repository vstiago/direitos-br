// Motor de domínio modular (Família, CadÚnico, BPC, Checkup & Transição de Emprego).

import {
  AVISO_LEGAL,
  assertZeroPii,
  divHalfUpBigInt,
  formatBrlFromCents,
  fromCents,
  loadParams,
  mulDecimalHalfUp,
  parseDecimalParts,
  perCapitaCents,
  toCents,
  withinPerCapitaLimit,
} from "./core.js";

function normalizePerson(raw) {
  assertZeroPii(raw);
  return {
    idade: Number(raw.idade ?? 0),
    idade_meses: raw.idade_meses !== undefined && raw.idade_meses !== null ? Number(raw.idade_meses) : null,
    renda_mensal_cents: toCents(raw.renda_mensal ?? "0.00"),
    renda_aprendiz_ou_estagio_cents: toCents(raw.renda_aprendiz_ou_estagio ?? "0.00"),
    recebe_bpc: Boolean(raw.recebe_bpc ?? false),
    recebe_aposentadoria_ate_1sm: Boolean(raw.recebe_aposentadoria_ate_1sm ?? false),
    valor_aposentadoria_ate_1sm_cents:
      raw.valor_aposentadoria_ate_1sm !== undefined && raw.valor_aposentadoria_ate_1sm !== null
        ? toCents(raw.valor_aposentadoria_ate_1sm)
        : null,
    recebe_auxilio_inclusao: Boolean(raw.recebe_auxilio_inclusao ?? false),
    pcd: Boolean(raw.pcd ?? false),
    gestante: Boolean(raw.gestante ?? false),
    nutriz: Boolean(raw.nutriz ?? false),
    estudante_ensino_medio_publico: Boolean(raw.estudante_ensino_medio_publico ?? false),
    modalidade_ensino_medio: raw.modalidade_ensino_medio ?? "nenhuma",
    ano_ensino_medio:
      raw.ano_ensino_medio !== undefined && raw.ano_ensino_medio !== null
        ? Number(raw.ano_ensino_medio)
        : null,
    frequencia_escolar_adequada:
      raw.frequencia_escolar_adequada === undefined ? true : Boolean(raw.frequencia_escolar_adequada),
    doador_medula_ossea: Boolean(raw.doador_medula_ossea ?? false),
    pessoa_que_menstrua: Boolean(raw.pessoa_que_menstrua ?? false),
    usa_aparelho_medico_eletrico: Boolean(raw.usa_aparelho_medico_eletrico ?? false),
    proposta_emprego_formal_salario_cents:
      raw.proposta_emprego_formal_salario !== undefined &&
      raw.proposta_emprego_formal_salario !== null
        ? toCents(raw.proposta_emprego_formal_salario)
        : null,
    cpf_regular: raw.cpf_regular === undefined ? true : Boolean(raw.cpf_regular),
  };
}

function normalizeHousehold(raw) {
  assertZeroPii(raw);
  if (!raw || !Array.isArray(raw.membros) || raw.membros.length === 0) {
    throw new Error("A família precisa ter pelo menos 1 membro.");
  }
  return {
    membros: raw.membros.map(normalizePerson),
    cadunico_inscrito: raw.cadunico_inscrito === undefined ? true : Boolean(raw.cadunico_inscrito),
    cadunico_meses_desde_atualizacao: Number(raw.cadunico_meses_desde_atualizacao ?? 0),
    cadunico_em_averiguacao: Boolean(raw.cadunico_em_averiguacao ?? false),
    cpf_responsavel_regular:
      raw.cpf_responsavel_regular === undefined ? true : Boolean(raw.cpf_responsavel_regular),
    indigena_ou_quilombola: Boolean(raw.indigena_ou_quilombola ?? false),
    recebe_bolsa_familia_atualmente: Boolean(raw.recebe_bolsa_familia_atualmente ?? false),
    bolsa_familia_valor_atual_cents: toCents(raw.bolsa_familia_valor_atual ?? "0.00"),
    bolsa_familia_coorte_protecao: raw.bolsa_familia_coorte_protecao ?? "post_2025_07",
    meses_em_regra_protecao: Number(raw.meses_em_regra_protecao ?? 0),
    saiu_bolsa_familia_ha_meses:
      raw.saiu_bolsa_familia_ha_meses !== undefined && raw.saiu_bolsa_familia_ha_meses !== null
        ? Number(raw.saiu_bolsa_familia_ha_meses)
        : null,
    despesas_medicas_continuas_nao_supridas_cents: toCents(
      raw.despesas_medicas_continuas_nao_supridas ?? "0.00",
    ),
    consumo_energia_kwh_mes:
      raw.consumo_energia_kwh_mes !== undefined && raw.consumo_energia_kwh_mes !== null
        ? Number(raw.consumo_energia_kwh_mes)
        : null,
    consumo_agua_m3_mes:
      raw.consumo_agua_m3_mes !== undefined && raw.consumo_agua_m3_mes !== null
        ? Number(raw.consumo_agua_m3_mes)
        : null,
    situacao_rua: Boolean(raw.situacao_rua ?? false),
  };
}

function memberCadunicoIncomeCents(member, params) {
  let total = member.renda_mensal_cents;
  if (member.recebe_bpc) {
    total += toCents(params.bpc_loas.valor_mensal);
  }
  if (member.recebe_aposentadoria_ate_1sm) {
    const apos =
      member.valor_aposentadoria_ate_1sm_cents !== null
        ? member.valor_aposentadoria_ate_1sm_cents
        : toCents(params.salario_minimo.valor);
    total += apos;
  }
  return total;
}

function householdCadunicoIncomeCents(profile, params) {
  let sum = 0n;
  for (const m of profile.membros) {
    sum += memberCadunicoIncomeCents(m, params);
  }
  return sum;
}

function cadunicoIsCurrent(profile, maxMonths = 24) {
  return (
    profile.cadunico_inscrito &&
    profile.cadunico_meses_desde_atualizacao <= maxMonths &&
    !profile.cadunico_em_averiguacao
  );
}

// ---------------------------------------------------------------------------
// 1. Bolsa Família & Regra de Proteção + Simulador de Transição de Emprego
// ---------------------------------------------------------------------------

function computeBfComponents(profile, params) {
  const bf = params.bolsa_familia;
  const totalMembros = profile.membros.length;
  const brc = BigInt(totalMembros) * toCents(bf.brc_por_pessoa);
  const piso = toCents(bf.piso_familiar);
  const bco = piso > brc ? piso - brc : 0n;

  const qtdBpi = profile.membros.filter((m) => m.idade < 7).length;
  const bpi = BigInt(qtdBpi) * toCents(bf.bpi_menor_7_anos);

  const qtd7a17 = profile.membros.filter((m) => m.idade >= 7 && m.idade <= 17).length;
  const qtdGestantes = profile.membros.filter((m) => m.gestante).length;
  const qtdBebes6m = profile.membros.filter(
    (m) => m.idade_meses !== null && m.idade_meses <= 6,
  ).length;
  const qtdNutrizes = profile.membros.filter((m) => m.nutriz).length;
  const qtdNutrizOuBebe = Math.max(qtdBebes6m, qtdNutrizes);

  const bvf =
    BigInt(qtd7a17 + qtdGestantes + qtdNutrizOuBebe) * toCents(bf.bvf_7_a_17_gestante_nutriz);
  const valorIntegral = brc + bco + bpi + bvf;
  return { brc, bco, bpi, bvf, valorIntegral };
}

function protectionBounds(coorte, params) {
  const bf = params.bolsa_familia;
  if (coorte === "pre_2025_07") {
    return {
      limiteCents: toCents(bf.regra_protecao_legada_limite_per_capita),
      mesesMax: bf.regra_protecao_legada_meses,
    };
  }
  return {
    limiteCents: toCents(bf.regra_protecao_atual_limite_per_capita),
    mesesMax: bf.regra_protecao_atual_meses,
  };
}

function evaluateBolsaFamiliaInternal(profile, params) {
  const bf = params.bolsa_familia;
  const totalMembros = profile.membros.length;
  const rendaFamiliar = householdCadunicoIncomeCents(profile, params);
  const rendaPc = perCapitaCents(rendaFamiliar, totalMembros);

  const { brc, bco, bpi, bvf, valorIntegral } = computeBfComponents(profile, params);
  const coorte = profile.bolsa_familia_coorte_protecao;
  const { limiteCents: limiteProtecao, mesesMax: mesesMaxProtecao } = protectionBounds(
    coorte,
    params,
  );
  const limiteEntrada = toCents(bf.limite_entrada_per_capita);
  const cadAtualizado = cadunicoIsCurrent(profile, bf.cadunico_max_meses_atualizacao);

  const pendencias = [];
  if (!profile.cadunico_inscrito) {
    pendencias.push("Família não inscrita no CadÚnico.");
  } else if (profile.cadunico_meses_desde_atualizacao > bf.cadunico_max_meses_atualizacao) {
    pendencias.push(
      `CadÚnico desatualizado há ${profile.cadunico_meses_desde_atualizacao} meses ` +
        `(limite: ${bf.cadunico_max_meses_atualizacao} meses).`,
    );
  }
  if (profile.cadunico_em_averiguacao) {
    pendencias.push("CadÚnico em averiguação cadastral.");
  }
  if (!profile.cpf_responsavel_regular) {
    pendencias.push("CPF da pessoa responsável familiar com pendência na Receita Federal.");
  }

  const retornoGarantidoElegivel =
    profile.saiu_bolsa_familia_ha_meses !== null &&
    profile.saiu_bolsa_familia_ha_meses <= bf.retorno_garantido_meses &&
    !profile.recebe_bolsa_familia_atualmente;

  const withinEntry = withinPerCapitaLimit(rendaFamiliar, totalMembros, limiteEntrada);
  const withinProtection = withinPerCapitaLimit(rendaFamiliar, totalMembros, limiteProtecao);

  let regime = "inelegivel";
  let valorMensal = 0n;
  let mesesRestantes = 0;
  const proximosPassos = [];
  let status;
  let resumo;

  if (withinEntry) {
    valorMensal = valorIntegral;
    if (retornoGarantidoElegivel) {
      regime = "retorno_garantido_elegivel";
      proximosPassos.push(
        `Solicitar reingresso prioritário no CRAS via Retorno Garantido ` +
          `(até ${bf.retorno_garantido_meses} meses após o desligamento).`,
      );
    } else {
      regime = "entrada_integral";
    }

    if (pendencias.length > 0) {
      status = "eligible_pending_cadunico";
      proximosPassos.push(
        "Regularizar CadÚnico/CPF no CRAS mais próximo para evitar bloqueio ou " +
          "habilitar a concessão.",
      );
    } else if (profile.recebe_bolsa_familia_atualmente) {
      status = "already_receiving";
      proximosPassos.push(
        "Manter CadÚnico atualizado a cada 24 meses e condicionalidades de saúde e educação.",
      );
    } else {
      status = "eligible";
      proximosPassos.push(
        "Procurar o CRAS com documento com foto e CPF de todos os membros para " +
          "cadastramento/atualização no CadÚnico.",
      );
    }
    resumo =
      `Elegível ao valor integral de ${formatBrlFromCents(valorMensal)}/mês ` +
      `(renda per capita ${formatBrlFromCents(rendaPc)} <= ${formatBrlFromCents(limiteEntrada)}).`;
  } else if (withinProtection && profile.recebe_bolsa_familia_atualmente) {
    if (profile.meses_em_regra_protecao < mesesMaxProtecao) {
      regime = "regra_de_protecao";
      valorMensal = mulDecimalHalfUp(valorIntegral, bf.regra_protecao_percentual);
      mesesRestantes = mesesMaxProtecao - profile.meses_em_regra_protecao;
      if (pendencias.length > 0) {
        status = "eligible_pending_cadunico";
        proximosPassos.push(
          "Regularizar pendência cadastral no CRAS para preservar a Regra de Proteção.",
        );
      } else {
        status = "already_receiving";
        proximosPassos.push(
          `Benefício mantido em 50% (${formatBrlFromCents(valorMensal)}/mês) pela Regra de ` +
            `Proteção por até mais ${mesesRestantes} meses (coorte ${coorte}).`,
        );
      }
      resumo =
        `Em Regra de Proteção (50% = ${formatBrlFromCents(valorMensal)}/mês, ` +
        `${mesesRestantes} meses restantes de ${mesesMaxProtecao}; renda per capita ` +
        `${formatBrlFromCents(rendaPc)} <= ${formatBrlFromCents(limiteProtecao)}).`;
    } else {
      status = "ineligible";
      resumo =
        `Prazo máximo da Regra de Proteção (${mesesMaxProtecao} meses) concluído. ` +
        `Família conta com Retorno Garantido por ${bf.retorno_garantido_meses} meses.`;
      proximosPassos.push(
        `Caso a renda volte a cair para até ${formatBrlFromCents(limiteEntrada)} ` +
          `por pessoa em até ${bf.retorno_garantido_meses} meses, procurar o CRAS para ` +
          "Retorno Garantido.",
      );
    }
  } else {
    status = "ineligible";
    if (!profile.recebe_bolsa_familia_atualmente && withinProtection) {
      resumo =
        `Renda per capita de ${formatBrlFromCents(rendaPc)} supera o limite de entrada ` +
        `(${formatBrlFromCents(limiteEntrada)}). A Regra de Proteção até ` +
        `${formatBrlFromCents(limiteProtecao)} aplica-se apenas a famílias já beneficiárias.`;
    } else {
      resumo =
        `Renda per capita de ${formatBrlFromCents(rendaPc)} supera os limites do Bolsa Família ` +
        `(entrada ${formatBrlFromCents(limiteEntrada)} / proteção ${formatBrlFromCents(limiteProtecao)}).`;
    }
    if (profile.recebe_bolsa_familia_atualmente) {
      proximosPassos.push(
        `Desligamento com direito ao Retorno Garantido por até ` +
          `${bf.retorno_garantido_meses} meses caso a renda per capita volte a cair.`,
      );
    }
  }

  if (!cadAtualizado && status === "eligible") {
    status = "eligible_pending_cadunico";
  }

  let avisoBf =
    "Atenção contra golpes e boatos: não existe 13º salário federal do Bolsa Família " +
    "(Lei nº 14.601/2023) e o empréstimo consignado com desconto no benefício está " +
    "proibido/extinto (alternativa oficial de crédito produtivo no CadÚnico: Acredita no " +
    "Primeiro Passo, Lei nº 14.995/2024). Desconfie de links por SMS ou WhatsApp";
  avisoBf +=
    params.meta.version >= "2026-10"
      ? "; o calendário oficial de 2027 aguarda publicação pelo MDS."
      : ".";
  proximosPassos.push(avisoBf);

  const valorAnual = valorMensal * 12n;
  return {
    status,
    versao_parametros: params.meta.version,
    total_membros: totalMembros,
    renda_familiar_considerada: fromCents(rendaFamiliar),
    renda_per_capita: fromCents(rendaPc),
    limite_entrada_per_capita: fromCents(limiteEntrada),
    limite_protecao_per_capita: fromCents(limiteProtecao),
    brc: fromCents(brc),
    bco: fromCents(bco),
    bpi: fromCents(bpi),
    bvf: fromCents(bvf),
    valor_integral: fromCents(valorIntegral),
    valor_mensal: fromCents(valorMensal),
    valor_anual: fromCents(valorAnual),
    regime,
    coorte_protecao: coorte,
    meses_maximos_protecao: mesesMaxProtecao,
    meses_restantes_protecao: mesesRestantes,
    retorno_garantido_aplicavel: retornoGarantidoElegivel,
    base_legal: bf.legal_basis,
    resumo,
    pendencias,
    proximos_passos: proximosPassos,
  };
}

export function evaluateBolsaFamilia(bundle, rawProfile, referenceDateIso = null) {
  const { params } = loadParams(bundle, referenceDateIso);
  const profile = normalizeHousehold(rawProfile);
  return evaluateBolsaFamiliaInternal(profile, params);
}

function bolsaFamiliaToProgramResult(result) {
  return {
    programa_id: "bolsa_familia",
    nome: "Programa Bolsa Família",
    status: result.status,
    valor_mensal_estimado: result.valor_mensal,
    valor_anual_estimado: result.valor_anual,
    base_legal: result.base_legal,
    resumo: result.resumo,
    detalhes: {
      regime: result.regime,
      coorte_protecao: result.coorte_protecao,
      brc: result.brc,
      bco: result.bco,
      bpi: result.bpi,
      bvf: result.bvf,
      valor_integral: result.valor_integral,
      renda_per_capita: result.renda_per_capita,
      meses_restantes_protecao: result.meses_restantes_protecao,
      retorno_garantido_aplicavel: result.retorno_garantido_aplicavel,
    },
    pendencias: result.pendencias,
    proximos_passos: result.proximos_passos,
  };
}

export function simulateBolsaFamiliaJobTransition(
  bundle,
  rawProfile,
  salarioBrutoPropostoRaw,
  referenceDateIso = null,
  coorteProtecaoOverride = null,
) {
  const { params } = loadParams(bundle, referenceDateIso);
  const profile = normalizeHousehold(rawProfile);
  const salarioCents = toCents(salarioBrutoPropostoRaw ?? "0.00");
  if (salarioCents < 0n) {
    throw new Error("Salário bruto proposto não pode ser negativo.");
  }

  const bf = params.bolsa_familia;
  const totalMembros = profile.membros.length;
  const coorte =
    coorteProtecaoOverride !== null && coorteProtecaoOverride !== undefined
      ? coorteProtecaoOverride
      : profile.bolsa_familia_coorte_protecao;
  const { limiteCents: limiteProtecao, mesesMax: mesesMaxProtecao } = protectionBounds(
    coorte,
    params,
  );
  const limiteEntrada = toCents(bf.limite_entrada_per_capita);

  const evalAtual = evaluateBolsaFamiliaInternal(profile, params);
  const rendaAtual = toCents(evalAtual.renda_familiar_considerada);
  const rendaPcAtual = toCents(evalAtual.renda_per_capita);
  const valorIntegral = toCents(evalAtual.valor_integral);

  const bfAtual =
    profile.bolsa_familia_valor_atual_cents > 0n
      ? profile.bolsa_familia_valor_atual_cents
      : toCents(evalAtual.valor_mensal);
  const rendaTotalAtual = rendaAtual + bfAtual;

  const rendaPos = rendaAtual + salarioCents;
  const rendaPcPos = perCapitaCents(rendaPos, totalMembros);

  let regimePos;
  let bfDurante;
  let mesesProtecao;
  let bfApos;

  if (withinPerCapitaLimit(rendaPos, totalMembros, limiteEntrada)) {
    regimePos = "integral";
    bfDurante = valorIntegral;
    mesesProtecao = 0;
    bfApos = valorIntegral;
  } else if (withinPerCapitaLimit(rendaPos, totalMembros, limiteProtecao)) {
    regimePos = "regra_de_protecao";
    bfDurante = mulDecimalHalfUp(valorIntegral, bf.regra_protecao_percentual);
    mesesProtecao = mesesMaxProtecao;
    bfApos = 0n;
  } else {
    regimePos = "encerramento_com_retorno_garantido";
    bfDurante = 0n;
    mesesProtecao = 0;
    bfApos = 0n;
  }

  const rendaTotalDurante = rendaPos + bfDurante;
  const ganhoDurante = rendaTotalDurante - rendaTotalAtual;
  const rendaTotalApos = rendaPos + bfApos;
  const ganhoApos = rendaTotalApos - rendaTotalAtual;
  const valeAPena = ganhoDurante > 0n && ganhoApos >= 0n;

  const alertas = [];
  const sm = params.salario_minimo;
  const smUmQuarto = toCents(sm.um_quarto);
  const smMeio = toCents(sm.meio);
  const smValor = toCents(sm.valor);
  const smDois = toCents(sm.dois);

  if (
    withinPerCapitaLimit(rendaAtual, totalMembros, smUmQuarto) &&
    !withinPerCapitaLimit(rendaPos, totalMembros, smUmQuarto)
  ) {
    alertas.push(
      `Renda per capita ultrapassa 1/4 SM (${formatBrlFromCents(smUmQuarto)}): ` +
        "pode impactar critério administrativo do BPC/LOAS (avaliar Auxílio-Inclusão se PcD).",
    );
  }
  if (
    withinPerCapitaLimit(rendaAtual, totalMembros, smMeio) &&
    !withinPerCapitaLimit(rendaPos, totalMembros, smMeio)
  ) {
    alertas.push(
      `Renda per capita ultrapassa 1/2 SM (${formatBrlFromCents(smMeio)}): ` +
        "migra da TSEE 80 kWh gratuita para Desconto Social (120 kWh CDE, até 1 SM/capita) " +
        "e cessa elegibilidade para Água Social, Gás do Povo e Pé-de-Meia.",
    );
  }
  if (
    withinPerCapitaLimit(rendaAtual, totalMembros, smValor) &&
    !withinPerCapitaLimit(rendaPos, totalMembros, smValor)
  ) {
    alertas.push(
      `Renda per capita ultrapassa 1 SM (${formatBrlFromCents(smValor)}): ` +
        "encerra também o Desconto Social de energia elétrica.",
    );
  }
  if (rendaAtual <= smDois && rendaPos > smDois) {
    alertas.push(
      `Renda familiar total ultrapassa 2 SM (${formatBrlFromCents(smDois)}): ` +
        "encerra elegibilidade à ID Jovem.",
    );
  }

  let resumo;
  if (regimePos === "integral") {
    resumo =
      `Com salário de ${formatBrlFromCents(salarioCents)}, a família permanece dentro ` +
      `da linha de entrada (${formatBrlFromCents(rendaPcPos)}/pessoa) e mantém 100% do ` +
      `Bolsa Família (${formatBrlFromCents(bfDurante)}). ` +
      `Ganho líquido: +${formatBrlFromCents(ganhoDurante)}/mês.`;
  } else if (regimePos === "regra_de_protecao") {
    resumo =
      `Aciona Regra de Proteção (coorte ${coorte}, ${mesesProtecao} meses): Bolsa Família ` +
      `passa para ${formatBrlFromCents(bfDurante)}/mês (50%) e renda total vai para ` +
      `${formatBrlFromCents(rendaTotalDurante)}/mês (variação: ${formatBrlFromCents(ganhoDurante)}/mês ` +
      `durante a proteção; ${formatBrlFromCents(ganhoApos)}/mês após encerramento).`;
  } else {
    resumo =
      `Renda per capita de ${formatBrlFromCents(rendaPcPos)} supera o teto da Regra de Proteção ` +
      `(${formatBrlFromCents(limiteProtecao)}). O Bolsa Família é encerrado com Retorno Garantido ` +
      `por ${bf.retorno_garantido_meses} meses; renda mensal líquida varia ` +
      `${formatBrlFromCents(ganhoApos)}/mês.`;
  }

  return {
    versao_parametros: params.meta.version,
    coorte_protecao: coorte,
    salario_bruto_proposto: fromCents(salarioCents),
    renda_familiar_atual: fromCents(rendaAtual),
    renda_per_capita_atual: fromCents(rendaPcAtual),
    bolsa_familia_atual: fromCents(bfAtual),
    renda_total_atual: fromCents(rendaTotalAtual),
    renda_familiar_pos_emprego: fromCents(rendaPos),
    renda_per_capita_pos_emprego: fromCents(rendaPcPos),
    regime_pos_emprego: regimePos,
    meses_duracao_regra_protecao: mesesProtecao,
    bolsa_familia_durante_protecao: fromCents(bfDurante),
    renda_total_durante_protecao: fromCents(rendaTotalDurante),
    ganho_liquido_mensal_durante_protecao: fromCents(ganhoDurante),
    renda_total_apos_protecao: fromCents(rendaTotalApos),
    ganho_liquido_mensal_apos_protecao: fromCents(ganhoApos),
    retorno_garantido_meses: bf.retorno_garantido_meses,
    vale_a_pena_financeiramente: valeAPena,
    alertas_outros_programas: alertas,
    resumo,
    base_legal: bf.legal_basis,
  };
}

// ---------------------------------------------------------------------------
// 2. BPC / LOAS (trilha dupla) & Auxílio-Inclusão
// ---------------------------------------------------------------------------

function auditTracksForMember(candidateIndex, profile, params) {
  const bpc = params.bpc_loas;
  const totalMembros = profile.membros.length;
  const limitePc = toCents(bpc.limite_per_capita_administrativo);
  const bpcValor = toCents(bpc.valor_mensal);
  const smValor = toCents(params.salario_minimo.valor);

  let baseTotal = 0n;
  const incluidosBase = [];
  const excluidosBase = [];

  profile.membros.forEach((member, idx) => {
    if (member.renda_mensal_cents > 0n) {
      baseTotal += member.renda_mensal_cents;
      incluidosBase.push(
        `Membro ${idx} (idade ${member.idade}): renda mensal ` +
          `${formatBrlFromCents(member.renda_mensal_cents)}`,
      );
    }
    if (member.renda_aprendiz_ou_estagio_cents > 0n) {
      excluidosBase.push(
        `Membro ${idx}: renda de aprendiz/estágio ` +
          `${formatBrlFromCents(member.renda_aprendiz_ou_estagio_cents)} ` +
          "excluída (Lei 8.742/1993, art. 20, §9º).",
      );
    }
    if (member.recebe_auxilio_inclusao) {
      excluidosBase.push(
        `Membro ${idx}: Auxílio-Inclusão excluído do cálculo familiar ` +
          "(Lei 8.742/1993, art. 26-A / Lei 14.176/2021).",
      );
    }
    if (member.recebe_bpc && idx !== candidateIndex) {
      if (member.idade >= bpc.idade_minima_idoso || member.pcd) {
        excluidosBase.push(
          `Membro ${idx}: outro BPC de idoso/PcD excluído ` +
            "(Lei 8.742/1993, art. 20, §14º).",
        );
      } else {
        baseTotal += bpcValor;
        incluidosBase.push(`Membro ${idx}: BPC ${formatBrlFromCents(bpcValor)}`);
      }
    }
    if (member.recebe_aposentadoria_ate_1sm) {
      const aposVal =
        member.valor_aposentadoria_ate_1sm_cents !== null
          ? member.valor_aposentadoria_ate_1sm_cents
          : smValor;
      if (
        idx !== candidateIndex &&
        aposVal <= smValor &&
        (member.idade >= bpc.idade_minima_idoso || member.pcd)
      ) {
        excluidosBase.push(
          `Membro ${idx}: benefício previdenciário de até 1 SM (${formatBrlFromCents(aposVal)}) ` +
            "excluído (Lei 8.742/1993, art. 20, §14º).",
        );
      } else if (idx !== candidateIndex) {
        baseTotal += aposVal;
        incluidosBase.push(`Membro ${idx}: aposentadoria/pensão ${formatBrlFromCents(aposVal)}`);
      }
    }
  });

  // Trilha 1: Administrativa INSS
  const adminIncluidos = [...incluidosBase];
  const adminExcluidos = [...excluidosBase];
  let adminTotal = baseTotal;
  if (profile.bolsa_familia_valor_atual_cents > 0n) {
    adminTotal += profile.bolsa_familia_valor_atual_cents;
    adminIncluidos.push(
      `Bolsa Família (${formatBrlFromCents(profile.bolsa_familia_valor_atual_cents)}) computado na via ` +
        "administrativa (Decreto nº 12.534/2025).",
    );
  }
  if (profile.despesas_medicas_continuas_nao_supridas_cents > 0n) {
    adminExcluidos.push(
      `Despesas médicas contínuas ` +
        `(${formatBrlFromCents(profile.despesas_medicas_continuas_nao_supridas_cents)}) ` +
        "não são deduzidas na análise administrativa padrão do INSS.",
    );
  }
  const adminOk = withinPerCapitaLimit(adminTotal, totalMembros, limitePc);
  const adminPc = perCapitaCents(adminTotal, totalMembros);
  const adminTrack = {
    elegivel: adminOk,
    renda_considerada: fromCents(adminTotal),
    renda_per_capita: fromCents(adminPc),
    limite_per_capita: fromCents(limitePc),
    itens_incluidos: adminIncluidos,
    itens_excluidos: adminExcluidos,
    observacao:
      `Critério administrativo INSS (<= 1/4 SM = ${formatBrlFromCents(limitePc)}/capita) ` +
      `${adminOk ? "atendido" : "não atendido"} com per capita de ${formatBrlFromCents(adminPc)}.`,
  };

  // Trilha 2: Judicial
  const judicialIncluidos = [...incluidosBase];
  const judicialExcluidos = [...excluidosBase];
  let judicialTotal = baseTotal;

  if (profile.bolsa_familia_valor_atual_cents > 0n) {
    judicialExcluidos.push(
      `Bolsa Família (${formatBrlFromCents(profile.bolsa_familia_valor_atual_cents)}) excluído na via ` +
        "judicial (entendimento consolidado TNU/STF de proteção ao mínimo existencial).",
    );
  }
  if (profile.despesas_medicas_continuas_nao_supridas_cents > 0n) {
    judicialTotal =
      judicialTotal > profile.despesas_medicas_continuas_nao_supridas_cents
        ? judicialTotal - profile.despesas_medicas_continuas_nao_supridas_cents
        : 0n;
    judicialExcluidos.push(
      `Dedução de despesas médicas contínuas não supridas pelo SUS: ` +
        `-${formatBrlFromCents(profile.despesas_medicas_continuas_nao_supridas_cents)} ` +
        "(STF Tema 27 / STJ Tema 185).",
    );
  }

  const judicialOk = withinPerCapitaLimit(judicialTotal, totalMembros, limitePc);
  const judicialPc = perCapitaCents(judicialTotal, totalMembros);
  const judicialTrack = {
    elegivel: judicialOk,
    renda_considerada: fromCents(judicialTotal),
    renda_per_capita: fromCents(judicialPc),
    limite_per_capita: fromCents(limitePc),
    itens_incluidos: judicialIncluidos,
    itens_excluidos: judicialExcluidos,
    observacao:
      "Critério judicial (<= 1/4 SM com deduções e exclusão do Bolsa Família) " +
      `${judicialOk ? "atendido" : "não atendido"} com per capita de ${formatBrlFromCents(judicialPc)}.`,
  };

  return { adminTrack, judicialTrack };
}

function evaluateBpcLoasInternal(profile, params) {
  const bpc = params.bpc_loas;
  const bpcValorMensal = toCents(bpc.valor_mensal);
  const bpcValorAnual = bpcValorMensal * BigInt(bpc.parcelas_anuais);
  const auxIncValor = toCents(bpc.auxilio_inclusao_valor);
  const auxIncLimite = toCents(bpc.auxilio_inclusao_limite_remuneracao);
  const cadAtualizado = cadunicoIsCurrent(profile, bpc.cadunico_max_meses_atualizacao);

  const pendenciasCad = [];
  if (!profile.cadunico_inscrito) {
    pendenciasCad.push("CadÚnico obrigatório para requerimento e manutenção do BPC/LOAS.");
  } else if (profile.cadunico_meses_desde_atualizacao > bpc.cadunico_max_meses_atualizacao) {
    pendenciasCad.push(
      `CadÚnico desatualizado há ${profile.cadunico_meses_desde_atualizacao} meses ` +
        `(máximo: ${bpc.cadunico_max_meses_atualizacao} meses).`,
    );
  }
  if (profile.cadunico_em_averiguacao) {
    pendenciasCad.push("CadÚnico em averiguação cadastral.");
  }
  if (!profile.cpf_responsavel_regular) {
    pendenciasCad.push("CPF da pessoa responsável familiar irregular na Receita Federal.");
  }

  const auditorias = [];
  let elegiveisAdmin = 0;
  let elegiveisPendentes = 0;
  let elegiveisJudiciais = 0;
  let jaRecebendoBpc = 0;
  let elegiveisInclusao = 0;

  profile.membros.forEach((member, idx) => {
    const isIdoso = member.idade >= bpc.idade_minima_idoso;
    const criterio = isIdoso ? "idoso_65_mais" : member.pcd ? "pcd" : "nao_enquadrado";
    const { adminTrack, judicialTrack } = auditTracksForMember(idx, profile, params);

    let elegivelInclusao = false;
    let valorInclusao = null;
    let motivoInclusao = "";

    if (member.recebe_auxilio_inclusao) {
      motivoInclusao = "Já recebe Auxílio-Inclusão.";
    } else if (
      member.pcd &&
      member.recebe_bpc &&
      member.proposta_emprego_formal_salario_cents !== null
    ) {
      const salario = member.proposta_emprego_formal_salario_cents;
      if (salario > 0n && salario <= auxIncLimite) {
        elegivelInclusao = true;
        valorInclusao = fromCents(auxIncValor);
        elegiveisInclusao += 1;
        motivoInclusao =
          `Titular de BPC PcD com salário formal proposto de ${formatBrlFromCents(salario)} ` +
          `(<= 2 SM = ${formatBrlFromCents(auxIncLimite)}).`;
      } else if (salario > auxIncLimite) {
        motivoInclusao =
          `Salário proposto (${formatBrlFromCents(salario)}) excede o teto de 2 SM ` +
          `(${formatBrlFromCents(auxIncLimite)}) do Auxílio-Inclusão.`;
      }
    }

    if (criterio === "nao_enquadrado") {
      return;
    }

    let memberStatus;
    let valorM = null;
    let valorA = null;

    if (member.recebe_bpc) {
      memberStatus = "already_receiving";
      valorM = fromCents(bpcValorMensal);
      valorA = fromCents(bpcValorAnual);
      jaRecebendoBpc += 1;
    } else if (member.recebe_aposentadoria_ate_1sm || member.recebe_auxilio_inclusao) {
      memberStatus = "ineligible";
    } else if (adminTrack.elegivel) {
      valorM = fromCents(bpcValorMensal);
      valorA = fromCents(bpcValorAnual);
      if (pendenciasCad.length > 0 || !member.cpf_regular || !cadAtualizado) {
        memberStatus = "eligible_pending_cadunico";
        elegiveisPendentes += 1;
      } else {
        memberStatus = "eligible";
        elegiveisAdmin += 1;
      }
    } else if (judicialTrack.elegivel) {
      memberStatus = "potentially_eligible_judicial";
      valorM = fromCents(bpcValorMensal);
      valorA = fromCents(bpcValorAnual);
      elegiveisJudiciais += 1;
    } else {
      memberStatus = "ineligible";
    }

    auditorias.push({
      membro_indice: idx,
      idade: member.idade,
      pcd: member.pcd,
      criterio_enquadramento: criterio,
      status: memberStatus,
      trilha_administrativa: adminTrack,
      trilha_judicial: judicialTrack,
      valor_mensal_bpc: valorM,
      valor_anual_bpc: valorA,
      elegivel_auxilio_inclusao: elegivelInclusao,
      valor_mensal_auxilio_inclusao: valorInclusao,
      motivo_auxilio_inclusao: motivoInclusao,
    });
  });

  const bpcPendencias = [...pendenciasCad];
  profile.membros.forEach((member, idx) => {
    if ((member.idade >= bpc.idade_minima_idoso || member.pcd) && !member.cpf_regular) {
      bpcPendencias.push(`Membro ${idx} com CPF irregular na Receita Federal.`);
    }
  });

  let bpcStatus;
  let bpcValorM;
  let bpcValorA;
  let bpcResumo;
  const bpcPassos = [];

  if (elegiveisAdmin > 0) {
    bpcStatus = "eligible";
    bpcValorM = bpcValorMensal * BigInt(elegiveisAdmin);
    bpcValorA = bpcValorAnual * BigInt(elegiveisAdmin);
    bpcResumo =
      `${elegiveisAdmin} membro(s) elegível(is) pela via administrativa do INSS ` +
      `(${formatBrlFromCents(bpcValorMensal)}/mês por beneficiário, 12 parcelas/ano — sem 13º).`;
    bpcPassos.push(
      "Requerer pelo Meu INSS ou telefone 135 após garantir CadÚnico atualizado e biometria.",
    );
  } else if (elegiveisPendentes > 0) {
    bpcStatus = "eligible_pending_cadunico";
    bpcValorM = bpcValorMensal * BigInt(elegiveisPendentes);
    bpcValorA = bpcValorAnual * BigInt(elegiveisPendentes);
    bpcResumo =
      `${elegiveisPendentes} membro(s) cumprem critério de renda no INSS, mas dependem ` +
      "de regularização no CadÚnico/CPF.";
    bpcPassos.push("Atualizar o CadÚnico no CRAS antes de protocolar o pedido no Meu INSS.");
  } else if (elegiveisJudiciais > 0) {
    bpcStatus = "potentially_eligible_judicial";
    bpcValorM = bpcValorMensal * BigInt(elegiveisJudiciais);
    bpcValorA = bpcValorAnual * BigInt(elegiveisJudiciais);
    bpcResumo =
      `${elegiveisJudiciais} membro(s) potencialmente elegível(is) pela via judicial ` +
      "(exclusão do Bolsa Família e/ou dedução de despesas médicas contínuas não supridas).";
    bpcPassos.push(
      "Protocolar requerimento no INSS para obter negativa formal e buscar a Defensoria " +
        "Pública da União (DPU) ou Juizado Especial Federal com laudos e recibos médicos.",
    );
  } else if (jaRecebendoBpc > 0) {
    bpcStatus = "already_receiving";
    bpcValorM = bpcValorMensal * BigInt(jaRecebendoBpc);
    bpcValorA = bpcValorAnual * BigInt(jaRecebendoBpc);
    bpcResumo = `${jaRecebendoBpc} membro(s) já recebem BPC/LOAS (${formatBrlFromCents(bpcValorM)}/mês).`;
    bpcPassos.push("Manter CadÚnico atualizado a cada 24 meses para evitar bloqueio.");
  } else {
    bpcStatus = "ineligible";
    bpcValorM = 0n;
    bpcValorA = 0n;
    bpcResumo =
      auditorias.length > 0
        ? "Há membro(s) idoso(s)/PcD, mas sem enquadramento de renda nas trilhas " +
          "administrativa e judicial (ou já recebe benefício previdenciário inacumulável)."
        : "Nenhum membro com 65+ anos ou pessoa com deficiência informado no grupo.";
  }

  const bpcPrograma = {
    programa_id: "bpc_loas",
    nome: "BPC / LOAS",
    status: bpcStatus,
    valor_mensal_estimado: fromCents(bpcValorM),
    valor_anual_estimado: fromCents(bpcValorA),
    base_legal: bpc.legal_basis,
    resumo: bpcResumo,
    detalhes: {
      valor_unitario_mensal: fromCents(bpcValorMensal),
      parcelas_anuais: bpc.parcelas_anuais,
      limite_per_capita: fromCents(toCents(bpc.limite_per_capita_administrativo)),
      elegiveis_administrativo: elegiveisAdmin,
      elegiveis_pendentes_cadunico: elegiveisPendentes,
      potencial_judicial: elegiveisJudiciais,
      ja_recebendo: jaRecebendoBpc,
    },
    pendencias: bpcPendencias,
    proximos_passos: bpcPassos,
  };

  const jaInclusao = profile.membros.filter((m) => m.recebe_auxilio_inclusao).length;
  let incStatus;
  let incValorM;
  let incValorA;
  let incResumo;
  let incPassos;

  if (elegiveisInclusao > 0) {
    incStatus = "eligible";
    incValorM = auxIncValor * BigInt(elegiveisInclusao);
    incValorA = incValorM * 12n;
    incResumo =
      `${elegiveisInclusao} titular(es) de BPC PcD elegível(is) ao Auxílio-Inclusão de ` +
      `${formatBrlFromCents(auxIncValor)}/mês ao ingressar em emprego formal até 2 SM.`;
    incPassos = [
      "Solicitar Auxílio-Inclusão no Meu INSS ou Central 135 ao iniciar contrato formal " +
        "(o BPC fica suspenso e pode ser reativado sem nova perícia se o emprego terminar).",
    ];
  } else if (jaInclusao > 0) {
    incStatus = "already_receiving";
    incValorM = auxIncValor * BigInt(jaInclusao);
    incValorA = incValorM * 12n;
    incResumo = `${jaInclusao} membro(s) já recebem Auxílio-Inclusão (${formatBrlFromCents(incValorM)}/mês).`;
    incPassos = ["Manter remuneração formal dentro do limite de 2 SM e CadÚnico atualizado."];
  } else {
    incStatus = "ineligible";
    incValorM = 0n;
    incValorA = 0n;
    incResumo =
      "Aplicável a pessoa com deficiência que já recebe BPC e inicia atividade " +
      `remunerada com salário de até ${formatBrlFromCents(auxIncLimite)} (2 SM).`;
    incPassos = [];
  }

  const auxilioInclusaoPrograma = {
    programa_id: "auxilio_inclusao",
    nome: "Auxílio-Inclusão",
    status: incStatus,
    valor_mensal_estimado: fromCents(incValorM),
    valor_anual_estimado: fromCents(incValorA),
    base_legal: "Lei nº 14.176/2021; Lei nº 8.742/1993, art. 26-A",
    resumo: incResumo,
    detalhes: {
      valor_unitario_mensal: fromCents(auxIncValor),
      limite_remuneracao_formal: fromCents(auxIncLimite),
      elegiveis: elegiveisInclusao,
    },
    pendencias: [],
    proximos_passos: incPassos,
  };

  return {
    versao_parametros: params.meta.version,
    bpc_programa: bpcPrograma,
    auxilio_inclusao_programa: auxilioInclusaoPrograma,
    auditorias_membros: auditorias,
  };
}

export function evaluateBpcLoas(bundle, rawProfile, referenceDateIso = null) {
  const { params } = loadParams(bundle, referenceDateIso);
  const profile = normalizeHousehold(rawProfile);
  return evaluateBpcLoasInternal(profile, params);
}

// ---------------------------------------------------------------------------
// 3. Tarifas Sociais (Energia & Água) e Gás do Povo
// ---------------------------------------------------------------------------

function evaluateTarifaSocialEnergiaInternal(
  profile,
  params,
  { tarifa_b1_kwh = null, cde_kwh = null } = {},
) {
  const rateB1 =
    tarifa_b1_kwh !== undefined && tarifa_b1_kwh !== null && String(tarifa_b1_kwh).trim() !== ""
      ? parseDecimalParts(String(tarifa_b1_kwh).trim())
      : null;
  const rateCde =
    cde_kwh !== undefined && cde_kwh !== null && String(cde_kwh).trim() !== ""
      ? parseDecimalParts(String(cde_kwh).trim())
      : null;
  if (rateB1 !== null && rateB1.intVal < 0n) {
    throw new Error("tarifa_b1_kwh não pode ser negativa.");
  }
  if (rateCde !== null && rateCde.intVal < 0n) {
    throw new Error("cde_kwh não pode ser negativa.");
  }

  const tsee = params.tarifa_social_energia;
  const totalMembros = profile.membros.length;
  const rendaTotal = householdCadunicoIncomeCents(profile, params);
  const rendaPc = perCapitaCents(rendaTotal, totalMembros);
  const cadAtualizado = cadunicoIsCurrent(profile, tsee.cadunico_max_meses_atualizacao);

  const temBpc = profile.membros.some((m) => m.recebe_bpc);
  const temAparelhoMedico = profile.membros.some((m) => m.usa_aparelho_medico_eletrico);

  const limiteMeio = toCents(tsee.tsee_limite_per_capita_cadunico);
  const limite3Sm = toCents(tsee.tsee_limite_renda_familiar_aparelho_medico);
  const limiteUmSm = toCents(tsee.desconto_social_limite_per_capita_max);

  const ateMeioSm = withinPerCapitaLimit(rendaTotal, totalMembros, limiteMeio);
  const ate3SmFamiliar = rendaTotal <= limite3Sm;
  const ateUmSm = withinPerCapitaLimit(rendaTotal, totalMembros, limiteUmSm);

  const pendencias = [];
  if (!profile.cadunico_inscrito && !temBpc) {
    pendencias.push("Necessário estar inscrito no CadÚnico (ou possuir titular de BPC).");
  } else if (
    profile.cadunico_inscrito &&
    profile.cadunico_meses_desde_atualizacao > tsee.cadunico_max_meses_atualizacao
  ) {
    pendencias.push(
      `CadÚnico desatualizado há ${profile.cadunico_meses_desde_atualizacao} meses ` +
        `(máximo: ${tsee.cadunico_max_meses_atualizacao} meses).`,
    );
  }
  if (profile.cadunico_em_averiguacao) {
    pendencias.push("CadÚnico em averiguação cadastral.");
  }

  const motivosFaixa1 = [];
  if (ateMeioSm) {
    motivosFaixa1.push(`renda per capita <= 1/2 SM (${formatBrlFromCents(limiteMeio)})`);
  }
  if (temBpc) {
    motivosFaixa1.push("titular de BPC/LOAS no domicílio");
  }
  // Lei nº 15.235/2025 / REN ANEEL nº 1.147/2025 art. 177, § 1º:
  // indígena/quilombola exige CadÚnico <= 1/2 SM ou BPC.
  if (profile.indigena_ou_quilombola && (ateMeioSm || temBpc)) {
    if (profile.cadunico_inscrito || temBpc) {
      motivosFaixa1.push(
        `família indígena ou quilombola no CadÚnico com renda per capita <= 1/2 SM ` +
          `(${formatBrlFromCents(limiteMeio)}) ou BPC`,
      );
    } else {
      motivosFaixa1.push(
        `família indígena ou quilombola com renda per capita <= 1/2 SM ` +
          `(${formatBrlFromCents(limiteMeio)}) — exige inscrição no CadÚnico`,
      );
    }
  }
  if (temAparelhoMedico && ate3SmFamiliar) {
    motivosFaixa1.push(
      `uso contínuo de aparelho médico elétrico com renda familiar <= 3 SM (${formatBrlFromCents(limite3Sm)})`,
    );
  }

  const consumoInfo =
    profile.consumo_energia_kwh_mes !== null
      ? ` Consumo informado: ${profile.consumo_energia_kwh_mes} kWh/mês.`
      : "";

  const notaRen1147 =
    "REN ANEEL nº 1.147/2025 (art. 177, § 5º): o endereço do CadÚnico/BPC deve coincidir " +
    "com o da unidade consumidora ou, em caso de divergência, ter no mínimo o mesmo código " +
    "IBGE do município.";
  const alertaTributos =
    `Atenção: ICMS estadual e COSIP/CIP municipal podem continuar incidindo na fatura ` +
    `mesmo dentro da faixa de até ${tsee.tsee_faixa_gratuita_kwh} kWh/mês.`;

  let valorMensal = null;
  let valorAnual = null;
  let status;
  let resumo;
  let passos;
  let faixa;

  if (motivosFaixa1.length > 0) {
    status =
      (cadAtualizado || temBpc) && !profile.cadunico_em_averiguacao
        ? "eligible"
        : "eligible_pending_cadunico";
    resumo =
      `Elegível à Faixa 1 — TSEE (100% gratuita até ${tsee.tsee_faixa_gratuita_kwh} kWh/mês) ` +
      `por: ${motivosFaixa1.join(", ")}.${consumoInfo}`;
    passos = [
      "Concessionária aplica de forma automática pelo cruzamento com o CadÚnico/BPC; " +
        "caso não conste na fatura, apresentar número do NIS/NB na distribuidora.",
      notaRen1147,
      alertaTributos,
    ];
    faixa = "faixa_1_tsee_80kwh";
    if (rateB1 !== null) {
      const consumoEfetivo =
        profile.consumo_energia_kwh_mes !== null
          ? Math.min(profile.consumo_energia_kwh_mes, tsee.tsee_faixa_gratuita_kwh)
          : tsee.tsee_faixa_gratuita_kwh;
      const mensalCents = divHalfUpBigInt(
        BigInt(consumoEfetivo) * rateB1.intVal * 100n,
        10n ** BigInt(rateB1.scale),
      );
      valorMensal = fromCents(mensalCents);
      valorAnual = fromCents(mensalCents * 12n);
    }
  } else if (ateUmSm && !ateMeioSm) {
    status = cadAtualizado ? "eligible" : "eligible_pending_cadunico";
    resumo =
      `Elegível à Faixa 2 — Desconto Social (isenção de encargo CDE até ` +
      `${tsee.desconto_social_faixa_cde_kwh} kWh/mês; ` +
      `renda per capita ${formatBrlFromCents(rendaPc)} entre 1/2 SM e 1 SM).${consumoInfo}`;
    passos = [
      "Manter CadÚnico atualizado na faixa até 1 SM/capita para aplicação automática na " +
        "conta de luz (Lei nº 15.235/2025).",
      notaRen1147,
      alertaTributos,
    ];
    faixa = "faixa_2_desconto_social_120kwh";
    if (rateCde !== null) {
      const consumoEfetivo =
        profile.consumo_energia_kwh_mes !== null
          ? Math.min(profile.consumo_energia_kwh_mes, tsee.desconto_social_faixa_cde_kwh)
          : tsee.desconto_social_faixa_cde_kwh;
      const mensalCents = divHalfUpBigInt(
        BigInt(consumoEfetivo) * rateCde.intVal * 100n,
        10n ** BigInt(rateCde.scale),
      );
      valorMensal = fromCents(mensalCents);
      valorAnual = fromCents(mensalCents * 12n);
    }
  } else {
    status = "ineligible";
    resumo =
      `Renda per capita de ${formatBrlFromCents(rendaPc)} supera os limites da TSEE ` +
      "(1/2 SM) e do Desconto Social (1 SM), sem enquadramento em BPC " +
      "ou aparelho médico até 3 SM (indígena/quilombola exige CadÚnico <= 1/2 SM ou BPC " +
      "conforme Lei nº 15.235/2025).";
    passos = [];
    faixa = "inelegivel";
  }

  return {
    programa_id: "tarifa_social_energia",
    nome: "Tarifa Social de Energia Elétrica / Desconto Social (Luz do Povo)",
    status,
    valor_mensal_estimado: valorMensal,
    valor_anual_estimado: valorAnual,
    base_legal: tsee.legal_basis,
    resumo,
    detalhes: {
      faixa,
      tsee_faixa_gratuita_kwh: tsee.tsee_faixa_gratuita_kwh,
      desconto_social_faixa_cde_kwh: tsee.desconto_social_faixa_cde_kwh,
      renda_per_capita: fromCents(rendaPc),
      renda_familiar_total: fromCents(rendaTotal),
      consumo_kwh_informado: profile.consumo_energia_kwh_mes,
    },
    pendencias,
    proximos_passos: passos,
  };
}

export function evaluateTarifaSocialEnergia(
  bundle,
  rawProfile,
  referenceDateIso = null,
  options = {},
) {
  if (options && typeof options === "object") {
    assertZeroPii(options);
  }
  const { params } = loadParams(bundle, referenceDateIso);
  const profile = normalizeHousehold(rawProfile);
  return evaluateTarifaSocialEnergiaInternal(profile, params, options);
}

function evaluateTarifaSocialAguaInternal(profile, params) {
  const agua = params.tarifa_social_agua;
  const totalMembros = profile.membros.length;
  const rendaTotal = householdCadunicoIncomeCents(profile, params);
  const rendaPc = perCapitaCents(rendaTotal, totalMembros);
  const cadAtualizado = cadunicoIsCurrent(profile, agua.cadunico_max_meses_atualizacao);

  const temBpc = profile.membros.some((m) => m.recebe_bpc);
  const limiteMeio = toCents(agua.limite_per_capita_cadunico);
  const ateMeioSm = withinPerCapitaLimit(rendaTotal, totalMembros, limiteMeio);

  const pendencias = [];
  if (!profile.cadunico_inscrito && !temBpc) {
    pendencias.push("Inscrição no CadÚnico ou titularidade de BPC é obrigatória.");
  } else if (
    profile.cadunico_inscrito &&
    profile.cadunico_meses_desde_atualizacao > agua.cadunico_max_meses_atualizacao
  ) {
    pendencias.push(
      `CadÚnico desatualizado há ${profile.cadunico_meses_desde_atualizacao} meses ` +
        `(limite: ${agua.cadunico_max_meses_atualizacao} meses).`,
    );
  }
  if (profile.cadunico_em_averiguacao) {
    pendencias.push("CadÚnico em averiguação cadastral.");
  }

  let status;
  let resumo;
  let passos;

  if (ateMeioSm || temBpc) {
    status =
      (cadAtualizado || temBpc) && !profile.cadunico_em_averiguacao
        ? "eligible"
        : "eligible_pending_cadunico";
    const consumoTxt =
      profile.consumo_agua_m3_mes !== null
        ? ` Consumo informado: ${profile.consumo_agua_m3_mes} m³/mês.`
        : "";
    resumo =
      `Elegível a 50% de desconto na tarifa de água e esgoto até ${agua.faixa_consumo_m3} ` +
      `m³/mês (CadÚnico <= 1/2 SM ou BPC).${consumoTxt}`;
    passos = [
      "Verificar aplicação automática na conta de água; se ausente, solicitar na " +
        "prestadora local de saneamento com comprovante do CadÚnico ou BPC.",
    ];
  } else {
    status = "ineligible";
    resumo =
      `Renda per capita (${formatBrlFromCents(rendaPc)}) acima de 1/2 SM ` +
      `(${formatBrlFromCents(limiteMeio)}) e sem beneficiário de BPC.`;
    passos = [];
  }

  return {
    programa_id: "tarifa_social_agua",
    nome: "Tarifa Social de Água e Esgoto",
    status,
    valor_mensal_estimado: null,
    valor_anual_estimado: null,
    base_legal: agua.legal_basis,
    resumo,
    detalhes: {
      desconto_percentual: agua.desconto_percentual,
      faixa_consumo_m3: agua.faixa_consumo_m3,
      renda_per_capita: fromCents(rendaPc),
      consumo_m3_informado: profile.consumo_agua_m3_mes,
    },
    pendencias,
    proximos_passos: passos,
  };
}

function evaluateGasDoPovoInternal(profile, params) {
  const gas = params.gas_do_povo;
  const totalMembros = profile.membros.length;
  const rendaTotal = householdCadunicoIncomeCents(profile, params);
  const rendaPc = perCapitaCents(rendaTotal, totalMembros);
  const limiteMeio = toCents(gas.limite_per_capita_cadunico);
  const ateMeioSm = withinPerCapitaLimit(rendaTotal, totalMembros, limiteMeio);
  const cadAtualizado = cadunicoIsCurrent(profile, gas.cadunico_max_meses_atualizacao);

  const pendencias = [];
  if (!profile.cadunico_inscrito) {
    pendencias.push("Inscrição no CadÚnico obrigatória.");
  } else if (profile.cadunico_meses_desde_atualizacao > gas.cadunico_max_meses_atualizacao) {
    pendencias.push(
      `CadÚnico desatualizado há ${profile.cadunico_meses_desde_atualizacao} meses ` +
        `(máximo: ${gas.cadunico_max_meses_atualizacao} meses).`,
    );
  }
  if (profile.cadunico_em_averiguacao) {
    pendencias.push("Cadastro em averiguação cadastral no CadÚnico.");
  }
  if (!profile.cpf_responsavel_regular) {
    pendencias.push("CPF da pessoa responsável familiar com pendência na Receita Federal.");
  }

  if (totalMembros < gas.minimo_membros_familia) {
    return {
      programa_id: "gas_do_povo",
      nome: "Programa Gás do Povo",
      status: "ineligible",
      valor_mensal_estimado: null,
      valor_anual_estimado: null,
      base_legal: gas.legal_basis,
      resumo:
        `Família unipessoal (${totalMembros} pessoa): o Programa Gás do Povo exige ` +
        `no mínimo ${gas.minimo_membros_familia} integrantes no mesmo CadÚnico.`,
      detalhes: { total_membros: totalMembros, recargas_por_ano: 0 },
      pendencias,
      proximos_passos: [],
    };
  }

  if (!ateMeioSm) {
    return {
      programa_id: "gas_do_povo",
      nome: "Programa Gás do Povo",
      status: "ineligible",
      valor_mensal_estimado: null,
      valor_anual_estimado: null,
      base_legal: gas.legal_basis,
      resumo:
        `Renda per capita de ${formatBrlFromCents(rendaPc)} supera o limite de 1/2 SM ` +
        `(${formatBrlFromCents(limiteMeio)}).`,
      detalhes: { total_membros: totalMembros, recargas_por_ano: 0 },
      pendencias,
      proximos_passos: [],
    };
  }

  const recargasAno =
    totalMembros >= 4 ? gas.recargas_ano_4_ou_mais_membros : gas.recargas_ano_2_a_3_membros;

  const status =
    cadAtualizado && profile.cpf_responsavel_regular ? "eligible" : "eligible_pending_cadunico";
  const passos =
    status === "eligible"
      ? [
          "Consultar disponibilidade mensal do vale-recarga no app Meu Social ou Disque 121 " +
            "e trocar o botijão de 13 kg diretamente em revenda credenciada (sujeito à " +
            "priorização e disponibilidade orçamentária).",
        ]
      : [
          "Regularizar o CadÚnico no CRAS (atualização <= 24 meses) e/ou regularizar o CPF " +
            "da pessoa responsável familiar na Receita Federal.",
        ];

  const resumo =
    `Elegível ao Programa Gás do Povo com direito a até ${recargasAno} recargas gratuitas ` +
    `de botijão 13 kg/ano (${totalMembros} membros, renda per capita ${formatBrlFromCents(rendaPc)} ` +
    `<= ${formatBrlFromCents(limiteMeio)}).`;

  return {
    programa_id: "gas_do_povo",
    nome: "Programa Gás do Povo",
    status,
    valor_mensal_estimado: null,
    valor_anual_estimado: null,
    base_legal: gas.legal_basis,
    resumo,
    detalhes: {
      total_membros: totalMembros,
      recargas_por_ano: recargasAno,
      renda_per_capita: fromCents(rendaPc),
      cadunico_atualizado: cadAtualizado,
    },
    pendencias,
    proximos_passos: passos,
  };
}

// ---------------------------------------------------------------------------
// 4. Pé-de-Meia, Farmácia Popular, ID Jovem, Carteira do Idoso, Isenção ENEM
// ---------------------------------------------------------------------------

function evaluatePeDeMeiaInternal(profile, params) {
  const pdm = params.pe_de_meia;
  const totalMembros = profile.membros.length;
  const rendaTotal = householdCadunicoIncomeCents(profile, params);
  const rendaPc = perCapitaCents(rendaTotal, totalMembros);
  const limiteMeio = toCents(pdm.limite_per_capita_cadunico);
  const ateMeioSm = withinPerCapitaLimit(rendaTotal, totalMembros, limiteMeio);
  const cadAtualizado = cadunicoIsCurrent(profile, 24);

  const pendencias = [];
  if (!profile.cadunico_inscrito) {
    pendencias.push("Família precisa estar inscrita no CadÚnico.");
  } else if (profile.cadunico_meses_desde_atualizacao > 24) {
    pendencias.push(
      `CadÚnico desatualizado há ${profile.cadunico_meses_desde_atualizacao} meses.`,
    );
  }
  if (profile.cadunico_em_averiguacao) {
    pendencias.push("CadÚnico em averiguação cadastral.");
  }

  const estudantesDetalhes = [];
  let totalAnual = 0n;
  let elegiveisCount = 0;

  profile.membros.forEach((member, idx) => {
    if (!member.estudante_ensino_medio_publico) {
      return;
    }
    const modalidade =
      member.modalidade_ensino_medio === "nenhuma" ? "regular" : member.modalidade_ensino_medio;
    const idadeOk =
      modalidade === "regular"
        ? member.idade >= pdm.regular_idade_min && member.idade <= pdm.regular_idade_max
        : member.idade >= pdm.eja_idade_min && member.idade <= pdm.eja_idade_max;
    if (!idadeOk) {
      return;
    }
    if (!member.cpf_regular) {
      pendencias.push(`Estudante (membro ${idx}) precisa regularizar o CPF.`);
      return;
    }

    let matricula;
    let frequencia;
    let conclusao;
    let enem;

    if (modalidade === "regular") {
      matricula = toCents(pdm.regular_matricula);
      frequencia = member.frequencia_escolar_adequada
        ? toCents(pdm.regular_frequencia_parcela) * BigInt(pdm.regular_frequencia_parcelas_ano)
        : 0n;
      conclusao = toCents(pdm.regular_conclusao);
      enem = member.ano_ensino_medio === 3 ? toCents(pdm.regular_enem) : 0n;
    } else {
      matricula = toCents(pdm.eja_matricula);
      frequencia = member.frequencia_escolar_adequada
        ? toCents(pdm.eja_frequencia_parcela) * BigInt(pdm.eja_frequencia_parcelas_semestre)
        : 0n;
      conclusao = toCents(pdm.eja_conclusao);
      enem = member.ano_ensino_medio === 3 ? toCents(pdm.eja_enem) : 0n;
    }

    const subtotal = matricula + frequencia + conclusao + enem;
    totalAnual += subtotal;
    elegiveisCount += 1;
    estudantesDetalhes.push({
      membro_indice: idx,
      modalidade,
      idade: member.idade,
      matricula: fromCents(matricula),
      frequencia_anual_ou_semestral: fromCents(frequencia),
      conclusao: fromCents(conclusao),
      enem: fromCents(enem),
      total_estimado: fromCents(subtotal),
    });
  });

  if (elegiveisCount === 0 || !ateMeioSm) {
    const motivo = !ateMeioSm
      ? `Renda per capita (${formatBrlFromCents(rendaPc)}) supera 1/2 SM (${formatBrlFromCents(limiteMeio)}).`
      : "Nenhum estudante do ensino médio público na faixa etária elegível (Regular 14-24 / EJA 19-24) com CPF regular.";
    return {
      programa_id: "pe_de_meia",
      nome: "Pé-de-Meia",
      status: "ineligible",
      valor_mensal_estimado: "0.00",
      valor_anual_estimado: "0.00",
      base_legal: pdm.legal_basis,
      resumo: motivo,
      detalhes: { estudantes: estudantesDetalhes },
      pendencias,
      proximos_passos: [],
    };
  }

  const status = cadAtualizado ? "eligible" : "eligible_pending_cadunico";
  const valorMensalMedio = divHalfUpBigInt(totalAnual, 12n);
  const resumo =
    `${elegiveisCount} estudante(s) elegível(is) ao Pé-de-Meia, totalizando até ` +
    `${formatBrlFromCents(totalAnual)} no ciclo (matrícula + frequência + conclusão/ENEM).`;
  const passos = [
    "Conferir situação de pagamento no aplicativo Jornada do Estudante (MEC) e conta " +
      "Caixa Tem; garantir frequência >= 80% e participação no ENEM no 3º ano.",
  ];
  if (params.meta.version >= "2026-10") {
    passos.push(
      "Janelas oficiais de pagamento (Portaria MEC nº 169/2026): 9ª parcela frequência " +
        "em 21-28/12/2026; 10ª parcela em 25/01-01/02/2027; Conclusão R$ 1.000 + ENEM " +
        "R$ 200 em 22/02-01/03/2027 (saque dos R$ 1.000 somente após concluir o 3º ano).",
    );
  }
  if (status === "eligible_pending_cadunico") {
    passos.unshift("Inscrever ou atualizar o CadÚnico no CRAS com o CPF do(a) estudante.");
  }

  return {
    programa_id: "pe_de_meia",
    nome: "Pé-de-Meia",
    status,
    valor_mensal_estimado: fromCents(valorMensalMedio),
    valor_anual_estimado: fromCents(totalAnual),
    base_legal: pdm.legal_basis,
    resumo,
    detalhes: { estudantes: estudantesDetalhes, renda_per_capita: fromCents(rendaPc) },
    pendencias,
    proximos_passos: passos,
  };
}

function evaluateFarmaciaPopularInternal(profile, params) {
  const ext = params.extras;
  const totalMembros = profile.membros.length;
  const rendaTotal = householdCadunicoIncomeCents(profile, params);
  const rendaPc = perCapitaCents(rendaTotal, totalMembros);
  const cadAtualizado = cadunicoIsCurrent(profile, 24);

  const membrosCpfRegular = [];
  const fraldasIndices = [];
  const dignidadeIndices = [];

  const ate218 = withinPerCapitaLimit(
    rendaTotal,
    totalMembros,
    toCents(ext.dignidade_menstrual_limite_per_capita_geral),
  );
  const ateMeioSm = withinPerCapitaLimit(
    rendaTotal,
    totalMembros,
    toCents(ext.dignidade_menstrual_limite_per_capita_estudante),
  );

  profile.membros.forEach((m, idx) => {
    if (!m.cpf_regular) return;
    membrosCpfRegular.push(idx);
    if (m.idade >= ext.farmacia_popular_fralda_idade_min || m.pcd) {
      fraldasIndices.push(idx);
    }
    if (
      m.pessoa_que_menstrua &&
      m.idade >= ext.dignidade_menstrual_idade_min &&
      m.idade <= ext.dignidade_menstrual_idade_max &&
      (profile.situacao_rua ||
        (profile.cadunico_inscrito && ate218) ||
        (profile.cadunico_inscrito && m.estudante_ensino_medio_publico && ateMeioSm))
    ) {
      dignidadeIndices.push(idx);
    }
  });

  const pendencias = [];
  if (membrosCpfRegular.length < totalMembros) {
    pendencias.push("Há membro(s) com CPF irregular na Receita Federal.");
  }

  if (membrosCpfRegular.length === 0) {
    return {
      programa_id: "farmacia_popular",
      nome: "Farmácia Popular & Dignidade Menstrual",
      status: "ineligible",
      valor_mensal_estimado: null,
      valor_anual_estimado: null,
      base_legal: ext.legal_basis_farmacia_popular,
      resumo: "Retirada na Farmácia Popular exige CPF em situação regular.",
      detalhes: {},
      pendencias,
      proximos_passos: ["Regularizar CPF na Receita Federal."],
    };
  }

  const partes = [
    `Acesso universal aos ${ext.farmacia_popular_itens_gratuitos} medicamentos/insumos ` +
      "gratuitos com CPF e receita médica (SUS ou particular)",
  ];
  if (fraldasIndices.length > 0) {
    partes.push(
      `fraldas geriátricas gratuitas para ${fraldasIndices.length} membro(s) ` +
        "(60+ ou PcD com laudo/receita)",
    );
  }
  if (dignidadeIndices.length > 0) {
    partes.push(
      `absorventes gratuitos pelo Programa Dignidade Menstrual para ` +
        `${dignidadeIndices.length} pessoa(s)`,
    );
  }

  if (dignidadeIndices.length > 0 && !cadAtualizado && !profile.situacao_rua) {
    pendencias.push(
      "Dignidade Menstrual requer CadÚnico atualizado para emissão de autorização no " +
        "Meu SUS Digital.",
    );
  }

  return {
    programa_id: "farmacia_popular",
    nome: "Farmácia Popular & Dignidade Menstrual",
    status: "eligible",
    valor_mensal_estimado: null,
    valor_anual_estimado: null,
    base_legal: ext.legal_basis_farmacia_popular,
    resumo: `${partes.join("; ")}.`,
    detalhes: {
      itens_gratuitos: ext.farmacia_popular_itens_gratuitos,
      membros_fraldas_indices: fraldasIndices,
      membros_dignidade_menstrual_indices: dignidadeIndices,
      renda_per_capita: fromCents(rendaPc),
    },
    pendencias,
    proximos_passos: [
      "Apresentar documento com foto, CPF e receita válida em farmácia credenciada; " +
        "para Dignidade Menstrual, emitir autorização no Meu SUS Digital ou UBS.",
    ],
  };
}

function evaluateIdJovemInternal(profile, params) {
  const ext = params.extras;
  const rendaTotal = householdCadunicoIncomeCents(profile, params);
  const cadAtualizado = cadunicoIsCurrent(profile, 24);
  const limite = toCents(ext.id_jovem_limite_renda_familiar_total);

  const jovensIndices = [];
  profile.membros.forEach((m, idx) => {
    if (m.idade >= ext.id_jovem_idade_min && m.idade <= ext.id_jovem_idade_max) {
      jovensIndices.push(idx);
    }
  });

  const pendencias = [];
  if (!profile.cadunico_inscrito) {
    pendencias.push("Inscrição no CadÚnico obrigatória.");
  } else if (profile.cadunico_meses_desde_atualizacao > 24) {
    pendencias.push(
      `CadÚnico desatualizado há ${profile.cadunico_meses_desde_atualizacao} meses (máx. 24).`,
    );
  }
  if (profile.cadunico_em_averiguacao) {
    pendencias.push("CadÚnico em averiguação cadastral.");
  }

  const rendaOk = rendaTotal <= limite;
  if (jovensIndices.length === 0 || !rendaOk) {
    const motivo =
      jovensIndices.length === 0
        ? "Nenhum membro na faixa etária de 15 a 29 anos."
        : `Renda familiar total (${formatBrlFromCents(rendaTotal)}) excede 2 SM (${formatBrlFromCents(limite)}).`;
    return {
      programa_id: "id_jovem",
      nome: "ID Jovem (Identidade Jovem)",
      status: "ineligible",
      valor_mensal_estimado: null,
      valor_anual_estimado: null,
      base_legal: ext.legal_basis_id_jovem,
      resumo: motivo,
      detalhes: {
        membros_elegiveis_indices: [],
        renda_familiar_total: fromCents(rendaTotal),
      },
      pendencias,
      proximos_passos: [],
    };
  }

  const status = cadAtualizado ? "eligible" : "eligible_pending_cadunico";
  return {
    programa_id: "id_jovem",
    nome: "ID Jovem (Identidade Jovem)",
    status,
    valor_mensal_estimado: null,
    valor_anual_estimado: null,
    base_legal: ext.legal_basis_id_jovem,
    resumo:
      `${jovensIndices.length} jovem(ns) entre ${ext.id_jovem_idade_min} e ` +
      `${ext.id_jovem_idade_max} anos elegível(is) (renda familiar total ` +
      `${formatBrlFromCents(rendaTotal)} <= 2 SM = ${formatBrlFromCents(limite)}).`,
    detalhes: {
      membros_elegiveis_indices: jovensIndices,
      renda_familiar_total: fromCents(rendaTotal),
      limite_renda_familiar_total: fromCents(limite),
    },
    pendencias,
    proximos_passos: [
      "Emitir a carteira digital gratuita no aplicativo/portal ID Jovem usando o NIS " +
        "para meia-entrada cultural e vagas gratuitas/com desconto em transporte interestadual.",
    ],
  };
}

function evaluateCarteiraPessoaIdosoInternal(profile, params) {
  const ext = params.extras;
  const cadAtualizado = cadunicoIsCurrent(profile, 24);
  const limite = toCents(ext.carteira_idoso_limite_renda_individual);

  const elegiveisIndices = [];
  const idososAcimaRenda = [];
  profile.membros.forEach((m, idx) => {
    if (m.idade >= ext.carteira_idoso_idade_min) {
      const rendaInd = memberCadunicoIncomeCents(m, params);
      if (rendaInd <= limite) {
        elegiveisIndices.push(idx);
      } else {
        idososAcimaRenda.push(idx);
      }
    }
  });

  const pendencias = [];
  if (!profile.cadunico_inscrito) {
    pendencias.push("Inscrição no CadÚnico obrigatória para emissão da Carteira.");
  } else if (profile.cadunico_meses_desde_atualizacao > 24) {
    pendencias.push(
      `CadÚnico desatualizado há ${profile.cadunico_meses_desde_atualizacao} meses (máx. 24).`,
    );
  }
  if (profile.cadunico_em_averiguacao) {
    pendencias.push("CadÚnico em averiguação cadastral.");
  }

  if (elegiveisIndices.length === 0) {
    const motivo =
      idososAcimaRenda.length > 0
        ? `Renda individual superior a 2 SM (${formatBrlFromCents(limite)}).`
        : "Nenhum membro com 60 anos ou mais informado.";
    return {
      programa_id: "carteira_pessoa_idoso",
      nome: "Carteira da Pessoa Idosa",
      status: "ineligible",
      valor_mensal_estimado: null,
      valor_anual_estimado: null,
      base_legal: ext.legal_basis_carteira_idoso,
      resumo: motivo,
      detalhes: { membros_elegiveis_indices: [] },
      pendencias,
      proximos_passos: [],
    };
  }

  const status = cadAtualizado ? "eligible" : "eligible_pending_cadunico";
  return {
    programa_id: "carteira_pessoa_idoso",
    nome: "Carteira da Pessoa Idosa",
    status,
    valor_mensal_estimado: null,
    valor_anual_estimado: null,
    base_legal: ext.legal_basis_carteira_idoso,
    resumo:
      `${elegiveisIndices.length} pessoa(s) com 60+ anos elegível(is) ` +
      `(renda individual <= 2 SM = ${formatBrlFromCents(limite)}).`,
    detalhes: {
      membros_elegiveis_indices: elegiveisIndices,
      limite_renda_individual: fromCents(limite),
    },
    pendencias,
    proximos_passos: [
      "Emitir gratuitamente pelo portal carteiraidoso.cidadania.gov.br com Gov.br " +
        "(ou presencialmente no CRAS) para gratuidade/desconto de 50% em passagens " +
        "interestaduais.",
    ],
  };
}

function evaluateIsencaoConcursosEnemInternal(profile, params) {
  const ext = params.extras;
  const totalMembros = profile.membros.length;
  const rendaTotal = householdCadunicoIncomeCents(profile, params);
  const rendaPc = perCapitaCents(rendaTotal, totalMembros);
  const cadAtualizado = cadunicoIsCurrent(profile, 24);
  const limiteMeio = toCents(ext.isencao_concursos_limite_per_capita);
  const ateMeioSm = withinPerCapitaLimit(rendaTotal, totalMembros, limiteMeio);

  const doadoresIndices = [];
  profile.membros.forEach((m, idx) => {
    if (m.doador_medula_ossea) {
      doadoresIndices.push(idx);
    }
  });

  const pendencias = [];
  if (ateMeioSm && !profile.cadunico_inscrito && doadoresIndices.length === 0) {
    pendencias.push("Inscrição no CadÚnico necessária para isenção por critério de renda.");
  } else if (ateMeioSm && profile.cadunico_inscrito && profile.cadunico_meses_desde_atualizacao > 24) {
    pendencias.push(
      `CadÚnico desatualizado há ${profile.cadunico_meses_desde_atualizacao} meses (máx. 24).`,
    );
  }

  if (doadoresIndices.length > 0 || (ateMeioSm && cadAtualizado)) {
    const motivos = [];
    if (ateMeioSm && cadAtualizado) {
      motivos.push(
        `CadÚnico atualizado com renda per capita <= 1/2 SM (${formatBrlFromCents(limiteMeio)})`,
      );
    }
    if (doadoresIndices.length > 0) {
      motivos.push(
        `doador(a) de medula óssea no REDOME (membro(s) [${doadoresIndices.join(", ")}], independente de renda)`,
      );
    }
    return {
      programa_id: "isencao_concursos_enem",
      nome: "Isenção de Taxa em Concursos Federais e ENEM",
      status: "eligible",
      valor_mensal_estimado: null,
      valor_anual_estimado: null,
      base_legal: ext.legal_basis_isencao_concursos,
      resumo: `Elegível à isenção total de taxa por: ${motivos.join(" e ")}.`,
      detalhes: {
        elegivel_por_cadunico: ateMeioSm && cadAtualizado,
        doadores_medula_indices: doadoresIndices,
        renda_per_capita: fromCents(rendaPc),
      },
      pendencias,
      proximos_passos: [
        "Informar o NIS (CadÚnico) ou anexar comprovante/carteirinha REDOME dentro do " +
          "prazo de solicitação de isenção previsto no edital do concurso ou do ENEM.",
      ],
    };
  }

  if (ateMeioSm) {
    return {
      programa_id: "isencao_concursos_enem",
      nome: "Isenção de Taxa em Concursos Federais e ENEM",
      status: "eligible_pending_cadunico",
      valor_mensal_estimado: null,
      valor_anual_estimado: null,
      base_legal: ext.legal_basis_isencao_concursos,
      resumo:
        `Renda per capita (${formatBrlFromCents(rendaPc)}) <= 1/2 SM, mas requer CadÚnico ` +
        "inscrito e atualizado para solicitar isenção via NIS.",
      detalhes: {
        elegivel_por_cadunico: false,
        doadores_medula_indices: [],
        renda_per_capita: fromCents(rendaPc),
      },
      pendencias,
      proximos_passos: [
        "Realizar ou atualizar inscrição no CadÚnico no CRAS antes da inscrição.",
      ],
    };
  }

  return {
    programa_id: "isencao_concursos_enem",
    nome: "Isenção de Taxa em Concursos Federais e ENEM",
    status: "ineligible",
    valor_mensal_estimado: null,
    valor_anual_estimado: null,
    base_legal: ext.legal_basis_isencao_concursos,
    resumo:
      `Renda per capita (${formatBrlFromCents(rendaPc)}) supera 1/2 SM ` +
      `(${formatBrlFromCents(limiteMeio)}) e não há doador de medula óssea.`,
    detalhes: {
      elegivel_por_cadunico: false,
      doadores_medula_indices: [],
      renda_per_capita: fromCents(rendaPc),
    },
    pendencias: [],
    proximos_passos: [],
  };
}

// ---------------------------------------------------------------------------
// 5. Orquestrador runCheckup (11 programas + totais)
// ---------------------------------------------------------------------------

export function runCheckup(bundle, rawProfile, referenceDateIso = null) {
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const profile = normalizeHousehold(rawProfile);

  const totalMembros = profile.membros.length;
  const rendaFamiliar = householdCadunicoIncomeCents(profile, params);
  const rendaPc = perCapitaCents(rendaFamiliar, totalMembros);

  const bfResult = evaluateBolsaFamiliaInternal(profile, params);
  const bpcResult = evaluateBpcLoasInternal(profile, params);

  const programas = [
    bolsaFamiliaToProgramResult(bfResult),
    bpcResult.bpc_programa,
    bpcResult.auxilio_inclusao_programa,
    evaluateTarifaSocialEnergiaInternal(profile, params),
    evaluateTarifaSocialAguaInternal(profile, params),
    evaluateGasDoPovoInternal(profile, params),
    evaluatePeDeMeiaInternal(profile, params),
    evaluateFarmaciaPopularInternal(profile, params),
    evaluateIdJovemInternal(profile, params),
    evaluateCarteiraPessoaIdosoInternal(profile, params),
    evaluateIsencaoConcursosEnemInternal(profile, params),
  ];

  const totalElegiveis = programas.filter((p) => p.status === "eligible").length;
  const totalPendentes = programas.filter(
    (p) => p.status === "eligible_pending_cadunico",
  ).length;
  const totalJudiciais = programas.filter(
    (p) => p.status === "potentially_eligible_judicial",
  ).length;
  const totalRecebidos = programas.filter((p) => p.status === "already_receiving").length;

  const activeCashStatuses = new Set([
    "eligible",
    "eligible_pending_cadunico",
    "already_receiving",
  ]);
  const bpcJaAtivo = bpcResult.bpc_programa.status === "already_receiving";

  let totalMensal = 0n;
  let totalAnual = 0n;
  for (const p of programas) {
    if (!activeCashStatuses.has(p.status)) continue;
    if (bpcJaAtivo && p.programa_id === "auxilio_inclusao") continue;
    if (p.valor_mensal_estimado !== null) {
      totalMensal += toCents(p.valor_mensal_estimado);
    }
    if (p.valor_anual_estimado !== null) {
      totalAnual += toCents(p.valor_anual_estimado);
    }
  }

  return {
    versao_parametros: params.meta.version,
    data_referencia: refDate,
    salario_minimo: fromCents(toCents(params.salario_minimo.valor)),
    total_membros: totalMembros,
    renda_familiar_cadunico: fromCents(rendaFamiliar),
    renda_per_capita_cadunico: fromCents(rendaPc),
    programas,
    total_elegiveis: totalElegiveis,
    total_pendentes_cadunico: totalPendentes,
    total_via_judicial: totalJudiciais,
    total_ja_recebidos: totalRecebidos,
    total_mensal_estimado: fromCents(totalMensal),
    total_anual_estimado: fromCents(totalAnual),
    aviso_legal: AVISO_LEGAL,
  };
}

// ---------------------------------------------------------------------------
// 6. Fase 2 — Seguro-Desemprego
// ---------------------------------------------------------------------------
