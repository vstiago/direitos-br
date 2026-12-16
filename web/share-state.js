/**
 * Serialização Zero-PII de configuração de calculadora em URL fragment (`#...&s=...`).
 * Nunca utiliza query string (`?`) para que nenhum parâmetro chegue a servidores HTTP.
 */

export const MAX_SHARE_PAYLOAD_CHARS = 4096;

export const PII_FIELD_DENYLIST_RE =
  /^(cpf|nis|pis|pasep|nit|cnpj|nome|name|endereco|address|logradouro|cep|rg|telefone|celular|phone|email|data_nascimento|birth_date|localizador|pnr|localizador_pnr|codigo_reserva|unidade_consumidora|numero_uc|numero_carteirinha|cartao_sus|cns|numero_cns|prontuario|numero_lme|numero_receita|cid|cid10|cid11|placa|chassi|renavam|numero_cnh|cnh|registro_cnh|ait|auto_infracao|numero_ait|bilhete_onibus|localizador_onibus|numero_cie|numero_ciptea|comprovante_doacao_numero|chave_pix|pix|conta_bancaria|numero_conta|agencia|numero_cartao|cartao_credito|cvv|codigo_barras|linha_digitavel|e2e_id|id_transacao|numero_bo|boletim_ocorrencia|senha|token|numero_recibo_irpf|recibo_irpf|titulo_eleitor|titulo_eleitoral|ctps|numero_vara|oab|numero_oab|numero_autos|processo_judicial|certidao_nascimento|certidao_casamento|nome_alimentando|nome_alimentante|nome_filho|nome_ex_conjuge|laudo_numero|chave_nfe|numero_nfe|matricula_imovel|inscricao_imobiliaria|iptu_numero|nome_locador|nome_locatario|nome_fiador|creci|numero_creci|esocial_codigo|codigo_acesso_esocial|numero_dae|nis_empregado)$/i;

export const DEFAULT_MEMBER_VALUES = Object.freeze({
  idade: 30,
  idade_meses: null,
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
  ano_ensino_medio: null,
  frequencia_escolar_adequada: true,
  doador_medula_ossea: false,
  pessoa_que_menstrua: false,
  usa_aparelho_medico_eletrico: false,
  proposta_emprego_formal_salario: null,
  cpf_regular: true,
});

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

const SHORT_TO_MEMBER_KEY = Object.freeze(
  Object.fromEntries(
    Object.entries(MEMBER_SHORT_KEYS).map(([fullKey, shortKey]) => [shortKey, fullKey]),
  ),
);

function normalizeMemberField(fullKey, rawVal) {
  const def = DEFAULT_MEMBER_VALUES[fullKey];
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

function toBase64Url(text) {
  const bytes = new TextEncoder().encode(text);
  let bin = "";
  for (const byte of bytes) {
    bin += String.fromCharCode(byte);
  }
  return btoa(bin).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/g, "");
}

function fromBase64Url(encoded) {
  const normalized = String(encoded || "")
    .replaceAll("-", "+")
    .replaceAll("_", "/");
  if (!/^[A-Za-z0-9+/]+$/.test(normalized)) {
    throw new Error("Codificação Base64URL inválida.");
  }
  const padLen = (4 - (normalized.length % 4)) % 4;
  const bin = atob(normalized + "=".repeat(padLen));
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) {
    bytes[i] = bin.charCodeAt(i);
  }
  return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
}

const PII_VALUE_PATTERNS = [
  /\b\d{3}\.\d{3}\.\d{3}-\d{2}\b/,
  /\b\d{2}\.\d{3}\.\d{3}\/\d{4}-\d{2}\b/,
  /(?<!\d)\d{11}(?!\d)/,
  /(?<!\d)\d{14}(?!\d)/,
  /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/,
  /(?<!\d)(?:\+55\s*)?\(?\d{2}\)?\s*9?\d{4}-\d{4}(?!\d)/,
  /\b\d{5}-\d{3}\b/,
  /\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/i,
];

function containsPiiValue(text) {
  return PII_VALUE_PATTERNS.some((re) => re.test(text));
}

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

export function sanitizeMembers(members) {
  if (!Array.isArray(members)) return [];
  const cleaned = [];
  for (const member of members.slice(0, 20)) {
    if (!member || typeof member !== "object" || Array.isArray(member)) continue;
    const entry = {};
    for (const key of ALLOWED_MEMBER_KEYS) {
      if (!Object.prototype.hasOwnProperty.call(member, key)) continue;
      const val = member[key];
      if (val === undefined) continue;
      if (typeof val === "boolean" || val === null) {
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

export function encodeCompactMembers(members) {
  if (!Array.isArray(members)) return [];
  const compact = [];
  for (const member of members.slice(0, 20)) {
    if (!member || typeof member !== "object" || Array.isArray(member)) continue;
    const entry = {};
    for (const [fullKey, shortKey] of Object.entries(MEMBER_SHORT_KEYS)) {
      if (!Object.prototype.hasOwnProperty.call(member, fullKey)) continue;
      const normalized = normalizeMemberField(fullKey, member[fullKey]);
      if (normalized !== DEFAULT_MEMBER_VALUES[fullKey]) {
        entry[shortKey] =
          MEMBER_FIELD_TYPES[fullKey] === "bool" ? (normalized ? 1 : 0) : normalized;
      }
    }
    compact.push(entry);
  }
  return compact;
}

export function decodeCompactMembers(compactList) {
  if (!Array.isArray(compactList)) return [];
  const expanded = [];
  for (const rawEntry of compactList.slice(0, 20)) {
    if (!rawEntry || typeof rawEntry !== "object" || Array.isArray(rawEntry)) continue;
    const member = { ...DEFAULT_MEMBER_VALUES };
    for (const [shortKey, fullKey] of Object.entries(SHORT_TO_MEMBER_KEY)) {
      if (!Object.prototype.hasOwnProperty.call(rawEntry, shortKey)) continue;
      member[fullKey] = normalizeMemberField(fullKey, rawEntry[shortKey]);
    }
    expanded.push(member);
  }
  return expanded;
}

function getDefaultFieldValue(defaultFields, key) {
  if (!defaultFields) return { hasDefault: false, value: null };
  if (defaultFields instanceof Map) {
    if (!defaultFields.has(key)) return { hasDefault: false, value: null };
    const spec = defaultFields.get(key);
    const val = spec && typeof spec === "object" && "value" in spec ? spec.value : spec;
    return { hasDefault: true, value: val };
  }
  if (typeof defaultFields === "object" && Object.prototype.hasOwnProperty.call(defaultFields, key)) {
    const spec = defaultFields[key];
    const val = spec && typeof spec === "object" && "value" in spec ? spec.value : spec;
    return { hasDefault: true, value: val };
  }
  return { hasDefault: false, value: null };
}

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

  const encoded = toBase64Url(JSON.stringify(payload));
  if (encoded.length > MAX_SHARE_PAYLOAD_CHARS) {
    throw new Error("Configuração muito longa para link compartilhável.");
  }
  return `#${cleanTab}&s=${encoded}`;
}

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

  let parsed;
  try {
    parsed = JSON.parse(fromBase64Url(encoded));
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
  let members = null;
  if (Array.isArray(parsed.m)) {
    members = parsed.v === 2 ? decodeCompactMembers(parsed.m) : sanitizeMembers(parsed.m);
  }

  return {
    ok: true,
    version: parsed.v,
    tabHash,
    refDate,
    fields: safeFields,
    members,
  };
}
