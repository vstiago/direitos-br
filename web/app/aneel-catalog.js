// @ts-check
/** Carregador lazy e verificado (SHA-256 + tamanho + gzip limitado) do catálogo ANEEL. */

import { APP_BASE_URL, appState } from "./state.js";

const SHA256_HEX_RE = /^[0-9a-f]{64}$/;
export const ANEEL_CATALOG_MAX_RAW_BYTES = 256 * 1024;
export const ANEEL_CATALOG_MAX_DECOMPRESSED_BYTES = 2 * 1024 * 1024;
export const ANEEL_CATALOG_CACHE_NAME = "direitos-br-aneel-v1";
/** @type {Promise<Record<string, unknown>> | null} */
let aneelCatalogPromise = null;

/** @param {unknown} rawManifest @returns {Record<string, unknown>} */
export function validateAneelManifest(rawManifest) {
  if (!rawManifest || typeof rawManifest !== "object" || Array.isArray(rawManifest)) {
    throw new Error("Manifest ANEEL inválido (esperado objeto JSON).");
  }
  const m = /** @type {Record<string, unknown>} */ (rawManifest);
  if (m.schema_version !== 1 || m.dataset !== "aneel-tarifas") {
    throw new Error("Manifest ANEEL com schema_version ou dataset incompatível.");
  }
  const archiveName = String(m.archive_filename ?? "");
  if (
    archiveName !== "aneel-tarifas.v1.json.gz" ||
    archiveName.includes("..") ||
    archiveName.includes("/") ||
    archiveName.includes("\\")
  ) {
    throw new Error(`archive_filename não permitido no manifest ANEEL: '${archiveName}'.`);
  }
  const archiveBytes = m.archive_bytes;
  const jsonBytes = m.json_bytes;
  const totalDist = m.total_distribuidoras;
  if (
    typeof archiveBytes !== "number" ||
    !Number.isInteger(archiveBytes) ||
    archiveBytes <= 0 ||
    archiveBytes > ANEEL_CATALOG_MAX_RAW_BYTES
  ) {
    throw new Error("archive_bytes fora do limite seguro no manifest ANEEL.");
  }
  if (
    typeof jsonBytes !== "number" ||
    !Number.isInteger(jsonBytes) ||
    jsonBytes <= 0 ||
    jsonBytes > ANEEL_CATALOG_MAX_DECOMPRESSED_BYTES
  ) {
    throw new Error("json_bytes fora do limite seguro no manifest ANEEL.");
  }
  if (typeof totalDist !== "number" || !Number.isInteger(totalDist) || totalDist <= 0) {
    throw new Error("total_distribuidoras inválido no manifest ANEEL.");
  }
  if (!SHA256_HEX_RE.test(String(m.archive_sha256 ?? ""))) {
    throw new Error("archive_sha256 inválido no manifest ANEEL.");
  }
  if (!SHA256_HEX_RE.test(String(m.json_sha256 ?? ""))) {
    throw new Error("json_sha256 inválido no manifest ANEEL.");
  }
  return m;
}

/**
 * @param {unknown} parsed
 * @param {Record<string, unknown>} manifest
 * @returns {Record<string, unknown>}
 */
export function validateAneelCatalogPayload(parsed, manifest) {
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error("Catálogo ANEEL inválido (esperado objeto JSON).");
  }
  const p = /** @type {Record<string, unknown>} */ (parsed);
  if (p.schema_version !== 1 || p.dataset !== "aneel-tarifas") {
    throw new Error("Payload ANEEL com schema_version ou dataset incompatível.");
  }
  if (p.scale_energy !== 100000 || p.scale_demand !== 100) {
    throw new Error("Escalas numéricas inválidas no catálogo ANEEL.");
  }
  if (!Array.isArray(p.distribuidoras)) {
    throw new Error("Campo 'distribuidoras' ausente ou inválido no catálogo ANEEL.");
  }
  if (p.distribuidoras.length !== Number(manifest.total_distribuidoras)) {
    throw new Error("Contagem de distribuidoras diverge do manifest ANEEL.");
  }
  return p;
}

/**
 * @param {{ baseUrl?: string, fetchImpl?: typeof fetch, cacheName?: string }} [options]
 * @returns {Promise<Record<string, unknown>>}
 */
export async function loadAneelCatalog(options = {}) {
  const isDefault = !options.baseUrl && !options.fetchImpl && options.cacheName === undefined;
  if (isDefault && appState.aneelCatalog) {
    return appState.aneelCatalog;
  }
  if (isDefault && aneelCatalogPromise) {
    return aneelCatalogPromise;
  }
  const doLoad = async () => {
    const baseHref = options.baseUrl ?? new URL("data/aneel/", APP_BASE_URL).href;
    const normalizedBase = baseHref.endsWith("/") ? baseHref : `${baseHref}/`;
    const fetchFn = options.fetchImpl ?? globalThis.fetch;
    if (typeof fetchFn !== "function") {
      throw new Error("Fetch indisponível para carregar catálogo ANEEL.");
    }
    const manifestResp = await fetchFn(`${normalizedBase}manifest.json`, { cache: "no-store" });
    if (!manifestResp.ok) {
      throw new Error(`Falha ao carregar manifest ANEEL (HTTP ${manifestResp.status}).`);
    }
    const manifest = validateAneelManifest(await manifestResp.json());
    const archiveUrl = `${normalizedBase}${String(manifest.archive_filename)}`;
    const { fetchVerifyAndCacheJson } = await import(
      new URL("vendor/ecobr/catalog-loader.js", APP_BASE_URL).href
    );
    const manifestJsonBytes = /** @type {number} */ (manifest.json_bytes);
    // archive_sha256 cobre criptograficamente os bytes gzip antes da descompressão (sem editar vendor/ecobr).
    const parsed = /** @type {Record<string, unknown>} */ (
      await fetchVerifyAndCacheJson(archiveUrl, {
        cacheName: options.cacheName !== undefined ? options.cacheName : ANEEL_CATALOG_CACHE_NAME,
        expectedSha256: String(manifest.archive_sha256),
        expectedSizeBytes: Number(manifest.archive_bytes),
        maxRawBytes: ANEEL_CATALOG_MAX_RAW_BYTES,
        maxDecompressedBytes: Math.min(ANEEL_CATALOG_MAX_DECOMPRESSED_BYTES, manifestJsonBytes),
        gzip: true,
        label: "aneel-tarifas.v1.json.gz",
        fetchImpl: fetchFn,
        validator: (obj) => {
          validateAneelCatalogPayload(obj, manifest);
        },
      })
    );
    if (isDefault) {
      appState.aneelCatalog = parsed;
    }
    return parsed;
  };
  if (!isDefault) {
    return doLoad();
  }
  aneelCatalogPromise = doLoad().catch((err) => {
    aneelCatalogPromise = null;
    throw err;
  });
  return aneelCatalogPromise;
}

/** @returns {void} */
export function clearAneelCatalogCacheForTests() {
  aneelCatalogPromise = null;
  appState.aneelCatalog = null;
}
