// @ts-check
/** Carregador lazy e verificado (SHA-256 + tamanho + gzip limitado) do catálogo BCB Crédito PF. */

import { APP_BASE_URL, appState } from "./state.js";

const SHA256_HEX_RE = /^[0-9a-f]{64}$/;
export const BCB_CATALOG_MAX_RAW_BYTES = 256 * 1024;
export const BCB_CATALOG_MAX_DECOMPRESSED_BYTES = 2 * 1024 * 1024;
export const BCB_CATALOG_CACHE_NAME = "direitos-br-bcb-v1";
/** @type {Promise<Record<string, unknown>> | null} */
let bcbCatalogPromise = null;

/** @param {unknown} rawManifest @returns {Record<string, unknown>} */
export function validateBcbManifest(rawManifest) {
  if (!rawManifest || typeof rawManifest !== "object" || Array.isArray(rawManifest)) {
    throw new Error("Manifest BCB inválido (esperado objeto JSON).");
  }
  const m = /** @type {Record<string, unknown>} */ (rawManifest);
  if (m.schema_version !== 1 || m.dataset !== "bcb-credito") {
    throw new Error("Manifest BCB com schema_version ou dataset incompatível.");
  }
  const archiveName = String(m.archive_filename ?? "");
  if (
    archiveName !== "bcb-credito.v1.json.gz" ||
    archiveName.includes("..") ||
    archiveName.includes("/") ||
    archiveName.includes("\\")
  ) {
    throw new Error(`archive_filename não permitido no manifest BCB: '${archiveName}'.`);
  }
  const archiveBytes = m.archive_bytes;
  const jsonBytes = m.json_bytes;
  const totalMod = m.total_modalidades;
  const totalRdr = m.total_instituicoes_rdr;
  if (
    typeof archiveBytes !== "number" ||
    !Number.isInteger(archiveBytes) ||
    archiveBytes <= 0 ||
    archiveBytes > BCB_CATALOG_MAX_RAW_BYTES
  ) {
    throw new Error("archive_bytes fora do limite seguro no manifest BCB.");
  }
  if (
    typeof jsonBytes !== "number" ||
    !Number.isInteger(jsonBytes) ||
    jsonBytes <= 0 ||
    jsonBytes > BCB_CATALOG_MAX_DECOMPRESSED_BYTES
  ) {
    throw new Error("json_bytes fora do limite seguro no manifest BCB.");
  }
  if (typeof totalMod !== "number" || !Number.isInteger(totalMod) || totalMod !== 10) {
    throw new Error("total_modalidades inválido no manifest BCB (esperado 10).");
  }
  if (typeof totalRdr !== "number" || !Number.isInteger(totalRdr) || totalRdr <= 0) {
    throw new Error("total_instituicoes_rdr inválido no manifest BCB.");
  }
  if (!SHA256_HEX_RE.test(String(m.archive_sha256 ?? ""))) {
    throw new Error("archive_sha256 inválido no manifest BCB.");
  }
  if (!SHA256_HEX_RE.test(String(m.json_sha256 ?? ""))) {
    throw new Error("json_sha256 inválido no manifest BCB.");
  }
  return m;
}

const REQUIRED_BCB_MODALIDADES = Object.freeze([
  "veiculos_pf",
  "outros_bens_pf",
  "pessoal_nao_consignado",
  "composicao_dividas",
  "consignado_inss",
  "consignado_publico",
  "consignado_privado",
  "cheque_especial",
  "cartao_rotativo",
  "cartao_parcelado",
]);

/**
 * @param {unknown} parsed
 * @param {Record<string, unknown>} manifest
 * @returns {Record<string, unknown>}
 */
export function validateBcbCatalogPayload(parsed, manifest) {
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error("Catálogo BCB inválido (esperado objeto JSON).");
  }
  const p = /** @type {Record<string, unknown>} */ (parsed);
  if (p.schema_version !== 1 || p.dataset !== "bcb-credito") {
    throw new Error("Payload BCB com schema_version ou dataset incompatível.");
  }
  if (p.scale_rate_bps !== 100 || p.scale_index_x100 !== 100) {
    throw new Error("Escalas numéricas inválidas no catálogo BCB.");
  }
  const sgs = /** @type {Record<string, unknown> | undefined} */ (p.sgs);
  const rdr = /** @type {Record<string, unknown> | undefined} */ (p.rdr);
  if (!sgs || typeof sgs !== "object" || !sgs.series || typeof sgs.series !== "object") {
    throw new Error("Bloco 'sgs.series' ausente ou inválido no catálogo BCB.");
  }
  if (Object.keys(sgs.series).length !== REQUIRED_BCB_MODALIDADES.length) {
    throw new Error("Bloco 'sgs.series' deve conter exatamente 10 modalidades PF.");
  }
  const seriesMap = /** @type {Record<string, unknown>} */ (sgs.series);
  for (const slug of REQUIRED_BCB_MODALIDADES) {
    if (!Object.hasOwn(seriesMap, slug)) {
      throw new Error(`Modalidade SGS obrigatória ausente no catálogo BCB: '${slug}'.`);
    }
  }
  if (!rdr || typeof rdr !== "object" || !Array.isArray(rdr.instituicoes)) {
    throw new Error("Bloco 'rdr.instituicoes' ausente ou inválido no catálogo BCB.");
  }
  if (rdr.instituicoes.length !== Number(manifest.total_instituicoes_rdr)) {
    throw new Error("Contagem de instituições RDR diverge do manifest BCB.");
  }
  // Nota (M-048): `archive_sha256` é verificado no navegador antes da descompressão gzip em
  // `fetchVerifyAndCacheJson`; `json_sha256` descomprimido é validado no store/sync Python.
  return p;
}

/**
 * @param {{ baseUrl?: string, fetchImpl?: typeof fetch, cacheName?: string }} [options]
 * @returns {Promise<Record<string, unknown>>}
 */
export async function loadBcbCatalog(options = {}) {
  const isDefault = !options.baseUrl && !options.fetchImpl && options.cacheName === undefined;
  if (isDefault && appState.bcbCatalog) {
    return appState.bcbCatalog;
  }
  if (isDefault && bcbCatalogPromise) {
    return bcbCatalogPromise;
  }
  const doLoad = async () => {
    const { fetchVerifyAndCacheJson, validateSafeDataBaseUrl } = await import(
      new URL("vendor/ecobr/catalog-loader.js", APP_BASE_URL).href
    );
    const rawBaseHref = options.baseUrl ?? new URL("data/bcb/", APP_BASE_URL).href;
    const normalizedBase = options.baseUrl
      ? validateSafeDataBaseUrl(rawBaseHref, { trailingSlash: true })
      : rawBaseHref.endsWith("/")
        ? rawBaseHref
        : `${rawBaseHref}/`;
    const fetchFn = options.fetchImpl ?? globalThis.fetch;
    if (typeof fetchFn !== "function") {
      throw new Error("Fetch indisponível para carregar catálogo BCB.");
    }
    const manifestResp = await fetchFn(`${normalizedBase}manifest.json`, { cache: "no-store" });
    if (!manifestResp.ok) {
      throw new Error(`Falha ao carregar manifest BCB (HTTP ${manifestResp.status}).`);
    }
    const manifest = validateBcbManifest(await manifestResp.json());
    const archiveUrl = `${normalizedBase}${String(manifest.archive_filename)}`;
    const manifestJsonBytes = /** @type {number} */ (manifest.json_bytes);
    const parsed = /** @type {Record<string, unknown>} */ (
      await fetchVerifyAndCacheJson(archiveUrl, {
        cacheName: options.cacheName !== undefined ? options.cacheName : BCB_CATALOG_CACHE_NAME,
        expectedSha256: String(manifest.archive_sha256),
        expectedSizeBytes: Number(manifest.archive_bytes),
        maxRawBytes: BCB_CATALOG_MAX_RAW_BYTES,
        maxDecompressedBytes: Math.min(BCB_CATALOG_MAX_DECOMPRESSED_BYTES, manifestJsonBytes),
        gzip: true,
        label: "bcb-credito.v1.json.gz",
        fetchImpl: fetchFn,
        validator: (obj) => {
          validateBcbCatalogPayload(obj, manifest);
        },
      })
    );
    if (isDefault) {
      appState.bcbCatalog = parsed;
    }
    return parsed;
  };
  if (!isDefault) {
    return doLoad();
  }
  bcbCatalogPromise = doLoad().catch((err) => {
    bcbCatalogPromise = null;
    throw err;
  });
  return bcbCatalogPromise;
}

/** @returns {void} */
export function clearBcbCatalogCacheForTests() {
  bcbCatalogPromise = null;
  appState.bcbCatalog = null;
}
