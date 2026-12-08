/**
 * Motor determinístico, 100% offline e zero-PII para avaliação de direitos sociais,
 * trabalhistas, previdenciários e rurais federais do Brasil.
 *
 * Toda a aritmética monetária utiliza BigInt em centavos / escala decimal exata
 * (equivalente a `decimal.Decimal` com ROUND_HALF_UP e ROUND_CEILING), sem uso de floats.
 */

export const FORBIDDEN_PII_KEYS = new Set([
  "cpf",
  "nis",
  "nome",
  "nome_completo",
  "name",
  "full_name",
  "primeiro_nome",
  "sobrenome",
  "endereco",
  "address",
  "logradouro",
  "rg",
  "telefone",
  "celular",
  "phone",
  "email",
  "cep",
  "data_nascimento",
  "birth_date",
  "cns",
  "pis",
  "pasep",
  "nit",
  "titulo_eleitor",
  "ctps",
  "mae",
  "nome_mae",
  "pai",
  "nome_pai",
  "cartao_sus",
  "numero_carteirinha",
  "carteirinha",
  "codigo_reserva",
  "localizador",
  "localizador_pnr",
  "pnr",
  "numero_bilhete",
  "unidade_consumidora",
  "numero_uc",
  "codigo_cliente",
  "numero_contrato",
  "numero_protocolo",
  "prontuario",
  "numero_cns",
  "numero_lme",
  "numero_receita",
  "cid",
  "cid10",
  "cid11",
  "placa",
  "chassi",
  "renavam",
  "numero_cnh",
  "crm",
  "numero_processo",
  "passaporte",
  "chave_pix",
  "pix",
  "conta_bancaria",
  "numero_conta",
  "agencia",
  "numero_cartao",
  "cartao_credito",
  "cvv",
  "codigo_barras",
  "linha_digitavel",
  "e2e_id",
  "id_transacao",
  "numero_bo",
  "boletim_ocorrencia",
  "senha",
  "token",
  "numero_recibo_irpf",
  "recibo_irpf",
  "titulo_eleitoral",
  "numero_vara",
  "oab",
  "numero_oab",
  "numero_autos",
  "processo_judicial",
  "certidao_nascimento",
  "certidao_casamento",
  "nome_alimentando",
  "nome_alimentante",
  "nome_filho",
  "nome_ex_conjuge",
  "laudo_numero",
  "chave_nfe",
  "numero_nfe",
  "matricula_imovel",
  "inscricao_imobiliaria",
  "iptu_numero",
  "nome_locador",
  "nome_locatario",
  "nome_fiador",
  "creci",
  "numero_creci",
  "esocial_codigo",
  "codigo_acesso_esocial",
  "numero_dae",
  "nis_empregado",
  "cnh",
  "registro_cnh",
  "ait",
  "auto_infracao",
  "numero_ait",
  "bilhete_onibus",
  "localizador_onibus",
  "numero_cie",
  "numero_ciptea",
  "comprovante_doacao_numero",
]);

export const AVISO_LEGAL =
  "Resultado informativo baseado exclusivamente nos parâmetros legais federais vigentes e " +
  "nos dados anônimos declarados. Não substitui a análise oficial do CRAS, INSS, MTE, MEC, " +
  "instituições financeiras, distribuidoras ou Defensoria Pública, nem constitui parecer " +
  "jurídico.";

// ---------------------------------------------------------------------------
// Utilitários decimais exatos com BigInt (zero ponto flutuante)
// ---------------------------------------------------------------------------

export function assertZeroPii(value) {
  if (Array.isArray(value)) {
    for (const item of value) {
      assertZeroPii(item);
    }
    return;
  }
  if (value !== null && typeof value === "object") {
    for (const [rawKey, nested] of Object.entries(value)) {
      const normalized = String(rawKey).trim().toLowerCase();
      if (FORBIDDEN_PII_KEYS.has(normalized)) {
        throw new Error(
          `Campo de dado pessoal (PII) rejeitado pela política zero-PII: '${rawKey}'. ` +
            "Nunca informe CPF, NIS, nome ou endereço.",
        );
      }
      assertZeroPii(nested);
    }
  }
}

/**
 * Faz o parse de uma string ou inteiro decimal para { intVal: BigInt, scale: number }.
 */
export function parseDecimalParts(raw) {
  if (raw === null || raw === undefined || raw === "") {
    return { intVal: 0n, scale: 0 };
  }
  let str = String(raw).trim();
  if (!str) {
    return { intVal: 0n, scale: 0 };
  }
  // Aceita notação pt-BR com vírgula decimal caso o usuário digite no navegador
  if (str.includes(",") && !str.includes(".")) {
    str = str.replace(",", ".");
  } else if (str.includes(",") && str.includes(".")) {
    str = str.replace(/\./g, "").replace(",", ".");
  }
  const match = /^([+-])?(?:(\d+)(?:\.(\d*))?|\.(\d+))$/.exec(str);
  if (!match) {
    throw new Error(`Valor decimal inválido: '${raw}'.`);
  }
  const sign = match[1] === "-" ? -1n : 1n;
  const intPart = match[2] ?? "0";
  const fracPart = match[3] ?? match[4] ?? "";
  const combined = (intPart + fracPart).replace(/^0+(?=\d)/, "") || "0";
  return {
    intVal: sign * BigInt(combined),
    scale: fracPart.length,
  };
}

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

export function toScaled(raw, targetScale) {
  const { intVal, scale } = parseDecimalParts(raw);
  if (scale === targetScale) {
    return intVal;
  }
  if (scale < targetScale) {
    return intVal * 10n ** BigInt(targetScale - scale);
  }
  return divHalfUpBigInt(intVal, 10n ** BigInt(scale - targetScale));
}

export function toCents(raw) {
  return toScaled(raw, 2);
}

export function fromScaled(scaledVal, scale = 2) {
  const negative = scaledVal < 0n;
  const absVal = negative ? -scaledVal : scaledVal;
  const str = absVal.toString().padStart(scale + 1, "0");
  const intPart = str.slice(0, str.length - scale) || "0";
  const fracPart = scale > 0 ? str.slice(str.length - scale) : "";
  const prefix = negative ? "-" : "";
  return scale > 0 ? `${prefix}${intPart}.${fracPart}` : `${prefix}${intPart}`;
}

export function fromCents(cents) {
  return fromScaled(cents, 2);
}

export function formatBrlFromCents(cents) {
  const negative = cents < 0n;
  const absVal = negative ? -cents : cents;
  const str = absVal.toString().padStart(3, "0");
  const rawInt = str.slice(0, str.length - 2) || "0";
  const fracPart = str.slice(str.length - 2);
  const groupedInt = rawInt.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const prefix = negative ? "-" : "";
  return `R$ ${prefix}${groupedInt},${fracPart}`;
}

export function formatBrlStr(decimalStr) {
  return formatBrlFromCents(toCents(decimalStr));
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

function mulDecimalHalfUp(cents, factorRaw) {
  const factor = parseDecimalParts(factorRaw);
  const denom = 10n ** BigInt(factor.scale);
  return divHalfUpBigInt(cents * factor.intVal, denom);
}

function perCapitaCents(totalCents, memberCount) {
  if (memberCount <= 0) {
    throw new Error("Número de membros deve ser positivo.");
  }
  return divHalfUpBigInt(totalCents, BigInt(memberCount));
}

function withinPerCapitaLimit(totalCents, memberCount, limitCents) {
  if (memberCount <= 0) {
    return false;
  }
  return totalCents <= limitCents * BigInt(memberCount);
}

function todayIsoLocal() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function loadParams(bundle, referenceDateIso = null) {
  if (!bundle || !Array.isArray(bundle.versions) || bundle.versions.length === 0) {
    throw new Error("Pacote de parâmetros normativos inválido ou vazio.");
  }
  const refDate =
    referenceDateIso && String(referenceDateIso).trim()
      ? String(referenceDateIso).trim()
      : todayIsoLocal();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(refDate)) {
    throw new Error(`Data de referência inválida: '${refDate}'. Use YYYY-MM-DD.`);
  }
  const sorted = [...bundle.versions].sort((a, b) =>
    a.meta.effective_from.localeCompare(b.meta.effective_from),
  );
  const applicable = sorted.filter((item) => item.meta.effective_from <= refDate);
  if (applicable.length === 0) {
    throw new Error(
      `Data de referência ${refDate} é anterior à primeira tabela vigente disponível (${sorted[0].meta.effective_from}).`,
    );
  }
  return { params: applicable[applicable.length - 1], refDate };
}

// ---------------------------------------------------------------------------
// Normalização de entradas e helpers compartilhados (espelha rules/common.py)
// ---------------------------------------------------------------------------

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

function evaluateTarifaSocialEnergiaInternal(profile, params) {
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
  if (profile.indigena_ou_quilombola) {
    motivosFaixa1.push("família indígena ou quilombola no CadÚnico");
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
    ];
    faixa = "faixa_1_tsee_80kwh";
  } else if (ateUmSm && !ateMeioSm) {
    status = cadAtualizado ? "eligible" : "eligible_pending_cadunico";
    resumo =
      `Elegível à Faixa 2 — Desconto Social (isenção de encargo CDE até ` +
      `${tsee.desconto_social_faixa_cde_kwh} kWh/mês; ` +
      `renda per capita ${formatBrlFromCents(rendaPc)} entre 1/2 SM e 1 SM).${consumoInfo}`;
    passos = [
      "Manter CadÚnico atualizado na faixa até 1 SM/capita para aplicação automática na " +
        "conta de luz (Lei nº 15.235/2025).",
    ];
    faixa = "faixa_2_desconto_social_120kwh";
  } else {
    status = "ineligible";
    resumo =
      `Renda per capita de ${formatBrlFromCents(rendaPc)} supera os limites da TSEE ` +
      "(1/2 SM) e do Desconto Social (1 SM), sem enquadramento em BPC, " +
      "indígena/quilombola ou aparelho médico até 3 SM.";
    passos = [];
    faixa = "inelegivel";
  }

  return {
    programa_id: "tarifa_social_energia",
    nome: "Tarifa Social de Energia Elétrica / Desconto Social (Luz do Povo)",
    status,
    valor_mensal_estimado: null,
    valor_anual_estimado: null,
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

function cltInstallments(meses, numeroSolicitacao) {
  if (numeroSolicitacao === 1) {
    if (meses < 12) {
      return {
        parcelas: 0,
        err: "1ª solicitação exige pelo menos 12 meses trabalhados nos últimos 18 meses.",
      };
    }
    return { parcelas: meses < 24 ? 4 : 5, err: null };
  }
  if (numeroSolicitacao === 2) {
    if (meses < 9) {
      return {
        parcelas: 0,
        err: "2ª solicitação exige pelo menos 9 meses trabalhados nos últimos 12 meses.",
      };
    }
    if (meses < 12) {
      return { parcelas: 3, err: null };
    }
    return { parcelas: meses < 24 ? 4 : 5, err: null };
  }
  if (meses < 6) {
    return { parcelas: 0, err: "3ª solicitação ou mais exige pelo menos 6 meses trabalhados." };
  }
  if (meses < 12) {
    return { parcelas: 3, err: null };
  }
  return { parcelas: meses < 24 ? 4 : 5, err: null };
}

export function evaluateSeguroDesemprego(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params } = loadParams(bundle, referenceDateIso);
  const sd = params.seguro_desemprego;

  const modalidade = rawInput.modalidade ?? "clt_formal";
  const dispensa = rawInput.dispensa_sem_justa_causa === undefined ? true : Boolean(rawInput.dispensa_sem_justa_causa);
  const mediaCents = toCents(rawInput.media_ultimos_3_salarios ?? "0.00");
  const meses = Number(rawInput.meses_trabalhados_janela ?? 0);
  const numeroSol = Number(rawInput.numero_solicitacao ?? 1);
  const outraRenda = Boolean(rawInput.possui_outra_renda_propria_suficiente ?? false);
  const benInss = Boolean(rawInput.recebe_beneficio_continuado_inss ?? false);

  const motivos = [];
  if (!dispensa) {
    motivos.push("Dispensa deve ser sem justa causa, rescisão indireta ou resgate.");
  }
  if (outraRenda) {
    motivos.push(
      "Possui outra renda própria suficiente à manutenção (Lei 7.998/1990, art. 3º, V).",
    );
  }
  if (benInss) {
    motivos.push(
      "Recebe benefício continuado da Previdência Social (exceto pensão/auxílio-acidente).",
    );
  }

  let parcelas = 0;
  if (modalidade === "clt_formal") {
    const res = cltInstallments(meses, numeroSol);
    parcelas = res.parcelas;
    if (res.err) motivos.push(res.err);
  } else if (modalidade === "domestico") {
    if (meses < sd.meses_min_domestico) {
      motivos.push(
        `Empregado(a) doméstico(a) exige no mínimo ${sd.meses_min_domestico} meses ` +
          "nos últimos 24 meses (LC nº 150/2015).",
      );
    } else {
      parcelas = sd.parcelas_domestico;
    }
  } else {
    parcelas = sd.parcelas_resgatado;
  }

  if (motivos.length > 0 || parcelas === 0) {
    return {
      versao_parametros: params.meta.version,
      provisional: Boolean(params.meta.provisional),
      status: "ineligible",
      elegivel: false,
      modalidade,
      valor_parcela: "0.00",
      quantidade_parcelas: 0,
      valor_total_estimado: "0.00",
      faixa_aplicada: "inelegivel",
      motivos_inelegibilidade: motivos,
      base_legal: sd.legal_basis,
      resumo: `Inelegível ao Seguro-Desemprego: ${motivos.join(" ")}`,
      proximos_passos: [],
    };
  }

  const piso = toCents(sd.piso);
  const teto = toCents(sd.teto);
  const faixa1Lim = toCents(sd.faixa_1_limite);
  const faixa2Lim = toCents(sd.faixa_2_limite);
  const faixa2Base = toCents(sd.faixa_2_base);

  let valorParcela;
  let faixa;
  if (modalidade === "domestico" || modalidade === "resgatado") {
    valorParcela = piso;
    faixa = `${modalidade}_1_salario_minimo`;
  } else if (mediaCents <= faixa1Lim) {
    const calc = mulDecimalHalfUp(mediaCents, sd.faixa_1_fator);
    valorParcela = calc > piso ? calc : piso;
    faixa = "faixa_1_80_porcento_ou_piso";
  } else if (mediaCents <= faixa2Lim) {
    const excedente = mediaCents - faixa1Lim;
    const calc = mulDecimalHalfUp(excedente, sd.faixa_2_fator) + faixa2Base;
    valorParcela = calc < piso ? piso : calc > teto ? teto : calc;
    faixa = "faixa_2_intermediaria";
  } else {
    valorParcela = teto;
    faixa = "faixa_3_teto";
  }

  const valorTotal = valorParcela * BigInt(parcelas);
  return {
    versao_parametros: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    status: "eligible",
    elegivel: true,
    modalidade,
    valor_parcela: fromCents(valorParcela),
    quantidade_parcelas: parcelas,
    valor_total_estimado: fromCents(valorTotal),
    faixa_aplicada: faixa,
    motivos_inelegibilidade: [],
    base_legal: sd.legal_basis,
    resumo:
      `Elegível ao Seguro-Desemprego (${modalidade}): ${parcelas} parcelas de ` +
      `${formatBrlFromCents(valorParcela)} (total estimado de ${formatBrlFromCents(valorTotal)}).`,
    proximos_passos: [
      "Requerer pelo aplicativo Carteira de Trabalho Digital ou portal Gov.br entre o " +
        "7º e o 120º dia após a dispensa (90 dias para trabalhador doméstico).",
    ],
  };
}

// ---------------------------------------------------------------------------
// 7. Fase 2 — Abono Salarial PIS/PASEP
// ---------------------------------------------------------------------------

export function evaluateAbonoSalarial(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params } = loadParams(bundle, referenceDateIso);
  const ab = params.abono_salarial;

  const anosCadastro = Number(rawInput.anos_cadastro_pis_pasep ?? 0);
  const mesesTrab = Number(rawInput.meses_trabalhados_ano_base ?? 0);
  const diasTrab = rawInput.dias_trabalhados_ano_base === undefined ? 30 : Number(rawInput.dias_trabalhados_ano_base);
  const remMediaCents = toCents(rawInput.remuneracao_media_mensal_ano_base ?? "0.00");
  const empPj =
    rawInput.empregador_pessoa_juridica_contribuinte === undefined
      ? true
      : Boolean(rawInput.empregador_pessoa_juridica_contribuinte);
  const infRais = rawInput.informado_rais_esocial === undefined ? true : Boolean(rawInput.informado_rais_esocial);

  const limiteRem = toCents(ab.limite_remuneracao_mensal);
  const valorMax = toCents(ab.valor_maximo);
  const motivos = [];
  const pendencias = [];

  if (anosCadastro < ab.min_anos_cadastro) {
    motivos.push(
      `Cadastro no PIS/PASEP inferior a ${ab.min_anos_cadastro} anos ` +
        `(informado: ${anosCadastro} anos).`,
    );
  }
  if (diasTrab < ab.min_dias_trabalhados || mesesTrab === 0) {
    motivos.push(
      `Exige mínimo de ${ab.min_dias_trabalhados} dias e 1 mês trabalhado no ano-base ` +
        `${ab.ano_base_referencia}.`,
    );
  }
  if (remMediaCents > limiteRem) {
    motivos.push(
      `Remuneração média mensal (${formatBrlFromCents(remMediaCents)}) ` +
        `supera o limite de ${formatBrlFromCents(limiteRem)}.`,
    );
  }
  if (!empPj) {
    motivos.push("Empregador pessoa física (ex.: doméstico) não contribui para PIS/PASEP.");
  }

  if (motivos.length > 0) {
    return {
      versao_parametros: params.meta.version,
      provisional: Boolean(params.meta.provisional),
      ano_base_referencia: ab.ano_base_referencia,
      status: "ineligible",
      elegivel: false,
      valor_abono: "0.00",
      limite_remuneracao_mensal: fromCents(limiteRem),
      motivos_inelegibilidade: motivos,
      pendencias: [],
      base_legal: ab.legal_basis,
      resumo: `Inelegível ao Abono Salarial PIS/PASEP: ${motivos.join(" ")}`,
      proximos_passos: [],
    };
  }

  // ROUND_CEILING ao real inteiro seguinte: (meses * valorMax) / (12 * 100) reais
  const rawTotalCents = BigInt(mesesTrab) * valorMax;
  const reaisCeil = rawTotalCents === 0n ? 0n : (rawTotalCents + 1199n) / 1200n;
  const valorAbonoCents = reaisCeil * 100n;

  let status;
  let resumo;
  if (!infRais) {
    status = "eligible_pending_documentation";
    pendencias.push(
      "Dados não constam na RAIS/eSocial: solicitar retificação ao empregador e abrir " +
        "recurso no MTE (Alô Trabalho 158 / Carteira de Trabalho Digital).",
    );
    resumo =
      `Cumpre critérios materiais para Abono Salarial de ${formatBrlFromCents(valorAbonoCents)} ` +
      `(${mesesTrab}/12 avos, ano-base ${ab.ano_base_referencia}), pendente de envio/correção na RAIS/eSocial.`;
  } else {
    status = "eligible";
    resumo =
      `Elegível ao Abono Salarial PIS/PASEP de ${formatBrlFromCents(valorAbonoCents)} ` +
      `(${mesesTrab}/12 meses no ano-base ${ab.ano_base_referencia}).`;
  }

  return {
    versao_parametros: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    ano_base_referencia: ab.ano_base_referencia,
    status,
    elegivel: true,
    valor_abono: fromCents(valorAbonoCents),
    limite_remuneracao_mensal: fromCents(limiteRem),
    motivos_inelegibilidade: [],
    pendencias,
    base_legal: ab.legal_basis,
    resumo,
    proximos_passos: [
      "Consultar lote de pagamento e conta destino na Carteira de Trabalho Digital " +
        "(PIS via Caixa / Caixa Tem; PASEP via Banco do Brasil).",
    ],
  };
}

// ---------------------------------------------------------------------------
// 8. Fase 2 — Regras de Transição e Gerais do INSS
// ---------------------------------------------------------------------------

function clampRmi(mediaCents, coefScaled2, pisoCents, tetoCents) {
  if (mediaCents === null) return null;
  const bruto = divHalfUpBigInt(mediaCents * coefScaled2, 100n);
  if (bruto < pisoCents) return pisoCents;
  if (bruto > tetoCents) return tetoCents;
  return bruto;
}

function formatMesesInss(totalMeses) {
  const anos = Math.floor(totalMeses / 12);
  const meses = totalMeses % 12;
  return meses ? `${anos} anos e ${meses} meses` : `${anos} anos`;
}

export function evaluateInssRetirement(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params } = loadParams(bundle, referenceDateIso);
  const inss = params.inss_aposentadoria;

  const sexo = rawInput.sexo;
  const idadeAnos = Number(rawInput.idade_anos);
  const idadeMesesAdic = Number(rawInput.idade_meses_adicionais ?? 0);
  const idadeMeses = idadeAnos * 12 + idadeMesesAdic;
  const idadeDecScaled = divHalfUpBigInt(BigInt(idadeMeses) * 100n, 12n);

  const tempoRaw = String(rawInput.tempo_contribuicao_anos ?? "0.0").trim();
  const tempoParts = parseDecimalParts(tempoRaw);
  const tempoScaleFactor = 10n ** BigInt(tempoParts.scale);
  const tempoScaled2 = toScaled(tempoRaw, 2);
  const pontosScaled = idadeDecScaled + tempoScaled2;

  const carencia = rawInput.carencia_meses === undefined ? 180 : Number(rawInput.carencia_meses);
  const filiadoPre =
    rawInput.filiado_antes_reforma_2019 === undefined
      ? true
      : Boolean(rawInput.filiado_antes_reforma_2019);
  const tempo2019Raw =
    rawInput.tempo_contribuicao_ate_2019_11_anos !== undefined &&
    rawInput.tempo_contribuicao_ate_2019_11_anos !== null
      ? String(rawInput.tempo_contribuicao_ate_2019_11_anos).trim()
      : null;
  const prof = Boolean(rawInput.professor_educacao_basica ?? false);
  const rural = Boolean(rawInput.trabalhador_rural_segurado_especial ?? false);
  const mediaCents =
    rawInput.media_salarial_desde_1994 !== undefined && rawInput.media_salarial_desde_1994 !== null
      ? toCents(rawInput.media_salarial_desde_1994)
      : null;

  const pisoCents = toCents(inss.piso);
  const tetoCents = toCents(inss.teto);

  // Coeficiente padrão: 60% + 2% por ano completo excedente a 15 (F) ou 20 (M)
  const baseTempoCoefInt = sexo === "F" ? 15n : 20n;
  const diffTempoScaled = tempoParts.intVal - baseTempoCoefInt * tempoScaleFactor;
  const anosExcedentes = diffTempoScaled > 0n ? Number(diffTempoScaled / tempoScaleFactor) : 0;
  const coefPadraoScaled2 = 60n + BigInt(anosExcedentes) * 2n; // 0.60 -> 60 (escala 2)
  const percCalculoPadrao = fromCents(coefPadraoScaled2 * 100n); // * 100 em percentual
  const redutorProf = prof ? inss.redutor_professor_anos : 0;

  const regras = [];

  // 1. Urbana
  const idadeMinUrbana = sexo === "F" ? inss.idade_urbana_mulher : inss.idade_urbana_homem;
  const tempoMinUrbana =
    sexo === "F"
      ? inss.tempo_urbana_mulher_anos
      : filiadoPre
        ? inss.tempo_urbana_homem_pre_reforma_anos
        : inss.tempo_urbana_homem_pos_reforma_anos;
  const faltUrb = [];
  if (idadeMeses < idadeMinUrbana * 12) {
    faltUrb.push(`Idade mínima de ${idadeMinUrbana} anos.`);
  }
  if (tempoParts.intVal < BigInt(tempoMinUrbana) * tempoScaleFactor) {
    faltUrb.push(`Tempo mínimo de contribuição de ${tempoMinUrbana} anos.`);
  }
  if (carencia < inss.carencia_meses) {
    faltUrb.push(`Carência mínima de ${inss.carencia_meses} contribuições.`);
  }
  const urbOk = faltUrb.length === 0;
  const urbRmi = clampRmi(mediaCents, coefPadraoScaled2, pisoCents, tetoCents);
  regras.push({
    regra_id: "aposentadoria_idade_urbana",
    nome: "Aposentadoria Programada / Idade Urbana",
    aplicavel: true,
    elegivel: urbOk,
    requisitos_faltantes: faltUrb,
    percentual_calculo: percCalculoPadrao,
    rmi_estimada: urbOk && urbRmi !== null ? fromCents(urbRmi) : null,
    observacao:
      `Exige ${idadeMinUrbana} anos de idade, ${tempoMinUrbana} anos de contribuição ` +
      `e ${inss.carencia_meses} meses de carência.`,
  });

  // 2. Pontos
  const minPontos = (sexo === "F" ? inss.pontos_mulher : inss.pontos_homem) - redutorProf;
  const minTempoTrans =
    (sexo === "F" ? inss.tempo_min_mulher_anos : inss.tempo_min_homem_anos) - redutorProf;
  const faltPts = [];
  if (!filiadoPre) {
    faltPts.push("Exclusiva para filiados ao RGPS até 13/11/2019.");
  } else {
    if (tempoParts.intVal < BigInt(minTempoTrans) * tempoScaleFactor) {
      faltPts.push(`Tempo mínimo de ${minTempoTrans} anos.`);
    }
    if (BigInt(idadeMeses) * tempoScaleFactor + tempoParts.intVal * 12n < BigInt(minPontos * 12) * tempoScaleFactor) {
      faltPts.push(`Mínimo de ${minPontos} pontos (idade + contribuição).`);
    }
    if (carencia < inss.carencia_meses) {
      faltPts.push(`Carência mínima de ${inss.carencia_meses} meses.`);
    }
  }
  const ptsOk = filiadoPre && faltPts.length === 0;
  const ptsRmi = clampRmi(mediaCents, coefPadraoScaled2, pisoCents, tetoCents);
  regras.push({
    regra_id: "transicao_pontos",
    nome: "Regra de Transição por Pontos (EC 103/2019, art. 15)",
    aplicavel: filiadoPre,
    elegivel: ptsOk,
    requisitos_faltantes: faltPts,
    percentual_calculo: percCalculoPadrao,
    rmi_estimada: ptsOk && ptsRmi !== null ? fromCents(ptsRmi) : null,
    observacao:
      `Em ${params.meta.effective_from.slice(0, 4)}: exige ${minPontos} pontos e ` +
      `${minTempoTrans} anos de contribuição` +
      (redutorProf ? " (redutor de professor aplicado)." : "."),
  });

  // 3. Idade progressiva
  const minIdadeProgMeses =
    (sexo === "F"
      ? inss.idade_progressiva_mulher_meses
      : inss.idade_progressiva_homem_meses) -
    redutorProf * 12;
  const faltProg = [];
  if (!filiadoPre) {
    faltProg.push("Exclusiva para filiados ao RGPS até 13/11/2019.");
  } else {
    if (idadeMeses < minIdadeProgMeses) {
      faltProg.push(`Idade mínima progressiva de ${formatMesesInss(minIdadeProgMeses)}.`);
    }
    if (tempoParts.intVal < BigInt(minTempoTrans) * tempoScaleFactor) {
      faltProg.push(`Tempo mínimo de ${minTempoTrans} anos.`);
    }
    if (carencia < inss.carencia_meses) {
      faltProg.push(`Carência mínima de ${inss.carencia_meses} meses.`);
    }
  }
  const progOk = filiadoPre && faltProg.length === 0;
  const progRmi = clampRmi(mediaCents, coefPadraoScaled2, pisoCents, tetoCents);
  regras.push({
    regra_id: "transicao_idade_progressiva",
    nome: "Regra de Transição da Idade Mínima Progressiva (art. 16)",
    aplicavel: filiadoPre,
    elegivel: progOk,
    requisitos_faltantes: faltProg,
    percentual_calculo: percCalculoPadrao,
    rmi_estimada: progOk && progRmi !== null ? fromCents(progRmi) : null,
    observacao:
      `Em ${params.meta.effective_from.slice(0, 4)}: exige ${formatMesesInss(minIdadeProgMeses)} ` +
      `e ${minTempoTrans} anos de contribuição.`,
  });

  // 4. Pedágio 50%
  const baseTempo50Int = BigInt(sexo === "F" ? inss.tempo_min_mulher_anos : inss.tempo_min_homem_anos);
  const faltP50 = [];
  let aplicavelP50 = filiadoPre;
  if (!filiadoPre) {
    faltP50.push("Exclusiva para filiados ao RGPS até 13/11/2019.");
  } else if (tempo2019Raw === null) {
    aplicavelP50 = false;
    faltP50.push("Informe `tempo_contribuicao_ate_2019_11_anos` para auditar o Pedágio 50%.");
  } else {
    const t19 = parseDecimalParts(tempo2019Raw);
    const t19Scale = 10n ** BigInt(t19.scale);
    const diff = baseTempo50Int * t19Scale - t19.intVal;
    const faltava2019 = diff > 0n ? diff : 0n;
    if (faltava2019 === 0n) {
      aplicavelP50 = false;
      faltP50.push("Tempo completo antes de 13/11/2019 (verificar direito adquirido).");
    } else if (faltava2019 > 2n * t19Scale) {
      aplicavelP50 = false;
      const fQuant = fromCents(divHalfUpBigInt(faltava2019 * 100n, t19Scale));
      faltP50.push(`Em 13/11/2019 faltavam ${fQuant} anos (limite máximo: 2 anos).`);
    } else {
      // exigido_p50 = quantize_brl(base_tempo_50 + faltava_2019 * 0.5)
      const exigidoScaled2 = divHalfUpBigInt(
        (baseTempo50Int * t19Scale * 10n + faltava2019 * 5n) * 100n,
        t19Scale * 10n,
      );
      if (tempoScaled2 < exigidoScaled2) {
        faltP50.push(`Tempo exigido com pedágio de 50%: ${fromCents(exigidoScaled2)} anos.`);
      }
      if (carencia < inss.carencia_meses) {
        faltP50.push(`Carência mínima de ${inss.carencia_meses} meses.`);
      }
    }
  }
  const p50Ok = aplicavelP50 && faltP50.length === 0;
  regras.push({
    regra_id: "transicao_pedagio_50",
    nome: "Regra de Transição do Pedágio de 50% (art. 17)",
    aplicavel: aplicavelP50,
    elegivel: p50Ok,
    requisitos_faltantes: faltP50,
    percentual_calculo: null,
    rmi_estimada: null,
    observacao:
      "Não exige idade mínima, mas aplica o fator previdenciário sobre a média salarial desde 07/1994.",
  });

  // 5. Pedágio 100%
  const idadeMinP100 =
    (sexo === "F" ? inss.pedagio_100_idade_mulher : inss.pedagio_100_idade_homem) - redutorProf;
  const baseTempo100Int = BigInt(minTempoTrans);
  const faltP100 = [];
  let aplicavelP100 = filiadoPre;
  if (!filiadoPre) {
    faltP100.push("Exclusiva para filiados ao RGPS até 13/11/2019.");
  } else if (tempo2019Raw === null) {
    aplicavelP100 = false;
    faltP100.push("Informe `tempo_contribuicao_ate_2019_11_anos` para auditar o Pedágio 100%.");
  } else {
    const t19 = parseDecimalParts(tempo2019Raw);
    const t19Scale = 10n ** BigInt(t19.scale);
    const diff = baseTempo100Int * t19Scale - t19.intVal;
    const faltava100 = diff > 0n ? diff : 0n;
    const exigido100Scaled2 = divHalfUpBigInt(
      (baseTempo100Int * t19Scale + faltava100) * 100n,
      t19Scale,
    );
    if (idadeMeses < idadeMinP100 * 12) {
      faltP100.push(`Idade mínima de ${idadeMinP100} anos.`);
    }
    if (tempoScaled2 < exigido100Scaled2) {
      faltP100.push(`Tempo exigido com pedágio de 100%: ${fromCents(exigido100Scaled2)} anos.`);
    }
    if (carencia < inss.carencia_meses) {
      faltP100.push(`Carência mínima de ${inss.carencia_meses} meses.`);
    }
  }
  const p100Ok = aplicavelP100 && faltP100.length === 0;
  const p100Rmi = clampRmi(mediaCents, 100n, pisoCents, tetoCents);
  regras.push({
    regra_id: "transicao_pedagio_100",
    nome: "Regra de Transição do Pedágio de 100% (art. 20)",
    aplicavel: aplicavelP100,
    elegivel: p100Ok,
    requisitos_faltantes: faltP100,
    percentual_calculo: "100.00",
    rmi_estimada: p100Ok && p100Rmi !== null ? fromCents(p100Rmi) : null,
    observacao:
      `Exige ${idadeMinP100} anos de idade e o dobro do tempo que faltava em ` +
      "13/11/2019; garante 100% da média salarial.",
  });

  // 6. Rural
  const idadeMinRural = sexo === "F" ? inss.idade_rural_mulher : inss.idade_rural_homem;
  const faltRural = [];
  if (!rural) {
    faltRural.push("Aplicável apenas com comprovação de atividade rural.");
  } else {
    if (idadeMeses < idadeMinRural * 12) {
      faltRural.push(`Idade mínima rural de ${idadeMinRural} anos.`);
    }
    if (tempoParts.intVal < BigInt(inss.tempo_rural_anos) * tempoScaleFactor && carencia < inss.carencia_meses) {
      faltRural.push(`Mínimo de ${inss.tempo_rural_anos} anos (${inss.carencia_meses} meses) rurais.`);
    }
  }
  const ruralOk = rural && faltRural.length === 0;
  const ruralRmi =
    mediaCents === null ? pisoCents : clampRmi(mediaCents, coefPadraoScaled2, pisoCents, tetoCents);
  regras.push({
    regra_id: "aposentadoria_idade_rural",
    nome: "Aposentadoria por Idade Rural / Segurado Especial",
    aplicavel: rural,
    elegivel: ruralOk,
    requisitos_faltantes: faltRural,
    percentual_calculo: percCalculoPadrao,
    rmi_estimada: ruralOk && ruralRmi !== null ? fromCents(ruralRmi) : null,
    observacao:
      `Exige ${idadeMinRural} anos e ${inss.tempo_rural_anos} anos de atividade rural ` +
      `(piso de ${formatBrlFromCents(pisoCents)} para segurado especial).`,
  });

  const elegiveis = regras.filter((r) => r.elegivel);
  let melhorNome = null;
  let melhorRmi = null;
  if (elegiveis.length > 0) {
    const comRmi = elegiveis.filter((r) => r.rmi_estimada !== null);
    if (comRmi.length > 0) {
      let best = comRmi[0];
      for (const item of comRmi) {
        if (toCents(item.rmi_estimada) > toCents(best.rmi_estimada)) {
          best = item;
        }
      }
      melhorNome = best.nome;
      melhorRmi = best.rmi_estimada;
    } else {
      melhorNome = elegiveis[0].nome;
    }
  }

  let resumo;
  let passos;
  if (elegiveis.length > 0) {
    const rmiTxt =
      melhorRmi !== null ? ` Melhor RMI estimada: ${formatBrlStr(melhorRmi)}.` : "";
    resumo =
      `Elegível em ${elegiveis.length} regra(s) na tabela ${params.meta.version}: ` +
      `${elegiveis.map((r) => r.nome).join(", ")}.${rmiTxt}`;
    passos = [
      "Conferir vínculos e contribuições no CNIS pelo Meu INSS antes de protocolar o pedido " +
        "da regra mais vantajosa.",
    ];
  } else {
    resumo =
      `Ainda não atende aos requisitos completos nas regras avaliadas ` +
      `(pontos atuais: ${fromCents(pontosScaled)}, contribuição: ${tempoRaw} anos).`;
    passos = [
      "Verificar no Meu INSS eventuais períodos não averbados no CNIS (rural, especial, " +
        "militar ou tempo concomitante) e acompanhar a regra mais próxima.",
    ];
  }

  return {
    versao_parametros: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    sexo,
    idade_anos_decimal: fromCents(idadeDecScaled),
    tempo_contribuicao_anos: tempoRaw,
    pontos_atuais: fromCents(pontosScaled),
    regras,
    melhor_regra_elegivel: melhorNome,
    melhor_rmi_estimada: melhorRmi,
    base_legal: inss.legal_basis,
    resumo,
    proximos_passos: passos,
  };
}

// ---------------------------------------------------------------------------
// 9. Fase 2 — PRONAF (Plano Safra da Agricultura Familiar)
// ---------------------------------------------------------------------------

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

const SCALE18 = 10n ** 18n;

function powScaled18(baseScaled, exp) {
  let result = SCALE18;
  let power = baseScaled;
  let remaining = BigInt(exp);
  while (remaining > 0n) {
    if (remaining & 1n) {
      result = (result * power) / SCALE18;
    }
    power = (power * power) / SCALE18;
    remaining >>= 1n;
  }
  return result;
}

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

function percentFromCents(partCents, totalCents) {
  if (totalCents <= 0n) {
    return "0.00";
  }
  return fromCents(divHalfUpBigInt(partCents * 10_000n, totalCents));
}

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

function toIntInRange(raw, fallback, min, max, label) {
  const val = raw === undefined || raw === null || String(raw).trim() === "" ? fallback : Number(raw);
  if (!Number.isInteger(val) || val < min || val > max) {
    throw new Error(`${label} deve ficar entre ${min} e ${max}.`);
  }
  return val;
}

function parsePositiveCentsRequired(raw, label) {
  if (raw === undefined || raw === null || String(raw).trim() === "") {
    throw new Error(`${label} deve ser maior que zero.`);
  }
  const cents = toCents(raw);
  if (cents <= 0n) {
    throw new Error(`${label} deve ser maior que zero.`);
  }
  return cents;
}

function parseNonNegativeCents(raw, fallback, label) {
  const cents = toCents(raw ?? fallback);
  if (cents < 0n) {
    throw new Error(`${label} não pode ser negativo.`);
  }
  return cents;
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

const VALID_INCAPACIDADE_CATEGORIAS = new Set([
  "empregado_clt",
  "domestico",
  "avulso",
  "contribuinte_individual_mei",
  "facultativo",
  "segurado_especial",
]);

const VALID_MATERNIDADE_CATEGORIAS = new Set([
  "empregada_clt",
  "domestica",
  "avulsa",
  "contribuinte_individual",
  "mei",
  "facultativa",
  "segurada_especial",
  "desempregada_periodo_graca",
]);

const VALID_MATERNIDADE_EVENTOS = new Set([
  "parto",
  "adocao_guarda",
  "natimorto",
  "aborto_nao_criminoso",
]);

export function evaluateIncapacidadeTemporaria(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const inssCfg = params.inss_aposentadoria;
  const benCfg = params.inss_beneficios;
  const pisoCents = toCents(inssCfg.piso);
  const tetoCents = toCents(inssCfg.teto);
  const alerts = [];
  const motivos = [];

  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: piso e teto do RGPS aguardam " +
        "decreto e portaria oficiais de 2027.",
    );
  }

  const categoria = rawInput.categoria_segurado ?? "empregado_clt";
  if (!VALID_INCAPACIDADE_CATEGORIAS.has(categoria)) {
    throw new Error(`Categoria de segurado inválida: '${categoria}'.`);
  }
  const mediaRawCents = parsePositiveCentsRequired(
    rawInput.media_salarios_contribuicao,
    "Média dos salários de contribuição",
  );
  const hasMedia12 =
    rawInput.media_ultimos_12_salarios !== undefined &&
    rawInput.media_ultimos_12_salarios !== null &&
    String(rawInput.media_ultimos_12_salarios).trim() !== "";
  const media12Cents = hasMedia12
    ? parsePositiveCentsRequired(rawInput.media_ultimos_12_salarios, "Média dos últimos 12 salários")
    : null;
  const contribMeses = toIntInRange(
    rawInput.contribuicoes_carencia_meses,
    12,
    0,
    1000,
    "Contribuições de carência",
  );
  const mantemQualidade =
    rawInput.mantem_qualidade_segurado === undefined
      ? true
      : Boolean(rawInput.mantem_qualidade_segurado);
  const isentoCarencia = Boolean(rawInput.acidente_ou_doenca_grave_isenta_carencia ?? false);
  const diasAfastamento = toIntInRange(
    rawInput.dias_afastamento,
    30,
    1,
    730,
    "Dias de afastamento",
  );

  const carenciaExigida = isentoCarencia ? 0 : Number(benCfg.incapacidade_carencia_meses);
  if (!mantemQualidade) {
    motivos.push(
      "Ausência de qualidade de segurado na Data de Início da Incapacidade (DII).",
    );
  }
  if (contribMeses < carenciaExigida) {
    motivos.push(
      `Carência insuficiente: ${contribMeses} de ${carenciaExigida} contribuições mensais exigidas.`,
    );
  }
  const elegivel = motivos.length === 0;

  const sbBaseCents = mediaRawCents < tetoCents ? mediaRawCents : tetoCents;
  if (mediaRawCents > tetoCents) {
    alerts.push(
      `Média salarial (${formatBrlFromCents(mediaRawCents)}) limitada ao teto do RGPS ` +
        `(${formatBrlFromCents(tetoCents)}).`,
    );
  }

  const rmi91Cents = mulDecimalHalfUp(sbBaseCents, benCfg.incapacidade_percentual);
  let rmiPosTeto12Cents = rmi91Cents;
  let limitado12 = false;
  if (media12Cents !== null) {
    const lim12Cents = media12Cents < tetoCents ? media12Cents : tetoCents;
    if (lim12Cents < rmi91Cents) {
      rmiPosTeto12Cents = lim12Cents;
      limitado12 = true;
      alerts.push(
        `Trava do art. 29 par. 10 da Lei nº 8.213/1991: benefício limitado à média dos ` +
          `12 últimos salários (${formatBrlFromCents(lim12Cents)}).`,
      );
    }
  }

  const rmiMinPisoCents = rmiPosTeto12Cents > pisoCents ? rmiPosTeto12Cents : pisoCents;
  const rmiCalculadaCents = rmiMinPisoCents < tetoCents ? rmiMinPisoCents : tetoCents;

  let rmiMensalCents = 0n;
  let diasEmp = 0;
  let diasInss = 0;
  let valorInssCents = 0n;
  if (elegivel) {
    rmiMensalCents = rmiCalculadaCents;
    if (categoria === "empregado_clt") {
      const diasMaxEmp = Number(benCfg.incapacidade_dias_empregador_clt);
      diasEmp = diasAfastamento < diasMaxEmp ? diasAfastamento : diasMaxEmp;
      diasInss = diasAfastamento > diasMaxEmp ? diasAfastamento - diasMaxEmp : 0;
      if (diasInss === 0) {
        alerts.push(
          `Afastamento de ${diasAfastamento} dia(s) integralmente coberto pela ` +
            `empresa (primeiros ${diasMaxEmp} dias CLT).`,
        );
      }
    } else {
      diasEmp = 0;
      diasInss = diasAfastamento;
    }
    valorInssCents = divHalfUpBigInt(rmiMensalCents * BigInt(diasInss), 30n);
  }

  const auditTrail = [
    `Categoria ${categoria} | Carência: ${contribMeses}m ` +
      `(exigida: ${carenciaExigida}m; isento=${isentoCarencia ? "True" : "False"}).`,
    `Salário de benefício base (limitado ao teto ${formatBrlFromCents(tetoCents)}): ${formatBrlFromCents(sbBaseCents)} ` +
      `-> 91%: ${formatBrlFromCents(rmi91Cents)} | RMI apurada (piso/teto): ${formatBrlFromCents(rmiMensalCents)}.`,
    `Afastamento (${diasAfastamento}d): ${diasEmp}d empresa / ${diasInss}d INSS -> ` +
      `Estimativa INSS no período: ${formatBrlFromCents(valorInssCents)}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    elegivel,
    isento_carencia: isentoCarencia,
    carencia_exigida_meses: carenciaExigida,
    salario_beneficio_base: fromCents(sbBaseCents),
    rmi_91_porcento: fromCents(rmi91Cents),
    limitado_media_ultimos_12: limitado12,
    rmi_mensal: fromCents(rmiMensalCents),
    dias_afastamento: diasAfastamento,
    dias_pagos_empregador: diasEmp,
    dias_pagos_inss: diasInss,
    valor_estimado_inss_periodo: fromCents(valorInssCents),
    motivos_inelegibilidade: motivos,
    alerts,
    legal_basis: [benCfg.legal_basis],
    audit_trail: auditTrail,
  };
}

export function evaluateSalarioMaternidade(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const inssCfg = params.inss_aposentadoria;
  const benCfg = params.inss_beneficios;
  const pisoCents = toCents(inssCfg.piso);
  const tetoCents = toCents(inssCfg.teto);
  const alerts = [];
  const motivos = [];

  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: piso e teto do RGPS aguardam " +
        "decreto e portaria oficiais de 2027.",
    );
  }

  const categoria = rawInput.categoria_segurada ?? "empregada_clt";
  if (!VALID_MATERNIDADE_CATEGORIAS.has(categoria)) {
    throw new Error(`Categoria de segurada inválida: '${categoria}'.`);
  }
  const evento = rawInput.evento ?? "parto";
  if (!VALID_MATERNIDADE_EVENTOS.has(evento)) {
    throw new Error(`Evento de salário-maternidade inválido: '${evento}'.`);
  }
  const remCents = parseNonNegativeCents(
    rawInput.remuneracao_ou_media_mensal,
    "1621.00",
    "Remuneração ou média mensal",
  );
  const contribMeses = toIntInRange(
    rawInput.contribuicoes_meses,
    12,
    0,
    1000,
    "Contribuições mensais",
  );
  const mantemQualidade =
    rawInput.mantem_qualidade_segurada === undefined
      ? true
      : Boolean(rawInput.mantem_qualidade_segurada);
  const empresaCidada = Boolean(rawInput.empresa_cidada ?? false);

  let carenciaExigida;
  if (categoria === "empregada_clt" || categoria === "domestica" || categoria === "avulsa") {
    carenciaExigida = 0;
  } else if (categoria === "segurada_especial") {
    carenciaExigida = 10;
  } else {
    carenciaExigida = Number(benCfg.maternidade_carencia_pos_adi2110_meses);
    alerts.push(
      "Após a ADI nº 2.110/STF e a IN PRES/INSS nº 188/2025, basta 1 contribuição válida " +
        "(com qualidade de segurada) para contribuinte individual, MEI e facultativa.",
    );
  }

  if (!mantemQualidade) {
    motivos.push("Segurada sem manutenção da qualidade de segurada na data do fato gerador.");
  }
  if (contribMeses < carenciaExigida) {
    motivos.push(
      `Carência insuficiente: ${contribMeses} de ${carenciaExigida} contribuições/meses exigidos.`,
    );
  }
  const elegivel = motivos.length === 0;

  let duracaoDias;
  if (evento === "aborto_nao_criminoso") {
    duracaoDias = Number(benCfg.maternidade_dias_aborto_nao_criminoso);
  } else if (
    empresaCidada &&
    categoria === "empregada_clt" &&
    (evento === "parto" || evento === "adocao_guarda")
  ) {
    duracaoDias = Number(benCfg.maternidade_dias_empresa_cidada);
    alerts.push(
      "Programa Empresa Cidadã (Lei nº 11.770/2008): prorrogação de 60 dias pagos " +
        "pela empresa sobre a licença de 120 dias.",
    );
  } else {
    duracaoDias = Number(benCfg.maternidade_dias_padrao);
  }

  const responsavel =
    categoria === "empregada_clt" && evento !== "adocao_guarda"
      ? "empregador_com_compensacao_inss"
      : "inss_direto";

  let rmiCents = 0n;
  let valorTotalCents = 0n;
  if (elegivel) {
    if (categoria === "segurada_especial") {
      rmiCents = pisoCents;
    } else if (categoria === "empregada_clt" || categoria === "avulsa") {
      rmiCents = remCents > pisoCents ? remCents : pisoCents;
      if (remCents > tetoCents) {
        alerts.push(
          "Para segurada empregada/avulsa, o Salário-Maternidade acompanha a " +
            `remuneração integral sem trava do teto RGPS (${formatBrlFromCents(tetoCents)}), ` +
            "observado apenas o teto constitucional do art. 248 da CF.",
        );
      }
    } else {
      const comPiso = remCents > pisoCents ? remCents : pisoCents;
      rmiCents = comPiso < tetoCents ? comPiso : tetoCents;
    }
    valorTotalCents = divHalfUpBigInt(rmiCents * BigInt(duracaoDias), 30n);
  }

  const auditTrail = [
    `Categoria ${categoria} | Evento ${evento} | Carência: ` +
      `${contribMeses}m (exigida: ${carenciaExigida}m) -> Elegível: ${elegivel ? "True" : "False"}.`,
    `Duração: ${duracaoDias} dias | Responsável pelo pagamento: ${responsavel}.`,
    `RMI mensal: ${formatBrlFromCents(rmiCents)} -> Total estimado no período: ${formatBrlFromCents(valorTotalCents)}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    elegivel,
    categoria_segurada: categoria,
    evento,
    carencia_exigida_meses: carenciaExigida,
    duracao_dias: duracaoDias,
    rmi_mensal: fromCents(rmiCents),
    valor_total_estimado: fromCents(valorTotalCents),
    responsavel_pagamento: responsavel,
    motivos_inelegibilidade: motivos,
    alerts,
    legal_basis: [benCfg.legal_basis],
    audit_trail: auditTrail,
  };
}

export function evaluatePensaoMorte(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const inssCfg = params.inss_aposentadoria;
  const benCfg = params.inss_beneficios;
  const pisoCents = toCents(inssCfg.piso);
  const tetoCents = toCents(inssCfg.teto);
  const alerts = [];
  const motivos = [];

  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: piso e teto do RGPS aguardam " +
        "decreto e portaria oficiais de 2027.",
    );
  }

  const baseRawCents = parsePositiveCentsRequired(
    rawInput.valor_aposentadoria_ou_base_instituidor,
    "Valor da aposentadoria ou base do instituidor",
  );
  const numDeps = toIntInRange(rawInput.numero_dependentes, 1, 1, 20, "Número de dependentes");
  const existePcd = Boolean(rawInput.existe_dependente_invalido_ou_pcd_grave ?? false);
  const unicaFonte =
    rawInput.unica_fonte_renda_formal === undefined
      ? true
      : Boolean(rawInput.unica_fonte_renda_formal);
  const incluiConjuge =
    rawInput.inclui_conjuge_ou_companheiro === undefined
      ? true
      : Boolean(rawInput.inclui_conjuge_ou_companheiro);
  const hasIdadeConjuge =
    rawInput.idade_conjuge_no_obito !== undefined &&
    rawInput.idade_conjuge_no_obito !== null &&
    String(rawInput.idade_conjuge_no_obito).trim() !== "";
  const idadeConjuge = hasIdadeConjuge
    ? toIntInRange(rawInput.idade_conjuge_no_obito, 40, 14, 120, "Idade do cônjuge")
    : null;
  const mesesUniao = toIntInRange(rawInput.meses_casamento_ou_uniao, 24, 0, 1000, "Meses de união");
  const contribMeses = toIntInRange(
    rawInput.contribuicoes_instituidor_meses,
    18,
    0,
    1000,
    "Contribuições do instituidor",
  );
  const acidente = Boolean(rawInput.obito_acidente_ou_doenca_trabalho ?? false);
  const mantemQualidade =
    rawInput.mantem_qualidade_segurado_no_obito === undefined
      ? true
      : Boolean(rawInput.mantem_qualidade_segurado_no_obito);

  if (!mantemQualidade) {
    motivos.push("Instituidor sem qualidade de segurado na data do óbito.");
  }
  const elegivel = motivos.length === 0;

  const baseComPisoCents = baseRawCents > pisoCents ? baseRawCents : pisoCents;
  const baseCalculoCents = baseComPisoCents < tetoCents ? baseComPisoCents : tetoCents;
  if (baseRawCents > tetoCents) {
    alerts.push(
      `Base do instituidor (${formatBrlFromCents(baseRawCents)}) limitada ao teto do RGPS ` +
        `(${formatBrlFromCents(tetoCents)}).`,
    );
  }

  let cotaRatioScale2;
  if (existePcd) {
    cotaRatioScale2 = 100n;
  } else {
    const rawScale2 =
      toScaled(benCfg.pensao_cota_familiar, 2) +
      toScaled(benCfg.pensao_cota_por_dependente, 2) * BigInt(numDeps);
    cotaRatioScale2 = rawScale2 < 100n ? rawScale2 : 100n;
  }
  const cotaPct = fromCents(cotaRatioScale2 * 100n);
  const valorBrutoCotasCents = divHalfUpBigInt(baseCalculoCents * cotaRatioScale2, 100n);

  let valorTotalCents = 0n;
  let valorDepCents = 0n;
  if (elegivel) {
    if (unicaFonte) {
      valorTotalCents = valorBrutoCotasCents > pisoCents ? valorBrutoCotasCents : pisoCents;
    } else {
      valorTotalCents = valorBrutoCotasCents;
      if (valorBrutoCotasCents < pisoCents) {
        alerts.push(
          `Benefício calculado abaixo de 1 SM (${formatBrlFromCents(pisoCents)}) por haver outra ` +
            "fonte formal de renda/benefício (EC nº 103/2019, art. 23 par. 2º).",
        );
      }
    }
    valorDepCents = divHalfUpBigInt(valorTotalCents, BigInt(numDeps));
    if (!existePcd) {
      alerts.push(
        "Cotas individuais de 10% cessam quando o dependente perde essa condição e não " +
          "revertem aos demais (EC nº 103/2019, art. 23 par. 1º).",
      );
    }
  }

  const minContrib = Number(benCfg.pensao_min_contribuicoes_duracao_longa);
  const minUniao = Number(benCfg.pensao_min_meses_uniao_duracao_longa);
  let duracaoTipo;
  let duracaoMeses = null;
  let duracaoDesc;

  if (!incluiConjuge) {
    duracaoTipo = "nao_aplicavel";
    duracaoDesc =
      "Cônjuge/companheiro não incluído; filhos/equiparados recebem até 21 anos " +
      "(ou sem limite etário se inválido/PcD grave).";
  } else if (!elegivel) {
    duracaoTipo = "nao_aplicavel";
    duracaoDesc = "Benefício inelegível por perda da qualidade de segurado.";
  } else if (!acidente && (contribMeses < minContrib || mesesUniao < minUniao)) {
    duracaoTipo = "temporaria_4_meses";
    duracaoMeses = Number(benCfg.pensao_duracao_curta_meses);
    duracaoDesc =
      `${duracaoMeses} meses (exige >= ${minContrib} contribuições e >= ${minUniao} meses de união ` +
      "para tabela etária; exceto acidente).";
  } else if (idadeConjuge === null) {
    duracaoTipo = "idade_nao_informada";
    duracaoDesc =
      "Informe idade_conjuge_no_obito para aplicar a tabela da Portaria ME nº 424/2020.";
  } else if (idadeConjuge >= Number(benCfg.pensao_idade_vitalicia_min)) {
    duracaoTipo = "vitalicia";
    duracaoDesc =
      `Vitalícia (cônjuge com ${idadeConjuge} anos na data do óbito, ` +
      `>= ${Number(benCfg.pensao_idade_vitalicia_min)} anos).`;
  } else {
    duracaoTipo = "temporaria";
    let anosLabel;
    if (idadeConjuge <= Number(benCfg.pensao_idade_3_anos_max)) {
      duracaoMeses = 36;
      anosLabel = 3;
    } else if (idadeConjuge <= Number(benCfg.pensao_idade_6_anos_max)) {
      duracaoMeses = 72;
      anosLabel = 6;
    } else if (idadeConjuge <= Number(benCfg.pensao_idade_10_anos_max)) {
      duracaoMeses = 120;
      anosLabel = 10;
    } else if (idadeConjuge <= Number(benCfg.pensao_idade_15_anos_max)) {
      duracaoMeses = 180;
      anosLabel = 15;
    } else {
      duracaoMeses = 240;
      anosLabel = 20;
    }
    duracaoDesc =
      `${anosLabel} anos (${duracaoMeses} meses) pela tabela etária da ` +
      `Portaria ME nº 424/2020 (${idadeConjuge} anos no óbito).`;
  }

  const auditTrail = [
    `Base do instituidor (piso ${formatBrlFromCents(pisoCents)} / teto ${formatBrlFromCents(tetoCents)}): ` +
      `${formatBrlFromCents(baseCalculoCents)} | Dependentes: ${numDeps} ` +
      `(inválido/PcD: ${existePcd ? "True" : "False"}).`,
    `Cota aplicada: ${cotaPct}% -> Valor bruto das cotas: ${formatBrlFromCents(valorBrutoCotasCents)} | ` +
      `Total mensal: ${formatBrlFromCents(valorTotalCents)} (${formatBrlFromCents(valorDepCents)}/dependente).`,
    `Duração cônjuge (${duracaoTipo}): ${duracaoDesc}`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    elegivel,
    base_calculo: fromCents(baseCalculoCents),
    numero_dependentes: numDeps,
    cota_percentual: cotaPct,
    valor_bruto_cotas: fromCents(valorBrutoCotasCents),
    valor_mensal_total: fromCents(valorTotalCents),
    valor_por_dependente: fromCents(valorDepCents),
    duracao_conjuge_tipo: duracaoTipo,
    duracao_conjuge_meses: duracaoMeses,
    duracao_conjuge_descricao: duracaoDesc,
    motivos_inelegibilidade: motivos,
    alerts,
    legal_basis: [benCfg.legal_basis],
    audit_trail: auditTrail,
  };
}

// ---------------------------------------------------------------------------
// 13. Educação Superior: ProUni, FIES / FIES Social e Pé-de-Meia Licenciaturas
// ---------------------------------------------------------------------------

export function evaluateProuniFies(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const ed = params.educacao_superior;

  const membros = Math.max(1, Number(rawInput.numero_membros_familia ?? 1));
  const membrosBig = BigInt(membros);
  const rendaTotalCents = toCents(rawInput.renda_familiar_bruta_mensal ?? "0.00");
  if (rendaTotalCents < 0n) {
    throw new Error("Renda familiar bruta mensal não pode ser negativa.");
  }
  const rendaPcCents = perCapitaCents(rendaTotalCents, membros);

  const mediaEnemCents = toCents(rawInput.media_enem ?? "0.00");
  const notaRedacaoCents = toCents(rawInput.nota_redacao ?? "500.00");
  const anoEnem = Number(rawInput.ano_enem ?? 2025);
  const treineiro = Boolean(rawInput.participou_como_treineiro ?? false);
  const perfilProuni = rawInput.perfil_escolar_prouni ?? "escola_publica_integral";
  const licenciaturaOuPedagogia = Boolean(rawInput.curso_licenciatura_ou_pedagogia ?? false);
  const possuiDiploma = Boolean(rawInput.possui_diploma_superior ?? false);
  const cadunicoAtivo = Boolean(rawInput.cadunico_ativo ?? false);
  const contratoFiesAberto = Boolean(rawInput.possui_contrato_fies_em_aberto ?? false);

  const alerts = [];
  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: tetos vinculados ao salário mínimo " +
        "e editais MEC/CAPES de 2027 aguardam publicação oficial.",
    );
  }

  // --- ProUni ---
  const prouniMotivos = [];
  const isProf = perfilProuni === "professor_rede_publica";
  const prouniNotaMinCents = toCents(ed.prouni_nota_minima_enem);
  const prouniIntLimCents = toCents(ed.prouni_limite_integral_per_capita);
  const prouniParcLimCents = toCents(ed.prouni_limite_parcial_per_capita);

  if (treineiro) {
    prouniMotivos.push("Notas obtidas como treineiro no ENEM não podem ser utilizadas no ProUni.");
  }
  if (anoEnem < Number(ed.prouni_ano_enem_min) || anoEnem > Number(ed.prouni_ano_enem_max)) {
    prouniMotivos.push(
      `ProUni aceita apenas uma das duas últimas edições do ENEM ` +
        `(${ed.prouni_ano_enem_min} ou ${ed.prouni_ano_enem_max} nesta vigência).`,
    );
  }
  if (mediaEnemCents < prouniNotaMinCents) {
    prouniMotivos.push(
      `Média no ENEM (${fromCents(mediaEnemCents)}) inferior ao mínimo de ${ed.prouni_nota_minima_enem} pontos.`,
    );
  }
  if (notaRedacaoCents <= 0n) {
    prouniMotivos.push("Nota da redação no ENEM precisa ser superior a zero.");
  }

  if (isProf) {
    if (!licenciaturaOuPedagogia) {
      prouniMotivos.push(
        "Professor da rede pública sem comprovação de renda só concorre pelo ProUni " +
          "em cursos de licenciatura ou Pedagogia.",
      );
    }
  } else if (possuiDiploma) {
    prouniMotivos.push(
      "ProUni exige não possuir diploma de curso superior concluído (exceto " +
        "professores da rede pública em licenciatura/Pedagogia).",
    );
  }

  const prouniDispensaRenda = isProf;
  let prouniStatus = "ineligible";
  let prouniBolsaTipo = "nao_elegivel";
  let prouniBolsaPct = 0;

  if (isProf) {
    if (prouniMotivos.length === 0) {
      prouniStatus = "eligible";
      prouniBolsaTipo = "integral_100";
      prouniBolsaPct = 100;
    }
  } else {
    let candidateTipo = "parcial_50";
    let candidatePct = 50;
    if (rendaTotalCents <= prouniIntLimCents * membrosBig) {
      candidateTipo = "integral_100";
      candidatePct = 100;
    } else if (rendaTotalCents <= prouniParcLimCents * membrosBig) {
      candidateTipo = "parcial_50";
      candidatePct = 50;
    } else {
      candidatePct = 0;
      prouniMotivos.push(
        `Renda familiar per capita (${formatBrlFromCents(rendaPcCents)}) superior ao teto de ` +
          `3 salários mínimos (${formatBrlFromCents(prouniParcLimCents)}) para o ProUni.`,
      );
    }

    if (prouniMotivos.length === 0) {
      prouniStatus = "eligible";
      prouniBolsaTipo = candidateTipo;
      prouniBolsaPct = candidatePct;
    }
  }

  if (prouniStatus === "eligible" && perfilProuni === "particular_sem_bolsa") {
    alerts.push(
      "Candidato egresso de escola particular sem bolsa concorre apenas após esgotadas " +
        "as vagas prioritárias de rede pública, bolsistas e PcD (Lei nº 14.350/2022).",
    );
  }

  // --- FIES / FIES Social ---
  const fiesMotivos = [];
  const fiesNotaMinCents = toCents(ed.fies_nota_minima_enem);
  const fiesLimCents = toCents(ed.fies_limite_per_capita);
  const fiesMinRegCents = toCents(ed.fies_renda_familiar_minima_regular);
  const fiesSocialLimCents = toCents(ed.fies_social_limite_per_capita);

  if (treineiro) {
    fiesMotivos.push("Participação apenas como treineiro não é aceita no FIES.");
  }
  if (anoEnem < Number(ed.fies_ano_enem_minimo)) {
    fiesMotivos.push(`FIES exige edição do ENEM a partir de ${ed.fies_ano_enem_minimo}.`);
  }
  if (mediaEnemCents < fiesNotaMinCents) {
    fiesMotivos.push(
      `Média no ENEM (${fromCents(mediaEnemCents)}) inferior ao mínimo de ${ed.fies_nota_minima_enem} pontos.`,
    );
  }
  if (notaRedacaoCents <= 0n) {
    fiesMotivos.push("Nota da redação no ENEM precisa ser superior a zero.");
  }
  if (contratoFiesAberto) {
    fiesMotivos.push(
      "Candidato com contrato FIES ativo/em aberto precisa quitar ou encerrar o financiamento anterior.",
    );
  }
  if (rendaTotalCents > fiesLimCents * membrosBig) {
    fiesMotivos.push(
      `Renda familiar per capita (${formatBrlFromCents(rendaPcCents)}) superior ao teto de ` +
        `3 salários mínimos (${formatBrlFromCents(fiesLimCents)}) do FIES.`,
    );
  }

  let fiesStatus = "ineligible";
  let fiesModalidade = "nao_elegivel";
  let fiesAte100 = false;
  let fiesDispensaCpsa = false;

  if (fiesMotivos.length === 0) {
    const isSocialIncome = rendaTotalCents <= fiesSocialLimCents * membrosBig;
    if (isSocialIncome) {
      if (cadunicoAtivo) {
        fiesStatus = "eligible";
        fiesModalidade = "fies_social";
        fiesAte100 = true;
        fiesDispensaCpsa = true;
      } else if (rendaTotalCents < fiesMinRegCents) {
        fiesStatus = "eligible_pending_cadunico";
        fiesModalidade = "fies_social";
        fiesAte100 = true;
        fiesDispensaCpsa = true;
        alerts.push(
          "Renda familiar bruta total abaixo de 1 salário mínimo requer inscrição ativa " +
            "no CadÚnico para liberar o FIES Social (dispensa de renda mínima e " +
            "comprovação na CPSA).",
        );
      } else {
        fiesStatus = "eligible";
        fiesModalidade = "fies_regular";
        alerts.push(
          "Com inscrição ativa no CadÚnico no CRAS, esta renda per capita (<= 0,5 SM) " +
            "enquadra no FIES Social com reserva de vagas (50%), até 100% de " +
            "financiamento e dispensa de comprovação de renda na CPSA.",
        );
      }
    } else if (rendaTotalCents < fiesMinRegCents) {
      fiesMotivos.push(
        `FIES regular exige renda familiar mensal bruta mínima de 1 salário mínimo ` +
          `(${formatBrlFromCents(fiesMinRegCents)}).`,
      );
      fiesStatus = "ineligible";
    } else {
      fiesStatus = "eligible";
      fiesModalidade = "fies_regular";
    }
  }

  if (
    possuiDiploma &&
    (fiesStatus === "eligible" || fiesStatus === "eligible_pending_cadunico")
  ) {
    alerts.push(
      "Candidato com curso superior concluído só pode obter FIES se não tiver sido " +
        "beneficiado anteriormente pelo financiamento (ou se já quitou integralmente).",
    );
  }

  const podeCombinar = prouniBolsaTipo === "parcial_50" && fiesStatus === "eligible";
  const pdmNotaMinCents = toCents(ed.pe_de_meia_lic_nota_minima_enem);
  const elegivelPdmLic =
    licenciaturaOuPedagogia &&
    !treineiro &&
    mediaEnemCents >= pdmNotaMinCents &&
    notaRedacaoCents > 0n;

  if (podeCombinar) {
    alerts.push(
      "É possível combinar bolsa parcial de 50% do ProUni com financiamento pelo FIES " +
        "para os outros 50% na mesma instituição participante.",
    );
  }
  if (elegivelPdmLic) {
    alerts.push(
      `Nota ENEM >= ${ed.pe_de_meia_lic_nota_minima_enem} em licenciatura: verifique ` +
        "também o Pé-de-Meia Licenciaturas (R$ 1.050,00/mês pela CAPES via " +
        "Sisu/ProUni/FIES presencial).",
    );
  }

  const proximosPassos = [];
  if (prouniStatus === "eligible") {
    proximosPassos.push(
      `Inscrever-se no Portal Acesso Único (ProUni) para bolsa de ${prouniBolsaPct}% ` +
        "dentro do cronograma semestral do MEC.",
    );
  }
  if (fiesStatus === "eligible") {
    if (fiesModalidade === "fies_social") {
      proximosPassos.push(
        "Inscrever-se no Portal Acesso Único na modalidade FIES Social (até 100% " +
          "dos encargos financiados, sem comprovação de renda na CPSA).",
      );
    } else {
      proximosPassos.push(
        "Inscrever-se no FIES pelo Portal Acesso Único e preparar comprovantes de renda " +
          "familiar para validação na CPSA da faculdade.",
      );
    }
  } else if (fiesStatus === "eligible_pending_cadunico") {
    proximosPassos.push(
      "Atualizar ou realizar inscrição no CadÚnico junto ao CRAS antes do edital para " +
        "liberar o FIES Social com até 100% de financiamento.",
    );
  }

  if (proximosPassos.length === 0) {
    proximosPassos.push(
      "Conferir os requisitos pendentes de nota do ENEM ou faixa de renda para o próximo " +
        "edital semestral do MEC.",
    );
  }

  const auditTrail = [
    `Renda familiar bruta: ${formatBrlFromCents(rendaTotalCents)} ÷ ${membros} ` +
      `membro(s) = ${formatBrlFromCents(rendaPcCents)} per capita.`,
    `ProUni: status=${prouniStatus}, bolsa=${prouniBolsaTipo} (${prouniBolsaPct}%), ` +
      `ENEM ${anoEnem} (média ${fromCents(mediaEnemCents)}, redação ${fromCents(notaRedacaoCents)}).`,
    `FIES: status=${fiesStatus}, modalidade=${fiesModalidade}, ` +
      `ate_100=${fiesAte100 ? "True" : "False"}, dispensa_cpsa=${fiesDispensaCpsa ? "True" : "False"}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    renda_per_capita: fromCents(rendaPcCents),
    prouni_status: prouniStatus,
    prouni_bolsa_tipo: prouniBolsaTipo,
    prouni_bolsa_percentual: prouniBolsaPct,
    prouni_dispensa_renda_professor: prouniDispensaRenda,
    prouni_motivos: prouniMotivos,
    fies_status: fiesStatus,
    fies_modalidade: fiesModalidade,
    fies_financiamento_ate_100: fiesAte100,
    fies_dispensa_comprovacao_cpsa: fiesDispensaCpsa,
    fies_motivos: fiesMotivos,
    pode_combinar_prouni_parcial_com_fies: podeCombinar,
    elegivel_pe_de_meia_licenciaturas_indicativo: elegivelPdmLic,
    proximos_passos: proximosPassos,
    alerts,
    legal_basis: [ed.legal_basis_prouni, ed.legal_basis_fies],
    audit_trail: auditTrail,
  };
}

export function evaluatePeDeMeiaLicenciaturas(bundle, rawInput, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, referenceDateIso);
  const ed = params.educacao_superior;

  const mediaEnemCents = toCents(rawInput.media_enem ?? "0.00");
  const notaRedacaoCents = toCents(rawInput.nota_redacao ?? "600.00");
  const treineiro = Boolean(rawInput.participou_como_treineiro ?? false);
  const formaIngresso = rawInput.forma_ingresso ?? "sisu";
  const presencial = rawInput.curso_licenciatura_presencial ?? true;
  const duracaoMeses = Math.max(12, Math.min(72, Number(rawInput.duracao_curso_meses ?? 48)));
  const iesHabilitada = rawInput.instituicao_habilitada_mec ?? true;

  const motivos = [];
  const alerts = [];
  if (params.meta.provisional) {
    alerts.push(
      "Tabela normativa provisória para o exercício: aguarda publicação do Edital CAPES 2027.",
    );
  }

  const notaMinCents = toCents(ed.pe_de_meia_lic_nota_minima_enem);
  if (treineiro) {
    motivos.push("Notas obtidas como treineiro no ENEM não são aceitas no Pé-de-Meia Licenciaturas.");
  }
  if (!["sisu", "prouni", "fies"].includes(formaIngresso)) {
    motivos.push("Ingresso precisa ocorrer via Sisu, ProUni ou FIES em edital aderente.");
  }
  if (!presencial) {
    motivos.push("Benefício restrito a cursos presenciais de licenciatura (EAD não elegível).");
  }
  if (mediaEnemCents < notaMinCents) {
    motivos.push(
      `Média no ENEM (${fromCents(mediaEnemCents)}) inferior à nota de corte mínima de ` +
        `${ed.pe_de_meia_lic_nota_minima_enem} pontos.`,
    );
  }
  if (notaRedacaoCents <= 0n) {
    motivos.push("Nota da redação no ENEM precisa ser superior a zero.");
  }
  if (!iesHabilitada) {
    motivos.push(
      "Instituição de Ensino Superior precisa estar habilitada/aderente ao edital CAPES/MEC.",
    );
  }

  const elegivel = motivos.length === 0;
  let meses = 0;
  let bolsaCents = 0n;
  let poupancaCents = 0n;
  let totalMensalCents = 0n;
  let totalLivreCents = 0n;
  let totalPoupancaCents = 0n;
  let totalAcumCents = 0n;
  let status = "ineligible";
  let proximosPassos;

  if (elegivel) {
    meses = Math.min(duracaoMeses, Number(ed.pe_de_meia_lic_max_meses));
    const mesesBig = BigInt(meses);
    bolsaCents = toCents(ed.pe_de_meia_lic_bolsa_mensal);
    poupancaCents = toCents(ed.pe_de_meia_lic_poupanca_mensal);
    totalMensalCents = toCents(ed.pe_de_meia_lic_total_mensal);
    totalLivreCents = bolsaCents * mesesBig;
    totalPoupancaCents = poupancaCents * mesesBig;
    totalAcumCents = totalMensalCents * mesesBig;
    status = "eligible";

    alerts.push("O Pé-de-Meia Licenciaturas não possui limite de renda familiar per capita.");
    alerts.push(
      `A poupança acumulada de ${formatBrlFromCents(poupancaCents)}/mês só é liberada após ` +
        "conclusão do curso e ingresso como docente na rede pública de educação básica em " +
        `até ${ed.pe_de_meia_lic_prazo_ingresso_docencia_anos} anos (sob pena de não saque/ressarcimento em descumprimento).`,
    );
    alerts.push(
      "Seleção e pagamento dependem da adesão no cadastro na Plataforma Freire (CAPES) " +
        "e da disponibilidade orçamentária do edital.",
    );
    if (duracaoMeses > Number(ed.pe_de_meia_lic_max_meses)) {
      alerts.push(
        `O incentivo poupança é limitado ao máximo de ${ed.pe_de_meia_lic_max_meses} ` +
          `mensalidades regulares (duração informada: ${duracaoMeses} meses).`,
      );
    }
    proximosPassos = [
      `Cadastrar currículo na Plataforma Freire da CAPES após matrícula via ${formaIngresso.toUpperCase()} ` +
        "dentro do prazo do edital vigente.",
      "Manter desempenho acadêmico e integralização no prazo regular do curso.",
    ];
  } else {
    proximosPassos = [
      "Verificar os critérios de ingresso federal presencial e nota mínima (>= 650) na próxima edição.",
    ];
  }

  const auditTrail = [
    `Ingresso: ${formaIngresso.toUpperCase()} presencial=${presencial ? "True" : "False"} | ` +
      `ENEM média ${fromCents(mediaEnemCents)} (mínimo ${ed.pe_de_meia_lic_nota_minima_enem}).`,
    `Mensalidade considerada: ${meses} mês(es) x (${formatBrlFromCents(bolsaCents)} bolsa + ` +
      `${formatBrlFromCents(poupancaCents)} poupança = ${formatBrlFromCents(totalMensalCents)}/mês) ` +
      `-> Total ${formatBrlFromCents(totalAcumCents)}.`,
  ];

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    elegivel,
    meses_beneficio_considerados: meses,
    bolsa_mensal_saque_livre: fromCents(bolsaCents),
    poupanca_mensal_retida: fromCents(poupancaCents),
    total_mensal: fromCents(totalMensalCents),
    total_saque_livre_curso: fromCents(totalLivreCents),
    total_poupanca_acumulada_curso: fromCents(totalPoupancaCents),
    total_acumulado_curso: fromCents(totalAcumCents),
    prazo_ingresso_rede_publica_anos: Number(ed.pe_de_meia_lic_prazo_ingresso_docencia_anos),
    motivos_inelegibilidade: motivos,
    alerts,
    proximos_passos: proximosPassos,
    legal_basis: [ed.legal_basis_pe_de_meia_lic],
    audit_trail: auditTrail,
  };
}

// ---------------------------------------------------------------------------
// 14. Crédito Produtivo, Campo e Mobilidade (PAA, Programa Acredita, Move Brasil)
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

const FGTS_MESES_PT = [
  "",
  "Janeiro",
  "Fevereiro",
  "Março",
  "Abril",
  "Maio",
  "Junho",
  "Julho",
  "Agosto",
  "Setembro",
  "Outubro",
  "Novembro",
  "Dezembro",
];

function addMonthsFirstDayIso(baseDateIso, monthsAhead) {
  const year = Number(baseDateIso.slice(0, 4));
  const month = Number(baseDateIso.slice(5, 7));
  const totalMonths = year * 12 + (month - 1) + monthsAhead;
  const outYear = Math.floor(totalMonths / 12);
  const outMonth = (totalMonths % 12) + 1;
  return `${String(outYear).padStart(4, "0")}-${String(outMonth).padStart(2, "0")}-01`;
}

export function evaluateFgtsSaqueAniversario(bundle, rawInput = {}, referenceDateIso = null) {
  assertZeroPii(rawInput);
  const effectiveRef =
    referenceDateIso && String(referenceDateIso).trim()
      ? String(referenceDateIso).trim()
      : rawInput.reference_date || null;
  const { params, refDate } = loadParams(bundle, effectiveRef);
  const fg = params.fgts_saque_aniversario;

  const saldoCents = toCents(rawInput.saldo_fgts_total ?? "10000.00");
  const bloqueioCents = toCents(rawInput.valor_bloqueado_antecipacao ?? "0.00");
  if (saldoCents < 0n || bloqueioCents < 0n) {
    throw new Error("Saldo do FGTS e valor bloqueado não podem ser negativos.");
  }
  const saldoLivreCents = saldoCents > bloqueioCents ? saldoCents - bloqueioCents : 0n;

  const mesAniversario = Math.trunc(Number(rawInput.mes_aniversario ?? 6));
  if (mesAniversario < 1 || mesAniversario > 12) {
    throw new Error("Mês de aniversário deve ficar entre 1 e 12.");
  }

  const modalidade = rawInput.modalidade_atual === "saque_rescisao" ? "saque_rescisao" : "saque_aniversario";
  const validCenarios = new Set(["sem_justa_causa", "acordo_mutuo", "pedido_demissao", "justa_causa"]);
  const cenarioRaw = String(rawInput.cenario_demissao ?? "sem_justa_causa");
  const cenario = validCenarios.has(cenarioRaw) ? cenarioRaw : "sem_justa_causa";
  const antecipacaoAtiva = Boolean(rawInput.possui_antecipacao_ativa ?? false);
  const diasAdesao = Math.trunc(Number(rawInput.dias_desde_adesao_saque_aniversario ?? 120));
  if (diasAdesao < 0 || diasAdesao > 3650) {
    throw new Error("Dias desde a adesão devem ficar entre 0 e 3650.");
  }
  const simularRetorno = Boolean(rawInput.simular_retorno_saque_rescisao ?? false);

  const faixas = fg.faixas;
  let faixaIdx = faixas.length;
  let faixaSel = faixas[faixas.length - 1];
  let prevLimitCents = 0n;
  for (let i = 0; i < faixas.length; i += 1) {
    const f = faixas[i];
    const ateCents = f.ate !== null && f.ate !== undefined ? toCents(f.ate) : null;
    if (ateCents === null || saldoCents <= ateCents) {
      faixaIdx = i + 1;
      faixaSel = f;
      break;
    }
    prevLimitCents = ateCents;
  }

  let faixaDesc;
  if (faixaSel.ate === null || faixaSel.ate === undefined) {
    faixaDesc = `Faixa ${faixaIdx} (acima de ${formatBrlFromCents(prevLimitCents)})`;
  } else if (faixaIdx === 1) {
    faixaDesc = `Faixa 1 (até ${formatBrlFromCents(toCents(faixaSel.ate))})`;
  } else {
    faixaDesc = `Faixa ${faixaIdx} (de ${formatBrlFromCents(prevLimitCents + 1n)} até ${formatBrlFromCents(toCents(faixaSel.ate))})`;
  }

  const aliqCents = toCents(faixaSel.aliquota_pct);
  const adicionalCents = toCents(faixaSel.parcela_adicional);
  const valorSaqueAnualCents = divHalfUpBigInt(saldoCents * aliqCents, 10_000n) + adicionalCents;

  const janelaMesesApos = Number(fg.janela_saque_meses_apos_aniversario);
  const mesFim = ((mesAniversario - 1 + janelaMesesApos) % 12) + 1;
  const mesInicioNome = FGTS_MESES_PT[mesAniversario];
  const mesFimNome = FGTS_MESES_PT[mesFim];
  const refMonth = Number(refDate.slice(5, 7));
  const mesesJanela = new Set();
  for (let offset = 0; offset <= janelaMesesApos; offset += 1) {
    mesesJanela.add(((mesAniversario - 1 + offset) % 12) + 1);
  }
  const emJanelaRef = mesesJanela.has(refMonth);

  const sufixoAno = mesFim < mesAniversario ? " do ano seguinte" : "";
  const janelaDesc = `1º dia útil de ${mesInicioNome} até o último dia útil de ${mesFimNome}${sufixoAno} (3 meses)`;

  let multaPctStr;
  let valorMultaCents;
  let totalRescisaoCents;
  let totalAniversarioCents;
  if (cenario === "sem_justa_causa") {
    multaPctStr = fg.multa_sem_justa_causa_pct;
    valorMultaCents = divHalfUpBigInt(saldoCents * toCents(multaPctStr), 10_000n);
    totalRescisaoCents = saldoCents + valorMultaCents;
    totalAniversarioCents = valorMultaCents;
  } else if (cenario === "acordo_mutuo") {
    multaPctStr = fg.multa_acordo_mutuo_pct;
    valorMultaCents = divHalfUpBigInt(saldoCents * toCents(multaPctStr), 10_000n);
    totalRescisaoCents = divHalfUpBigInt((saldoCents + valorMultaCents) * 80n, 100n);
    totalAniversarioCents = valorMultaCents;
  } else {
    multaPctStr = "0.00";
    valorMultaCents = 0n;
    totalRescisaoCents = 0n;
    totalAniversarioCents = 0n;
  }

  const saldoRetidoCents = saldoCents;
  const diferencaImediataCents = totalRescisaoCents - totalAniversarioCents;

  const carenciaRetornoMes = Number(fg.carencia_retorno_mes_efetivacao);
  const dataEfetivacaoRetorno = addMonthsFirstDayIso(refDate, carenciaRetornoMes);
  const retornoBloqueado = antecipacaoAtiva || bloqueioCents > 0n;

  const antCarenciaDias = Number(fg.antecipacao_carencia_dias);
  const elegivelAntecipacao = modalidade === "saque_aniversario" && diasAdesao >= antCarenciaDias;
  const maxParcelasVigente =
    refDate < "2027-04-01"
      ? Number(fg.antecipacao_max_parcelas)
      : Number(fg.antecipacao_max_parcelas_pos_transicao);

  const notaMp1331 =
    "Atenção sobre a MP nº 1.331/2025: a liberação extraordinária de saldos retidos valeu apenas para demissões sem justa causa ocorridas até 23/12/2025. Para demissões posteriores sem nova norma vigente, quem está no Saque-Aniversário recebe na rescisão apenas a multa rescisória (40% ou 20%), permanecendo o saldo retido na conta vinculada (mantidas as demais hipóteses legais, como moradia).";

  const alerts = [];
  if ((cenario === "sem_justa_causa" || cenario === "acordo_mutuo") && saldoCents > 0n) {
    alerts.push(
      `Impacto na demissão (${cenario}): no Saque-Aniversário você saca de imediato apenas ${formatBrlFromCents(totalAniversarioCents)} (multa de ${multaPctStr}%), contra ${formatBrlFromCents(totalRescisaoCents)} no Saque-Rescisão; ficam retidos ${formatBrlFromCents(saldoRetidoCents)} do saldo (diferença imediata de ${formatBrlFromCents(diferencaImediataCents)}).`,
    );
  } else {
    alerts.push(
      `Em ${cenario}, nenhuma das duas modalidades libera o saldo na demissão; porém, quem opta pelo Saque-Aniversário mantém o saque anual de ${formatBrlFromCents(valorSaqueAnualCents)} na janela de aniversário.`,
    );
  }

  if (retornoBloqueado) {
    alerts.push(
      "Retorno ao Saque-Rescisão bloqueado: enquanto houver contrato ativo ou saldo bloqueado por empréstimo de antecipação do Saque-Aniversário, a alteração para Saque-Rescisão não é concluída (Lei nº 8.036/1990, art. 20-C, § 3º).",
    );
  } else if (simularRetorno || modalidade === "saque_aniversario") {
    alerts.push(
      `Carência de retorno ao Saque-Rescisão: solicitando em ${refDate}, a volta só passa a produzir efeitos em ${dataEfetivacaoRetorno} (1º dia do ${carenciaRetornoMes}º mês subsequente).`,
    );
  }

  if (modalidade === "saque_aniversario") {
    if (!elegivelAntecipacao) {
      const faltam = Math.max(0, antCarenciaDias - diasAdesao);
      alerts.push(
        `Carência CCFGTS nº 1.130/2025: faltam ${faltam} dias para completar os ${antCarenciaDias} dias mínimos desde a adesão para contratar antecipação bancária.`,
      );
    } else {
      alerts.push(
        `Regras da antecipação bancária na data (${refDate}): até ${maxParcelasVigente} parcelas anuais, limitadas de ${formatBrlFromCents(toCents(fg.antecipacao_valor_min_parcela))} a ${formatBrlFromCents(toCents(fg.antecipacao_valor_max_parcela))} por parcela (cai para ${fg.antecipacao_max_parcelas_pos_transicao} parcelas a partir de 01/04/2027).`,
      );
    }
  }

  if (bloqueioCents > 0n) {
    alerts.push(
      `Saldo bloqueado por antecipação: ${formatBrlFromCents(bloqueioCents)} (saldo livre restante: ${formatBrlFromCents(saldoLivreCents)}). O valor anual calculado pela tabela incide sobre o saldo total, mas a parcela cedida fica vinculada à instituição financeira.`,
    );
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    saldo_fgts_total: fromCents(saldoCents),
    saldo_livre_sem_bloqueio_antecipacao: fromCents(saldoLivreCents),
    valor_bloqueado_antecipacao: fromCents(bloqueioCents),
    faixa_indice: faixaIdx,
    faixa_descricao: faixaDesc,
    aliquota_faixa_pct: faixaSel.aliquota_pct,
    parcela_adicional_faixa: faixaSel.parcela_adicional,
    valor_saque_aniversario_anual: fromCents(valorSaqueAnualCents),
    mes_aniversario: mesAniversario,
    mes_aniversario_nome: mesInicioNome,
    mes_fim_janela: mesFim,
    mes_fim_janela_nome: mesFimNome,
    janela_saque_descricao: janelaDesc,
    em_janela_saque_na_data_referencia: emJanelaRef,
    modalidade_atual: modalidade,
    cenario_demissao: cenario,
    multa_rescisoria_pct: multaPctStr,
    valor_multa_rescisoria: fromCents(valorMultaCents),
    total_no_saque_rescisao: fromCents(totalRescisaoCents),
    total_no_saque_aniversario: fromCents(totalAniversarioCents),
    saldo_retido_na_demissao: fromCents(saldoRetidoCents),
    diferenca_imediata_demissao: fromCents(diferencaImediataCents),
    data_efetivacao_retorno_rescisao: dataEfetivacaoRetorno,
    carencia_retorno_mes_efetivacao: carenciaRetornoMes,
    retorno_bloqueado_por_antecipacao: retornoBloqueado,
    elegivel_antecipacao_na_data: elegivelAntecipacao,
    antecipacao_carencia_dias: antCarenciaDias,
    antecipacao_valor_min_parcela: fg.antecipacao_valor_min_parcela,
    antecipacao_valor_max_parcela: fg.antecipacao_valor_max_parcela,
    antecipacao_max_parcelas_vigente: maxParcelasVigente,
    antecipacao_max_parcelas_pos_transicao: Number(fg.antecipacao_max_parcelas_pos_transicao),
    nota_mp_1331_2025: notaMp1331,
    alerts,
    proximos_passos: [
      "Conferir no app FGTS (Caixa) sua modalidade atual, extrato de contas vinculadas e eventuais bloqueios de antecipação.",
      `Se desejar voltar ao Saque-Rescisão sem operação ativa, registrar o pedido no app FGTS — a contagem de ${carenciaRetornoMes} meses inicia no mês do pedido.`,
      "Acompanhar a janela anual de saque no app FGTS e manter conta bancária cadastrada para crédito automático.",
    ],
    audit_trail: [
      `Versão normativa: ${params.meta.version} (data ref. ${refDate}); saldo total=${formatBrlFromCents(saldoCents)}, bloqueado=${formatBrlFromCents(bloqueioCents)}.`,
      `Tabela Lei 8.036/1990 Anexo: ${faixaDesc} -> ${faixaSel.aliquota_pct}% + ${formatBrlFromCents(adicionalCents)} = ${formatBrlFromCents(valorSaqueAnualCents)}.`,
      `Janela aniversário mês ${mesAniversario} (${mesInicioNome}): até mês ${mesFim} (${mesFimNome}); na data de ref.: ${emJanelaRef ? "aberta" : "fechada"}.`,
      `Comparativo ${cenario}: Rescisão=${formatBrlFromCents(totalRescisaoCents)} vs. Aniversário=${formatBrlFromCents(totalAniversarioCents)}; diferença imediata=${formatBrlFromCents(diferencaImediataCents)}; retorno em ${dataEfetivacaoRetorno}.`,
    ],
    legal_basis: fg.legal_basis,
  };
}

function resolveRefDateStr(rawInput, referenceDate) {
  if (referenceDate && String(referenceDate).trim()) {
    return String(referenceDate).trim();
  }
  if (rawInput && rawInput.reference_date && String(rawInput.reference_date).trim()) {
    return String(rawInput.reference_date).trim();
  }
  return todayIsoLocal();
}

function parseIntRange(rawVal, fallback, minVal, maxVal, label) {
  const val = rawVal === undefined || rawVal === null || rawVal === "" ? fallback : Number(rawVal);
  if (!Number.isInteger(val) || val < minVal || val > maxVal) {
    throw new Error(`${label} deve ser inteiro entre ${minVal} e ${maxVal}.`);
  }
  return val;
}

function parseBoolDefault(rawObj, key, defaultVal) {
  if (!rawObj || rawObj[key] === undefined || rawObj[key] === null) {
    return defaultVal;
  }
  return Boolean(rawObj[key]);
}

export function evaluatePasseLivrePcd(bundle, rawInput = {}, referenceDate = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, resolveRefDateStr(rawInput, referenceDate));
  const pl = params.passe_livre_pcd;

  const possuiDeficienciaPcd = parseBoolDefault(rawInput, "possui_deficiencia_pcd", true);
  const registroReferenciaPcd = parseBoolDefault(rawInput, "registro_referencia_pcd", true);
  const cadunicoAtivo = parseBoolDefault(rawInput, "cadunico_ativo", true);
  const constaApiInss1Sm = parseBoolDefault(rawInput, "consta_api_renda_inss_ate_1sm", false);
  const rendaCents = toCents(rawInput?.renda_familiar_bruta_mensal ?? "0.00");
  if (rendaCents < 0n) {
    throw new Error("Renda familiar bruta mensal não pode ser negativa.");
  }
  const membros = parseIntRange(rawInput?.membros_familia, 1, 1, 30, "membros_familia");
  const modalViagem = rawInput?.modal_viagem || "rodoviario";
  if (!["rodoviario", "ferroviario", "aquaviario"].includes(modalViagem)) {
    throw new Error(`Modal inválido: '${modalViagem}'.`);
  }
  const precisaAcompanhante = parseBoolDefault(rawInput, "precisa_acompanhante", false);
  const atestadoCfm = parseBoolDefault(rawInput, "atestado_acompanhante_medico_cfm", false);
  const acompanhantesCadastrados = parseIntRange(
    rawInput?.acompanhantes_cadastrados,
    0,
    0,
    10,
    "acompanhantes_cadastrados",
  );
  const jaPossuiPasse = parseBoolDefault(rawInput, "ja_possui_passe_livre_ativo", false);

  const smCents = toCents(params.salario_minimo.valor);
  const maxSmFactorCents = toCents(pl.renda_per_capita_max_sm);
  const limitePerCapitaCents = divHalfUpBigInt(smCents * maxSmFactorCents, 100n);
  const rendaPerCapitaCents = divHalfUpBigInt(rendaCents, BigInt(membros));
  const atendeRenda = withinPerCapitaLimit(rendaCents, membros, limitePerCapitaCents);
  const comprovacaoRendaOk = cadunicoAtivo || constaApiInss1Sm;

  const motivos = [];
  const pendencias = [];
  const alerts = [];
  const proximosPassos = [];
  const auditTrail = [
    `Versão ${params.meta.version}: SM = ${formatBrlFromCents(smCents)}; teto per capita = ${formatBrlFromCents(limitePerCapitaCents)}.`,
    `Renda familiar ${formatBrlFromCents(rendaCents)} para ${membros} integrante(s) -> ${formatBrlFromCents(rendaPerCapitaCents)} per capita.`,
  ];

  if (!possuiDeficienciaPcd) {
    motivos.push("Benefício exclusivo para pessoas com deficiência (Lei nº 8.899/1994).");
  }
  if (!atendeRenda) {
    motivos.push(
      `Renda familiar per capita estimada (${formatBrlFromCents(rendaPerCapitaCents)}) supera o limite de 1 SM (${formatBrlFromCents(limitePerCapitaCents)}).`,
    );
  }
  if (precisaAcompanhante && acompanhantesCadastrados > Number(pl.max_acompanhantes_cadastrados)) {
    alerts.push(
      `O cadastro digital permite até ${pl.max_acompanhantes_cadastrados} acompanhantes pré-cadastrados, viajando no máximo ${pl.max_acompanhantes_por_viagem} por trecho.`,
    );
  }

  const acompanhanteOk = precisaAcompanhante && atestadoCfm;
  let status;
  let elegivel;

  if (motivos.length > 0) {
    status = "ineligible";
    elegivel = false;
    proximosPassos.push(
      "Verificar outros benefícios assistenciais ou previdenciários se houver queda futura na renda familiar per capita.",
    );
  } else if (jaPossuiPasse) {
    status = "already_receiving";
    elegivel = true;
    alerts.push(
      `Reservar bilhete gratuito no modal ${modalViagem} com antecedência mínima de ${pl.antecedencia_minima_reserva_horas} horas (mínimo de ${pl.vagas_gratuitas_min_por_veiculo} vagas por veículo/embarcação).`,
    );
    if (precisaAcompanhante && !atestadoCfm) {
      pendencias.push(
        "Necessidade de acompanhante requer atestado emitido por médico no CFM com autenticação gov.br.",
      );
    }
    proximosPassos.push(
      `Acessar o portal digital ${pl.portal_url} com login gov.br para emissão de voucher interestadual.`,
    );
  } else {
    if (!comprovacaoRendaOk) {
      pendencias.push(
        "Ativar/atualizar o CadÚnico no CRAS ou confirmar os dados de renda via API do INSS no pedido digital.",
      );
    }
    if (!registroReferenciaPcd) {
      pendencias.push(
        "Obter o Registro de Referência PcD ou inserir avaliação biopsicossocial/laudo médico no gov.br.",
      );
    }
    if (precisaAcompanhante && !atestadoCfm) {
      pendencias.push(
        "Providenciar atestado médico no CFM (login gov.br) comprovando necessidade de acompanhante em viagem.",
      );
    }

    if (!comprovacaoRendaOk) {
      status = "eligible_pending_cadunico";
    } else if (pendencias.length > 0) {
      status = "eligible_pending_documentation";
    } else {
      status = "eligible";
    }

    elegivel = true;
    alerts.push(
      `Prazo estimado de análise digital pelas Portarias Interministeriais nº 2 e nº 3/2026: até ${pl.prazo_analise_dias} dias.`,
    );
    alerts.push(
      `Direito mínimo de ${pl.vagas_gratuitas_min_por_veiculo} assentos gratuitos por veículo/viagem (${modalViagem}), com reserva até ${pl.antecedencia_minima_reserva_horas}h antes da partida.`,
    );
    proximosPassos.push(
      `Protocolar solicitação em ${pl.portal_url} com conta gov.br (nível prata ou ouro recomendado para integração automática).`,
    );
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    elegivel_beneficio: elegivel,
    renda_familiar_bruta_mensal: fromCents(rendaCents),
    membros_familia: membros,
    renda_per_capita_estimada: fromCents(rendaPerCapitaCents),
    limite_renda_per_capita: fromCents(limitePerCapitaCents),
    comprovacao_renda_via_cadunico_ou_inss: comprovacaoRendaOk,
    modal_viagem: modalViagem,
    vagas_gratuitas_min_por_veiculo: Number(pl.vagas_gratuitas_min_por_veiculo),
    antecedencia_minima_reserva_horas: Number(pl.antecedencia_minima_reserva_horas),
    acompanhante_direito_habilitado: acompanhanteOk,
    max_acompanhantes_cadastrados: Number(pl.max_acompanhantes_cadastrados),
    max_acompanhantes_por_viagem: Number(pl.max_acompanhantes_por_viagem),
    prazo_analise_dias: Number(pl.prazo_analise_dias),
    portal_solicitacao: pl.portal_url,
    motivos_inelegibilidade: motivos,
    pendencias,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: auditTrail,
    legal_basis: pl.legal_basis,
  };
}

export function evaluateIsencaoVeiculoPcd(bundle, rawInput = {}, referenceDate = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, resolveRefDateStr(rawInput, referenceDate));
  const iv = params.isencao_veiculo_pcd;

  const tipoDeficiencia = rawInput?.tipo_deficiencia || "fisica";
  if (
    ![
      "fisica",
      "visual_total",
      "visual_monocular",
      "auditiva",
      "intelectual_mental",
      "tea",
    ].includes(tipoDeficiencia)
  ) {
    throw new Error(`Tipo de deficiência inválido: '${tipoDeficiencia}'.`);
  }
  const grauLeveOuTea1 = parseBoolDefault(rawInput, "grau_leve_ou_tea_nivel_1", false);
  const tipoCondutor = rawInput?.tipo_condutor || "condutor";
  if (!["condutor", "nao_condutor"].includes(tipoCondutor)) {
    throw new Error(`Tipo de condutor inválido: '${tipoCondutor}'.`);
  }
  const possuiLaudo = parseBoolDefault(rawInput, "possui_laudo_medico_pcd", true);
  if (
    rawInput?.preco_publico_veiculo === undefined ||
    rawInput?.preco_publico_veiculo === null ||
    rawInput?.preco_publico_veiculo === ""
  ) {
    throw new Error("preco_publico_veiculo é obrigatório.");
  }
  const precoPublicoCents = toCents(rawInput.preco_publico_veiculo);
  if (precoPublicoCents <= 0n) {
    throw new Error("preco_publico_veiculo deve ser maior que zero.");
  }
  const custoAdaptacaoCents = toCents(rawInput?.custo_adaptacao_veicular ?? "0.00");
  if (custoAdaptacaoCents < 0n) {
    throw new Error("custo_adaptacao_veicular não pode ser negativo.");
  }
  const fabricacaoNacional = parseBoolDefault(rawInput, "fabricacao_nacional", true);
  const numeroPortas = parseIntRange(rawInput?.numero_portas, 4, 2, 6, "numero_portas");
  const financiamentoBancario = parseBoolDefault(rawInput, "financiamento_bancario", false);
  const potenciaCv = parseIntRange(rawInput?.potencia_cv, 110, 1, 1000, "potencia_cv");
  const jaUsouIof = parseBoolDefault(rawInput, "ja_utilizou_isencao_iof", false);
  const rawMesesUltima = rawInput?.meses_desde_ultima_aquisicao_com_isencao;
  const mesesUltima =
    rawMesesUltima === undefined || rawMesesUltima === null || rawMesesUltima === ""
      ? null
      : parseIntRange(rawMesesUltima, 0, 0, 600, "meses_desde_ultima_aquisicao_com_isencao");
  const perdaTotalOuFurto = parseBoolDefault(
    rawInput,
    "teve_perda_total_ou_furto_veiculo_anterior",
    false,
  );

  const precoConsideradoCents =
    precoPublicoCents > custoAdaptacaoCents ? precoPublicoCents - custoAdaptacaoCents : 0n;
  const tetoPrecoCents = toCents(iv.teto_preco_veiculo);
  const limiteParcelaFedCents = toCents(iv.limite_parcela_beneficio_federal);
  const tetoIsCents = toCents(iv.teto_imposto_seletivo);
  const intervaloAnos = Number(iv.intervalo_aquisicao_anos);
  const intervaloMeses = intervaloAnos * 12;

  const motivos = [];
  const pendencias = [];
  const alerts = [];
  const proximosPassos = [];
  const auditTrail = [
    `Regime federal vigente (${params.meta.version}): ${iv.regime_federal}.`,
    `Preço público ${formatBrlFromCents(precoPublicoCents)} - adaptação ${formatBrlFromCents(custoAdaptacaoCents)} = ${formatBrlFromCents(precoConsideradoCents)} (teto ${formatBrlFromCents(tetoPrecoCents)}).`,
  ];

  if (!fabricacaoNacional && Boolean(iv.exige_fabricacao_nacional)) {
    motivos.push(
      "A isenção federal de veículo PcD exige fabricação nacional (ou origem equiparada por acordo internacional reconhecido pela Receita Federal).",
    );
  }
  if (numeroPortas < Number(iv.min_portas_veiculo)) {
    motivos.push(
      `O automóvel precisa ter no mínimo ${iv.min_portas_veiculo} portas, incluindo o acesso ao porta-malas.`,
    );
  }
  if (precoConsideradoCents > tetoPrecoCents) {
    motivos.push(
      `Valor considerado do veículo (${formatBrlFromCents(precoConsideradoCents)}) supera o teto legal federal de ${formatBrlFromCents(tetoPrecoCents)}.`,
    );
  }
  if (mesesUltima !== null && mesesUltima < intervaloMeses && !perdaTotalOuFurto) {
    motivos.push(
      `Carência de ${intervaloAnos} anos (${intervaloMeses} meses) desde a última aquisição com isenção não cumprida, salvo perda total/furto/roubo.`,
    );
  }

  const reforma = iv.regime_federal === "reforma_tributaria_lc214";
  const tributoPrincipal = reforma
    ? "CBS e IBS (alíquota zero até R$ 100 mil) + Imposto Seletivo (zero até R$ 200 mil)"
    : "IPI (isenção integral até R$ 200 mil - Lei nº 8.989/1995)";

  let status;
  let elegivelFederal;
  let parcelaIsentaCents = 0n;
  let parcelaExcedenteCents = 0n;
  let elegivelIs = false;
  let elegivelIof = false;

  if (motivos.length > 0) {
    status = "ineligible";
    elegivelFederal = false;
    proximosPassos.push(
      `Ajustar modelo para veículo nacional >= 4 portas dentro do teto de ${formatBrlFromCents(tetoPrecoCents)} ou aguardar o prazo de ${intervaloAnos} anos.`,
    );
  } else {
    elegivelFederal = true;
    if (!possuiLaudo) {
      status = "eligible_pending_documentation";
      pendencias.push(
        "Providenciar laudo médico PcD conforme padrão da Receita Federal (SISEN) para protocolo do pedido.",
      );
    } else {
      status = "eligible";
    }

    parcelaIsentaCents =
      precoConsideradoCents <= limiteParcelaFedCents ? precoConsideradoCents : limiteParcelaFedCents;
    if (reforma && precoConsideradoCents > limiteParcelaFedCents) {
      parcelaExcedenteCents = precoConsideradoCents - limiteParcelaFedCents;
      alerts.push(
        `Na LC nº 214/2025 (redação LC nº 227/2026), a alíquota zero de CBS/IBS incide até ${formatBrlFromCents(limiteParcelaFedCents)}; a parcela excedente de ${formatBrlFromCents(parcelaExcedenteCents)} é tributada normalmente, mantendo Imposto Seletivo zerado até ${formatBrlFromCents(tetoIsCents)}.`,
      );
    }

    elegivelIs = reforma && precoConsideradoCents <= tetoIsCents;
    const iofMaxCv = Number(iv.iof_potencia_max_cv);
    elegivelIof =
      financiamentoBancario &&
      tipoDeficiencia === "fisica" &&
      potenciaCv <= iofMaxCv &&
      !jaUsouIof;

    if (financiamentoBancario && !elegivelIof) {
      if (tipoDeficiencia !== "fisica") {
        alerts.push(
          "Isenção de IOF (Lei nº 8.383/1991, art. 72, IV) aplica-se apenas a deficiência física; não abrange esta categoria.",
        );
      } else if (potenciaCv > iofMaxCv) {
        alerts.push(
          `Isenção de IOF não aplicada: potência de ${potenciaCv} cv excede o teto legal de ${iofMaxCv} cv.`,
        );
      } else if (jaUsouIof) {
        alerts.push(
          "Isenção de IOF não aplicada: benefício federal concedido apenas 1 vez na vida.",
        );
      }
    }

    if (grauLeveOuTea1 && Boolean(iv.inclui_deficiencia_leve_e_tea_nivel_1)) {
      alerts.push(
        "Deficiência de grau leve e TEA nível 1 contemplados na isenção federal conforme julgamento do STF nas ADIs nº 7.779 e nº 7.790.",
      );
    }
    if (!iv.exige_adaptacao_veicular) {
      alerts.push(
        "Não se exige adaptação veicular ou restrição na CNH para fruição da isenção federal (LC nº 227/2026 e jurisprudência do STJ).",
      );
    }
    alerts.push(
      `Carta de autorização federal tem validade de ${iv.validade_carta_autorizacao_dias} dias após emissão no SISEN.`,
    );
    proximosPassos.push(
      "Protocolar requerimento no sistema SISEN da Receita Federal com conta gov.br antes do faturamento do veículo na concessionária.",
    );
  }

  const icmsTotalCents = toCents(iv.icms_ref_teto_isencao_total);
  const icmsParcialCents = toCents(iv.icms_ref_teto_isencao_parcial);
  let icmsRef;
  if (precoConsideradoCents <= icmsTotalCents) {
    icmsRef = "isencao_total_ate_70k";
  } else if (precoConsideradoCents <= icmsParcialCents) {
    icmsRef = "isencao_parcial_ate_70k";
  } else {
    icmsRef = "fora_do_teto_nacional";
  }

  let avisoUf =
    `ICMS (Convênio ICMS nº 38/2012 prorrogado pelo nº 133/2026 até ${iv.icms_convenio_vigente_ate}: ` +
    `referência nacional até ${formatBrlFromCents(icmsTotalCents)} integral e ${formatBrlFromCents(icmsParcialCents)} parcial) ` +
    "e IPVA dependem da legislação de cada estado (UF). Verifique as regras da SEFAZ e DETRAN locais.";
  if (tipoDeficiencia === "auditiva" || tipoDeficiencia === "visual_monocular") {
    avisoUf += ` Atenção: a inclusão de '${tipoDeficiencia}' no ICMS e IPVA varia significativamente entre UFs.`;
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    regime_federal: iv.regime_federal,
    status,
    elegivel_tributo_federal: elegivelFederal,
    tributo_federal_principal: tributoPrincipal,
    preco_publico_veiculo: fromCents(precoPublicoCents),
    custo_adaptacao_veicular: fromCents(custoAdaptacaoCents),
    preco_veiculo_considerado: fromCents(precoConsideradoCents),
    teto_preco_veiculo: fromCents(tetoPrecoCents),
    limite_parcela_beneficio_federal: fromCents(limiteParcelaFedCents),
    parcela_base_beneficio_federal_isenta: fromCents(parcelaIsentaCents),
    parcela_excedente_tributada_cbs_ibs: fromCents(parcelaExcedenteCents),
    elegivel_isencao_imposto_seletivo: elegivelIs,
    elegivel_isencao_iof: elegivelIof,
    validade_carta_autorizacao_dias: Number(iv.validade_carta_autorizacao_dias),
    intervalo_aquisicao_anos: intervaloAnos,
    icms_referencia_enquadramento: icmsRef,
    icms_ref_teto_isencao_total: fromCents(icmsTotalCents),
    icms_ref_teto_isencao_parcial: fromCents(icmsParcialCents),
    icms_convenio_vigente_ate: iv.icms_convenio_vigente_ate,
    aviso_estadual_icms_ipva: avisoUf,
    motivos_inelegibilidade: motivos,
    pendencias,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: auditTrail,
    legal_basis: iv.legal_basis,
  };
}

export function evaluateCnhSocial(bundle, rawInput = {}, referenceDate = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, resolveRefDateStr(rawInput, referenceDate));
  const cs = params.cnh_social;

  if (rawInput?.idade === undefined || rawInput?.idade === null || rawInput?.idade === "") {
    throw new Error("idade é obrigatória.");
  }
  const idade = parseIntRange(rawInput.idade, 0, 0, 120, "idade");
  const sabeLerEscrever = parseBoolDefault(rawInput, "sabe_ler_e_escrever", true);
  const cadunicoAtivo = parseBoolDefault(rawInput, "cadunico_ativo", true);
  const rendaCents = toCents(rawInput?.renda_familiar_bruta_mensal ?? "0.00");
  if (rendaCents < 0n) {
    throw new Error("Renda familiar bruta mensal não pode ser negativa.");
  }
  const membros = parseIntRange(rawInput?.membros_familia, 1, 1, 30, "membros_familia");
  const modalidade = rawInput?.modalidade_pretendida || "primeira_habilitacao_a_b";
  if (!["primeira_habilitacao_a_b", "adicao_ou_mudanca_categoria"].includes(modalidade)) {
    throw new Error(`Modalidade CNH Social inválida: '${modalidade}'.`);
  }
  const possuiCpfRegular = parseBoolDefault(rawInput, "possui_cpf_regular", true);
  const aptoToxicologico = parseBoolDefault(rawInput, "apto_exame_toxicologico", true);
  const editalDetranAberto = parseBoolDefault(rawInput, "edital_detran_uf_aberto", false);

  const smCents = toCents(params.salario_minimo.valor);
  const limitePerCapitaCents = divHalfUpBigInt(
    smCents * toCents(cs.renda_per_capita_max_sm),
    100n,
  );
  const limiteFamiliarTotalCents = divHalfUpBigInt(
    smCents * toCents(cs.renda_familiar_total_max_sm),
    100n,
  );
  const rendaPerCapitaCents = divHalfUpBigInt(rendaCents, BigInt(membros));

  const atendePerCapita = withinPerCapitaLimit(rendaCents, membros, limitePerCapitaCents);
  const atendeFamiliarTotal = rendaCents <= limiteFamiliarTotalCents;
  const atendeRenda = atendePerCapita || atendeFamiliarTotal;

  const toxicologicoObrigatorio =
    Boolean(cs.exige_toxicologico_primeira_cnh_ab) && modalidade === "primeira_habilitacao_a_b";

  const avisoEstadual =
    "Critério federal atendido como piso nacional; contudo, a seleção de vagas, prazos e " +
    "critérios complementares de prioridade dependem de edital aberto pelo Detran de " +
    "cada UF (custeio com receitas de multas de trânsito - CTB art. 320).";

  const motivos = [];
  const pendencias = [];
  const alerts = [];
  const proximosPassos = [];
  const auditTrail = [
    `Versão ${params.meta.version}: piso CadÚnico até ${formatBrlFromCents(limitePerCapitaCents)} per capita ou ${formatBrlFromCents(limiteFamiliarTotalCents)} totais.`,
    `Renda informada: ${formatBrlFromCents(rendaCents)} para ${membros} integrante(s) -> ${formatBrlFromCents(rendaPerCapitaCents)} per capita.`,
  ];

  const idadeMin = Number(cs.idade_minima_anos);
  if (idade < idadeMin) {
    motivos.push(
      `Idade (${idade} anos) inferior à mínima legal de ${idadeMin} anos (CTB art. 140).`,
    );
  }
  if (Boolean(cs.exige_alfabetizacao) && !sabeLerEscrever) {
    motivos.push("CTB art. 140 exige saber ler e escrever para obter habilitação.");
  }
  if (!atendeRenda) {
    motivos.push(
      `Renda familiar (${formatBrlFromCents(rendaCents)}; per capita ${formatBrlFromCents(rendaPerCapitaCents)}) supera os limites federais do CadÚnico (${formatBrlFromCents(limitePerCapitaCents)} per capita ou ${formatBrlFromCents(limiteFamiliarTotalCents)} totais).`,
    );
  }
  if (toxicologicoObrigatorio && !aptoToxicologico) {
    motivos.push(
      "Exame toxicológico com resultado negativo é obrigatório para 1ª habilitação nas categorias A ou B (CTB art. 148-A, § 10, incluído pela Lei nº 15.153/2025).",
    );
  }

  let status;
  let elegivelFederal;

  if (motivos.length > 0) {
    status = "ineligible";
    elegivelFederal = false;
    proximosPassos.push(
      "Regularizar os requisitos do CTB ou verificar outras modalidades após atingir o enquadramento legal.",
    );
  } else {
    elegivelFederal = true;
    if (Boolean(cs.exige_cadunico_ativo) && !cadunicoAtivo) {
      pendencias.push("Manter ou ativar inscrição no CadÚnico junto ao CRAS.");
    }
    if (!possuiCpfRegular) {
      pendencias.push("Regularizar a situação cadastral do CPF na Receita Federal.");
    }
    if (Boolean(cs.execucao_estadual_depende_edital_detran) && !editalDetranAberto) {
      pendencias.push(
        "Aguardar publicação/abertura do edital estadual da CNH Social no Detran da sua UF para inscrição oficial.",
      );
    }

    if (Boolean(cs.exige_cadunico_ativo) && !cadunicoAtivo) {
      status = "eligible_pending_cadunico";
    } else if (pendencias.length > 0) {
      status = "eligible_pending_documentation";
    } else {
      status = "eligible";
    }

    if (toxicologicoObrigatorio) {
      alerts.push(
        "Para 1ª CNH categorias A ou B, a Lei nº 15.153/2025 passou a exigir exame toxicológico (CTB art. 148-A, § 10).",
      );
    }
    alerts.push(`Fonte legal de financiamento: ${cs.fonte_custeio}.`);
    proximosPassos.push(
      "Acompanhar o portal oficial do Detran do seu estado e verificar se o edital local prevê critérios extras de desempate.",
    );
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    elegivel_criterio_federal_base: elegivelFederal,
    depende_edital_detran_uf: Boolean(cs.execucao_estadual_depende_edital_detran),
    edital_detran_uf_aberto: editalDetranAberto,
    renda_familiar_bruta_mensal: fromCents(rendaCents),
    membros_familia: membros,
    renda_per_capita_estimada: fromCents(rendaPerCapitaCents),
    limite_per_capita_cadunico: fromCents(limitePerCapitaCents),
    limite_familiar_total_cadunico: fromCents(limiteFamiliarTotalCents),
    exame_toxicologico_obrigatorio: toxicologicoObrigatorio,
    fonte_custeio_federal: cs.fonte_custeio,
    aviso_execucao_estadual: avisoEstadual,
    motivos_inelegibilidade: motivos,
    pendencias,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: auditTrail,
    legal_basis: cs.legal_basis,
  };
}

export function evaluateSeguroDefeso(bundle, rawInput = {}, referenceDate = null) {
  assertZeroPii(rawInput);
  const { params, refDate } = loadParams(bundle, resolveRefDateStr(rawInput, referenceDate));
  const sd = params.seguro_defeso;

  const pescadorExclusivo = parseBoolDefault(rawInput, "pescador_artesanal_exclusivo", true);
  const rgpMeses = parseIntRange(
    rawInput?.rgp_ativo_homologado_meses,
    12,
    0,
    600,
    "rgp_ativo_homologado_meses",
  );
  const mesesVendaOuGps = parseIntRange(
    rawInput?.meses_comprovacao_venda_ou_gps_12m,
    6,
    0,
    12,
    "meses_comprovacao_venda_ou_gps_12m",
  );
  const cadunicoAtivo = parseBoolDefault(rawInput, "cadunico_ativo", true);
  const biometriaRegular = parseBoolDefault(rawInput, "biometria_regular", true);
  const reapRegular = parseBoolDefault(rawInput, "reap_regular", true);
  const municipioCoberto = parseBoolDefault(rawInput, "municipio_coberto_pelo_defeso", true);
  const calendarioUfConfirmado = parseBoolDefault(
    rawInput,
    "calendario_defeso_uf_confirmado",
    false,
  );
  const recebeOutroBeneficio = parseBoolDefault(rawInput, "recebe_outro_beneficio_continuado", false);
  const beneficioCumulavel = parseBoolDefault(
    rawInput,
    "beneficio_cumulavel_pensao_ou_acidente",
    false,
  );
  const possuiOutraRenda = parseBoolDefault(rawInput, "possui_outra_fonte_renda", false);
  const duracaoEstimada = parseIntRange(
    rawInput?.meses_duracao_defeso_estimada,
    4,
    1,
    12,
    "meses_duracao_defeso_estimada",
  );
  const rawDiasRel = rawInput?.dias_relativos_ao_inicio_defeso;
  const diasRelativos =
    rawDiasRel === undefined
      ? 0
      : rawDiasRel === null || rawDiasRel === ""
        ? null
        : parseIntRange(rawDiasRel, 0, -180, 365, "dias_relativos_ao_inicio_defeso");

  const smCents = toCents(params.salario_minimo.valor);
  const valorParcelaCents = divHalfUpBigInt(smCents * toCents(sd.valor_parcela_sm), 100n);
  const maxParcelas = Number(sd.max_parcelas_anuais);
  let parcelasEstimadas = Math.min(duracaoEstimada, maxParcelas);
  let valorTotalCents = valorParcelaCents * BigInt(parcelasEstimadas);

  const diasAntes = Number(sd.prazo_pedido_dias_antes_inicio);
  const diasApos = Number(sd.prazo_pedido_dias_apos_inicio);
  const dentroJanela =
    diasRelativos === null ? true : -diasAntes <= diasRelativos && diasRelativos <= diasApos;

  const avisoCalendario =
    "Os períodos exatos de defeso ou piracema dependem de portaria específica para a " +
    "espécie, estado (UF) e bacia hidrográfica. Confirme a vigência local antes de " +
    "protocolar o requerimento.";

  const motivos = [];
  const pendencias = [];
  const alerts = [];
  const proximosPassos = [];
  const auditTrail = [
    `Versão ${params.meta.version}: parcela = ${formatBrlFromCents(valorParcelaCents)} (1 SM), máximo anual de ${maxParcelas} parcelas (Lei nº 15.399/2026).`,
    `Gestão operacional federal atribuída ao ${sd.orgao_gestor} (Lei nº 15.265/2025).`,
  ];

  const rgpMin = Number(sd.meses_minimos_rgp_homologado);
  const vendasMin = Number(sd.meses_comprovacao_venda_ou_gps_min);
  const janelaApuracao = Number(sd.janela_apuracao_meses);

  if (!pescadorExclusivo) {
    motivos.push(
      "O Seguro-Defeso exige dedicação exclusiva à pesca artesanal, sem vínculo empregatício contínuo.",
    );
  }
  if (possuiOutraRenda) {
    motivos.push("Benefício vedado a quem possui outra fonte de renda diversa da pesca artesanal.");
  }
  if (recebeOutroBeneficio && !beneficioCumulavel) {
    motivos.push(
      "Não cumulável com outro benefício previdenciário ou assistencial continuado, exceto pensão por morte ou auxílio-acidente.",
    );
  }
  if (rgpMeses < rgpMin) {
    motivos.push(
      `RGP ativo e homologado há ${rgpMeses} mês(es), abaixo do mínimo legal de ${rgpMin} meses.`,
    );
  }
  if (mesesVendaOuGps < vendasMin) {
    motivos.push(
      `Comprovação de venda de pescado ou GPS em ${mesesVendaOuGps} mês(es), abaixo do mínimo de ${vendasMin} meses nos últimos ${janelaApuracao} meses.`,
    );
  }
  if (!municipioCoberto) {
    motivos.push(
      "O município de residência/atuação precisa constar da portaria de defeso da respectiva área pesqueira.",
    );
  }
  if (!dentroJanela) {
    motivos.push(
      `Requerimento fora da janela legal: de ${diasAntes} dias antes até ${diasApos} dias após o início do defeso.`,
    );
  }

  let status;
  let elegivelFederal;

  if (motivos.length > 0) {
    status = "ineligible";
    elegivelFederal = false;
    parcelasEstimadas = 0;
    valorTotalCents = 0n;
    proximosPassos.push(
      "Regularizar o RGP, os recolhimentos previdenciários (GPS/venda de pescado) ou verificar a janela oficial do defeso.",
    );
  } else {
    elegivelFederal = true;
    if (Boolean(sd.exige_cadunico_ativo_sem_teto_renda) && !cadunicoAtivo) {
      pendencias.push(
        "Ativar inscrição no CadÚnico no CRAS (exigida pela Lei nº 15.399/2026, sem teto de renda para pescador artesanal).",
      );
    }
    if (Boolean(sd.exige_biometria) && !biometriaRegular) {
      pendencias.push("Regularizar validação biométrica para desbloqueio do benefício.");
    }
    if (Boolean(sd.exige_reap) && !reapRegular) {
      pendencias.push(
        "Entregar ou regularizar o Relatório de Exercício da Atividade Pesqueira (REAP).",
      );
    }
    if (!calendarioUfConfirmado) {
      pendencias.push(
        "Confirmar a portaria vigente de defeso/piracema na sua UF, espécie e bacia hidrográfica.",
      );
    }

    if (Boolean(sd.exige_cadunico_ativo_sem_teto_renda) && !cadunicoAtivo) {
      status = "eligible_pending_cadunico";
    } else if (pendencias.length > 0) {
      status = "eligible_pending_documentation";
    } else {
      status = "eligible";
    }

    if (duracaoEstimada > maxParcelas) {
      alerts.push(
        `Duração informada de ${duracaoEstimada} meses supera o teto anual de ${maxParcelas} parcelas instituído pela Lei nº 15.399/2026.`,
      );
    }
    alerts.push(
      `Conforme Lei nº 15.265/2025 (art. 37), a operacionalização do Seguro-Defeso compete ao ${sd.orgao_gestor}.`,
    );
    alerts.push(
      "A exigência de CadÚnico pela Lei nº 15.399/2026 é cadastral e não impõe limite máximo de renda familiar.",
    );
    proximosPassos.push(
      `Solicitar via ${sd.orgao_gestor} entre ${diasAntes} dias antes e ${diasApos} dias após o início do defeso local.`,
    );
  }

  return {
    parameter_version: params.meta.version,
    provisional: Boolean(params.meta.provisional),
    reference_date: refDate,
    status,
    elegivel_criterio_federal_base: elegivelFederal,
    calendario_defeso_uf_confirmado: calendarioUfConfirmado,
    valor_parcela_mensal: fromCents(valorParcelaCents),
    parcelas_estimadas: parcelasEstimadas,
    max_parcelas_anuais: maxParcelas,
    valor_total_estimado: fromCents(valorTotalCents),
    dentro_janela_requerimento: dentroJanela,
    orgao_gestor: sd.orgao_gestor,
    aviso_calendario_regional: avisoCalendario,
    motivos_inelegibilidade: motivos,
    pendencias,
    alerts,
    proximos_passos: proximosPassos,
    audit_trail: auditTrail,
    legal_basis: sd.legal_basis,
  };
}

// ---------------------------------------------------------------------------
// Juizados Especiais Cíveis (Lei nº 9.099/1995)
// ---------------------------------------------------------------------------

export function evaluateJecRouting(valorCausaRaw, salarioMinimoRaw, jecParams) {
  const smCents = toCents(salarioMinimoRaw);
  const limiteSemCents = smCents * BigInt(jecParams.limite_sem_advogado_sm);
  const limiteComCents = smCents * BigInt(jecParams.limite_com_advogado_sm);
  const refCents =
    valorCausaRaw !== null && valorCausaRaw !== undefined ? toCents(valorCausaRaw) : null;

  let via;
  let resumo;
  if (refCents === null || refCents <= 0n) {
    via = "valor_nao_informado";
    resumo =
      `Sem valor econômico informado: causas de até ${formatBrlFromCents(limiteSemCents)} ` +
      `(20 SM) tramitam no JEC sem advogado; até ${formatBrlFromCents(limiteComCents)} (40 SM) ` +
      "no JEC com advogado/Defensoria Pública.";
  } else if (refCents <= limiteSemCents) {
    via = "jec_sem_advogado";
    resumo =
      `Valor de referência (${formatBrlFromCents(refCents)}) dentro da alçada de até 20 SM ` +
      `(${formatBrlFromCents(limiteSemCents)}): cabe ação gratuita no Juizado Especial Cível sem ` +
      "advogado em 1º grau (ou via Defensoria Pública).";
  } else if (refCents <= limiteComCents) {
    via = "jec_com_advogado";
    resumo =
      `Valor de referência (${formatBrlFromCents(refCents)}) entre 20 SM e 40 SM ` +
      `(${formatBrlFromCents(limiteComCents)}): cabe Juizado Especial Cível com assistência ` +
      "obrigatória de advogado ou Defensoria Pública.";
  } else {
    via = "justica_comum";
    resumo =
      `Valor de referência (${formatBrlFromCents(refCents)}) supera 40 SM ` +
      `(${formatBrlFromCents(limiteComCents)}): exige Justiça Comum com advogado ou ` +
      "Defensoria Pública (salvo renúncia expressa ao excedente no JEC).";
  }

  return {
    valor_causa_referencia: refCents === null ? null : fromCents(refCents),
    salario_minimo_referencia: fromCents(smCents),
    limite_jec_sem_advogado: fromCents(limiteSemCents),
    limite_jec_com_advogado: fromCents(limiteComCents),
    via_recomendada: via,
    resumo,
  };
}
