/**
 * Serialização Zero-PII de configuração de calculadora em URL fragment (`#...&s=...`).
 * Nunca utiliza query string (`?`) para que nenhum parâmetro chegue a servidores HTTP.
 */

export const MAX_SHARE_PAYLOAD_CHARS = 4096;

export const PII_FIELD_DENYLIST_RE =
  /^(cpf|nis|pis|pasep|nit|cnpj|nome|name|endereco|address|rg|telefone|email|localizador|pnr|localizador_pnr|codigo_reserva|unidade_consumidora|numero_uc|numero_carteirinha|cartao_sus|numero_cns|prontuario|numero_lme|numero_receita|cid|cid10|cid11|placa)$/i;

export const ALLOWED_MEMBER_KEYS = new Set([
  "idade",
  "idade_meses",
  "renda_mensal",
  "gestante",
  "nutriz",
  "pcd",
  "estudante_ensino_medio_publico",
  "modalidade_ensino_medio",
  "ano_ensino_medio",
  "pessoa_que_menstrua",
]);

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

function sanitizeFieldValue(val) {
  if (typeof val === "boolean") return val;
  if (typeof val === "number") {
    return Number.isFinite(val) ? String(val) : null;
  }
  if (typeof val === "string") {
    if (val.length > 64) return null;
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
      if (typeof val === "boolean" || typeof val === "number" || val === null) {
        entry[key] = val;
      } else if (typeof val === "string" && val.length <= 32) {
        entry[key] = val;
      }
    }
    cleaned.push(entry);
  }
  return cleaned;
}

export function encodeShareFragment({
  tabHash,
  refDate = null,
  fields = {},
  members = null,
  allowedFieldIds = null,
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
    if (safeVal !== null) {
      safeFields[key] = safeVal;
    }
  }

  const payload = {
    v: 1,
    d: refDate && /^\d{4}-\d{2}-\d{2}$/.test(String(refDate)) ? String(refDate) : undefined,
    f: safeFields,
  };
  if (Array.isArray(members) && members.length > 0) {
    payload.m = sanitizeMembers(members);
  }

  const encoded = toBase64Url(JSON.stringify(payload));
  if (encoded.length > MAX_SHARE_PAYLOAD_CHARS) {
    throw new Error("Configuração muito longa para link compartilhável.");
  }
  return `#${cleanTab}&s=${encoded}`;
}

export function parseShareFragment(rawHash, { allowedFieldIdsByTab = null } = {}) {
  const trimmed = String(rawHash ?? "").replace(/^#/, "").trim();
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

  if (!parsed || typeof parsed !== "object" || parsed.v !== 1) {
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
  const members = Array.isArray(parsed.m) ? sanitizeMembers(parsed.m) : null;

  return {
    ok: true,
    tabHash,
    refDate,
    fields: safeFields,
    members,
  };
}
