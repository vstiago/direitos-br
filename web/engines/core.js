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

export function divHalfUpBigInt(numerator, denominator) {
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

export function compareDecimal(rawA, rawB) {
  const a = parseDecimalParts(rawA);
  const b = parseDecimalParts(rawB);
  const maxScale = Math.max(a.scale, b.scale);
  const va = a.intVal * 10n ** BigInt(maxScale - a.scale);
  const vb = b.intVal * 10n ** BigInt(maxScale - b.scale);
  if (va < vb) return -1;
  if (va > vb) return 1;
  return 0;
}

export function mulDecimalHalfUp(cents, factorRaw) {
  const factor = parseDecimalParts(factorRaw);
  const denom = 10n ** BigInt(factor.scale);
  return divHalfUpBigInt(cents * factor.intVal, denom);
}

export function perCapitaCents(totalCents, memberCount) {
  if (memberCount <= 0) {
    throw new Error("Número de membros deve ser positivo.");
  }
  return divHalfUpBigInt(totalCents, BigInt(memberCount));
}

export function withinPerCapitaLimit(totalCents, memberCount, limitCents) {
  if (memberCount <= 0) {
    return false;
  }
  return totalCents <= limitCents * BigInt(memberCount);
}

export function todayIsoLocal() {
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

export const SCALE18 = 10n ** 18n;

export function powScaled18(baseScaled, exp) {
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

export function percentFromCents(partCents, totalCents) {
  if (totalCents <= 0n) {
    return "0.00";
  }
  return fromCents(divHalfUpBigInt(partCents * 10_000n, totalCents));
}

export function toIntInRange(raw, fallback, min, max, label) {
  const val = raw === undefined || raw === null || String(raw).trim() === "" ? fallback : Number(raw);
  if (!Number.isInteger(val) || val < min || val > max) {
    throw new Error(`${label} deve ficar entre ${min} e ${max}.`);
  }
  return val;
}

export function parsePositiveCentsRequired(raw, label) {
  if (raw === undefined || raw === null || String(raw).trim() === "") {
    throw new Error(`${label} deve ser maior que zero.`);
  }
  const cents = toCents(raw);
  if (cents <= 0n) {
    throw new Error(`${label} deve ser maior que zero.`);
  }
  return cents;
}

export function parseNonNegativeCents(raw, fallback, label) {
  const cents = toCents(raw ?? fallback);
  if (cents < 0n) {
    throw new Error(`${label} não pode ser negativo.`);
  }
  return cents;
}

export function resolveRefDateStr(rawInput, referenceDate) {
  if (referenceDate && String(referenceDate).trim()) {
    return String(referenceDate).trim();
  }
  if (rawInput && rawInput.reference_date && String(rawInput.reference_date).trim()) {
    return String(rawInput.reference_date).trim();
  }
  return todayIsoLocal();
}

export function parseIntRange(rawVal, fallback, minVal, maxVal, label) {
  const val = rawVal === undefined || rawVal === null || rawVal === "" ? fallback : Number(rawVal);
  if (!Number.isInteger(val) || val < minVal || val > maxVal) {
    throw new Error(`${label} deve ser inteiro entre ${minVal} e ${maxVal}.`);
  }
  return val;
}

export function parseBoolDefault(rawObj, key, defaultVal) {
  if (!rawObj || rawObj[key] === undefined || rawObj[key] === null) {
    return defaultVal;
  }
  return Boolean(rawObj[key]);
}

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
