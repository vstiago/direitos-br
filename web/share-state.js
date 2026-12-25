// @ts-check
/**
 * Serialização sem dados pessoais de configuração de calculadora em URL fragment (`#...&s=...`).
 * Nunca utiliza query string (`?`) para que nenhum parâmetro chegue a servidores HTTP.
 */

import {
  PII_FIELD_DENYLIST_RE,
  containsPiiValue as coreContainsPiiValue,
} from "./vendor/ecobr/pii-guard.js";
import {
  MAX_SHARE_PAYLOAD_CHARS,
  base64UrlDecodeUtf8,
  base64UrlEncodeUtf8,
} from "./vendor/ecobr/share-state-core.js";

/** @typedef {string | number | boolean | null} MemberValue */
/** @typedef {Record<string, MemberValue>} MemberRecord */
/** @typedef {keyof typeof DEFAULT_MEMBER_VALUES} MemberKey */

/**
 * @typedef {object} SharePayloadV2
 * @property {number} v
 * @property {string} [d]
 * @property {Record<string, string | boolean>} [f]
 * @property {Array<Record<string, MemberValue>>} [m]
 */

/**
 * @typedef {object} EncodeShareFragmentInput
 * @property {string} tabHash
 * @property {string | null} [refDate]
 * @property {Record<string, unknown>} [fields]
 * @property {readonly MemberRecord[] | null} [members]
 * @property {Iterable<string> | null} [allowedFieldIds]
 * @property {Map<string, unknown> | Record<string, unknown> | null} [defaultFields]
 */

/**
 * @typedef {object} ParseShareFragmentOptions
 * @property {Record<string, Iterable<string>> | null} [allowedFieldIdsByTab]
 */

/**
 * @typedef {{ ok: true, version: number, tabHash: string, refDate: string | null, fields: Record<string, string | boolean>, members: MemberRecord[] | null } | { ok: false, error: string }} ParseShareFragmentResult
 */

export { MAX_SHARE_PAYLOAD_CHARS, PII_FIELD_DENYLIST_RE };

export const DEFAULT_MEMBER_VALUES = Object.freeze({
  idade: 30,
  idade_meses: /** @type {number | null} */ (null),
  renda_mensal: "0.00",
  renda_aprendiz_ou_estagio: "0.00",
  pcd: false,
  gestante: false,
  nutriz: false,
  recebe_bpc: false,
  recebe_aposentadoria_ate_1sm: false,
  recebe_auxilio_inclusao: false,
  estudante_ensino_medio_publico: false,
  modalidade_ensino_medio: "nenhuma",
  ano_ensino_medio: /** @type {number | null} */ (null),
  frequencia_escolar_adequada: true,
  doador_medula_ossea: false,
  pessoa_que_menstrua: false,
  usa_aparelho_medico_eletrico: false,
  proposta_emprego_formal_salario: /** @type {string | null} */ (null),
  cpf_regular: true,
});

/** @type {Readonly<Record<MemberKey, string>>} */
export const MEMBER_SHORT_KEYS = Object.freeze({
  idade: "i",
  idade_meses: "im",
  renda_mensal: "r",
  renda_aprendiz_ou_estagio: "ra",
  pcd: "p",
  gestante: "g",
  nutriz: "n",
  recebe_bpc: "b",
  recebe_aposentadoria_ate_1sm: "ap",
  recebe_auxilio_inclusao: "ai",
  estudante_ensino_medio_publico: "e",
  modalidade_ensino_medio: "em",
  ano_ensino_medio: "ea",
  frequencia_escolar_adequada: "fe",
  doador_medula_ossea: "dm",
  pessoa_que_menstrua: "pm",
  usa_aparelho_medico_eletrico: "am",
  proposta_emprego_formal_salario: "ps",
  cpf_regular: "cr",
});

/** @type {Readonly<Record<MemberKey, string>>} */
const MEMBER_FIELD_TYPES = Object.freeze({
  idade: "int",
  idade_meses: "int_nullable",
  renda_mensal: "money",
  renda_aprendiz_ou_estagio: "money",
  pcd: "bool",
  gestante: "bool",
  nutriz: "bool",
  recebe_bpc: "bool",
  recebe_aposentadoria_ate_1sm: "bool",
  recebe_auxilio_inclusao: "bool",
  estudante_ensino_medio_publico: "bool",
  modalidade_ensino_medio: "enum",
  ano_ensino_medio: "int_nullable",
  frequencia_escolar_adequada: "bool",
  doador_medula_ossea: "bool",
  pessoa_que_menstrua: "bool",
  usa_aparelho_medico_eletrico: "bool",
  proposta_emprego_formal_salario: "money_nullable",
  cpf_regular: "bool",
});

export const ALLOWED_MEMBER_KEYS = new Set(Object.keys(DEFAULT_MEMBER_VALUES));

/** @type {Readonly<Record<string, MemberKey>>} */
const SHORT_TO_MEMBER_KEY = Object.freeze(
  Object.fromEntries(
    Object.entries(MEMBER_SHORT_KEYS).map(([fullKey, shortKey]) => [
      shortKey,
      /** @type {MemberKey} */ (fullKey),
    ]),
  ),
);

/**
 * @param {MemberKey} fullKey
 * @param {unknown} rawVal
 * @returns {MemberValue}
 */
function normalizeMemberField(fullKey, rawVal) {
  const def = /** @type {MemberValue} */ (DEFAULT_MEMBER_VALUES[fullKey]);
  if (rawVal === undefined) {
    return def;
  }
  const kind = MEMBER_FIELD_TYPES[fullKey];
  if (kind === "int") {
    if (rawVal === "" || rawVal === null) return 0;
    const n = Number(rawVal);
    if (!Number.isFinite(n)) return def;
    const t = Math.trunc(n);
    return containsPiiValue(String(t)) ? def : t;
  }
  if (kind === "int_nullable") {
    if (rawVal === "" || rawVal === null) return null;
    const n = Number(rawVal);
    if (!Number.isFinite(n)) return null;
    const t = Math.trunc(n);
    return containsPiiValue(String(t)) ? null : t;
  }
  if (kind === "money") {
    if (rawVal === null) return "0.00";
    const str =
      typeof rawVal === "number" && Number.isFinite(rawVal)
        ? String(rawVal)
        : String(rawVal).trim();
    if (!str || /^0+(?:[.,]0+)?$/.test(str) || str.length > 32 || containsPiiValue(str)) {
      return "0.00";
    }
    return str;
  }
  if (kind === "money_nullable") {
    if (rawVal === null) return null;
    const str =
      typeof rawVal === "number" && Number.isFinite(rawVal)
        ? String(rawVal)
        : String(rawVal).trim();
    if (!str || str.length > 32 || containsPiiValue(str)) {
      return null;
    }
    return str;
  }
  if (kind === "enum") {
    if (rawVal === null) return "nenhuma";
    const str = String(rawVal).trim();
    if (!str || str.length > 32 || containsPiiValue(str)) {
      return "nenhuma";
    }
    return str;
  }
  if (kind === "bool") {
    if (rawVal === true || rawVal === 1) return true;
    if (rawVal === false || rawVal === 0) return false;
    return def;
  }
  return def;
}

/**
 * @param {unknown} text
 * @returns {boolean}
 */
function containsPiiValue(text) {
  return Boolean(coreContainsPiiValue(text ?? ""));
}

/**
 * @param {unknown} val
 * @returns {string | boolean | null}
 */
function sanitizeFieldValue(val) {
  if (typeof val === "boolean") return val;
  if (typeof val === "number") {
    if (!Number.isFinite(val)) return null;
    const str = String(val);
    return containsPiiValue(str) ? null : str;
  }
  if (typeof val === "string") {
    if (val.length > 64 || containsPiiValue(val)) return null;
    return val;
  }
  return null;
}

/**
 * @param {unknown} members
 * @returns {MemberRecord[]}
 */
export function sanitizeMembers(members) {
  if (!Array.isArray(members)) return [];
  /** @type {MemberRecord[]} */
  const cleaned = [];
  for (const member of members.slice(0, 20)) {
    if (!member || typeof member !== "object" || Array.isArray(member)) continue;
    const src = /** @type {Record<string, unknown>} */ (member);
    /** @type {MemberRecord} */
    const entry = {};
    for (const key of ALLOWED_MEMBER_KEYS) {
      if (!Object.prototype.hasOwnProperty.call(src, key)) continue;
      const val = src[key];
      if (val === undefined) continue;
      if (val === null) {
        entry[key] = null;
      } else if (typeof val === "boolean") {
        entry[key] = val;
      } else if (typeof val === "number") {
        if (Number.isFinite(val) && !containsPiiValue(String(val))) {
          entry[key] = val;
        }
      } else if (typeof val === "string" && val.length <= 32 && !containsPiiValue(val)) {
        entry[key] = val;
      }
    }
    cleaned.push(entry);
  }
  return cleaned;
}

/**
 * @param {unknown} members
 * @returns {Array<Record<string, MemberValue>>}
 */
export function encodeCompactMembers(members) {
  if (!Array.isArray(members)) return [];
  /** @type {Array<Record<string, MemberValue>>} */
  const compact = [];
  for (const member of members.slice(0, 20)) {
    if (!member || typeof member !== "object" || Array.isArray(member)) continue;
    const src = /** @type {Record<string, unknown>} */ (member);
    /** @type {Record<string, MemberValue>} */
    const entry = {};
    for (const [rawFullKey, shortKey] of Object.entries(MEMBER_SHORT_KEYS)) {
      const fullKey = /** @type {MemberKey} */ (rawFullKey);
      if (!Object.prototype.hasOwnProperty.call(src, fullKey)) continue;
      const normalized = normalizeMemberField(fullKey, src[fullKey]);
      if (normalized !== DEFAULT_MEMBER_VALUES[fullKey]) {
        entry[shortKey] =
          MEMBER_FIELD_TYPES[fullKey] === "bool" ? (normalized ? 1 : 0) : normalized;
      }
    }
    compact.push(entry);
  }
  return compact;
}

/**
 * @param {unknown} compactList
 * @returns {MemberRecord[]}
 */
export function decodeCompactMembers(compactList) {
  if (!Array.isArray(compactList)) return [];
  /** @type {MemberRecord[]} */
  const expanded = [];
  for (const rawEntry of compactList.slice(0, 20)) {
    if (!rawEntry || typeof rawEntry !== "object" || Array.isArray(rawEntry)) continue;
    const src = /** @type {Record<string, unknown>} */ (rawEntry);
    /** @type {MemberRecord} */
    const member = { ...DEFAULT_MEMBER_VALUES };
    for (const [shortKey, fullKey] of Object.entries(SHORT_TO_MEMBER_KEY)) {
      if (!Object.prototype.hasOwnProperty.call(src, shortKey)) continue;
      member[fullKey] = normalizeMemberField(fullKey, src[shortKey]);
    }
    expanded.push(member);
  }
  return expanded;
}

/**
 * @param {Map<string, unknown> | Record<string, unknown> | null | undefined} defaultFields
 * @param {string} key
 * @returns {{ hasDefault: boolean, value: unknown }}
 */
function getDefaultFieldValue(defaultFields, key) {
  if (!defaultFields) return { hasDefault: false, value: null };
  if (defaultFields instanceof Map) {
    if (!defaultFields.has(key)) return { hasDefault: false, value: null };
    const spec = defaultFields.get(key);
    const val =
      spec && typeof spec === "object" && "value" in spec
        ? /** @type {{ value: unknown }} */ (spec).value
        : spec;
    return { hasDefault: true, value: val };
  }
  if (typeof defaultFields === "object" && Object.prototype.hasOwnProperty.call(defaultFields, key)) {
    const spec = defaultFields[key];
    const val =
      spec && typeof spec === "object" && "value" in spec
        ? /** @type {{ value: unknown }} */ (spec).value
        : spec;
    return { hasDefault: true, value: val };
  }
  return { hasDefault: false, value: null };
}

/**
 * @param {EncodeShareFragmentInput} input
 * @returns {string}
 */
export function encodeShareFragment({
  tabHash,
  refDate = null,
  fields = {},
  members = null,
  allowedFieldIds = null,
  defaultFields = null,
}) {
  const cleanTab = String(tabHash || "")
    .replace(/^#/, "")
    .trim()
    .toLowerCase();
  if (!/^[a-z0-9-]+$/.test(cleanTab)) {
    throw new Error("Identificador de calculadora inválido para compartilhamento.");
  }

  const allowSet = allowedFieldIds ? new Set(allowedFieldIds) : null;
  /** @type {Record<string, string | boolean>} */
  const safeFields = {};
  for (const [key, rawVal] of Object.entries(fields || {})) {
    if (PII_FIELD_DENYLIST_RE.test(key)) continue;
    if (allowSet && !allowSet.has(key)) continue;
    const safeVal = sanitizeFieldValue(rawVal);
    if (safeVal === null) continue;
    const { hasDefault, value: defaultRawVal } = getDefaultFieldValue(defaultFields, key);
    if (hasDefault && safeVal === sanitizeFieldValue(defaultRawVal)) {
      continue;
    }
    safeFields[key] = safeVal;
  }

  /** @type {SharePayloadV2} */
  const payload = { v: 2 };
  if (refDate && /^\d{4}-\d{2}-\d{2}$/.test(String(refDate))) {
    payload.d = String(refDate);
  }
  if (Object.keys(safeFields).length > 0) {
    payload.f = safeFields;
  }
  if (Array.isArray(members) && members.length > 0) {
    payload.m = encodeCompactMembers(members);
  }

  const encoded = base64UrlEncodeUtf8(JSON.stringify(payload));
  if (encoded.length > MAX_SHARE_PAYLOAD_CHARS) {
    throw new Error("Configuração muito longa para link compartilhável.");
  }
  return `#${cleanTab}&s=${encoded}`;
}

/**
 * @param {string | null | undefined} rawHash
 * @param {ParseShareFragmentOptions} [options]
 * @returns {ParseShareFragmentResult | null}
 */
export function parseShareFragment(rawHash, { allowedFieldIdsByTab = null } = {}) {
  const trimmed = String(rawHash ?? "")
    .replace(/^#/, "")
    .trim();
  if (!trimmed) return null;

  const ampIdx = trimmed.indexOf("&s=");
  if (ampIdx === -1) {
    return null;
  }

  const tabHash = trimmed.slice(0, ampIdx).trim().toLowerCase();
  const encoded = trimmed.slice(ampIdx + 3).trim();

  if (!tabHash || !/^[a-z0-9-]+$/.test(tabHash)) {
    return { ok: false, error: "Link compartilhado inválido (aba desconhecida)." };
  }
  if (!encoded || encoded.length > MAX_SHARE_PAYLOAD_CHARS) {
    return { ok: false, error: "Parâmetro compartilhado inválido ou muito longo." };
  }

  /** @type {Record<string, unknown>} */
  let parsed;
  try {
    parsed = /** @type {Record<string, unknown>} */ (JSON.parse(base64UrlDecodeUtf8(encoded)));
  } catch {
    return { ok: false, error: "Não foi possível decodificar os dados do link compartilhado." };
  }

  if (!parsed || typeof parsed !== "object" || (parsed.v !== 1 && parsed.v !== 2)) {
    return { ok: false, error: "Versão de link compartilhado não suportada." };
  }

  const tabAllowlist =
    allowedFieldIdsByTab && allowedFieldIdsByTab[tabHash]
      ? new Set(allowedFieldIdsByTab[tabHash])
      : null;

  /** @type {Record<string, string | boolean>} */
  const safeFields = {};
  if (parsed.f && typeof parsed.f === "object" && !Array.isArray(parsed.f)) {
    for (const [key, rawVal] of Object.entries(parsed.f)) {
      if (PII_FIELD_DENYLIST_RE.test(key)) continue;
      if (tabAllowlist && !tabAllowlist.has(key)) continue;
      const safeVal = sanitizeFieldValue(rawVal);
      if (safeVal !== null) {
        safeFields[key] = safeVal;
      }
    }
  }

  const refDate =
    typeof parsed.d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(parsed.d) ? parsed.d : null;
  /** @type {MemberRecord[] | null} */
  let members = null;
  if (Array.isArray(parsed.m)) {
    members = parsed.v === 2 ? decodeCompactMembers(parsed.m) : sanitizeMembers(parsed.m);
  }

  return {
    ok: true,
    version: /** @type {number} */ (parsed.v),
    tabHash,
    refDate,
    fields: safeFields,
    members,
  };
}
