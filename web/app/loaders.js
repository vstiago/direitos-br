/**
 * Carregadores dinâmicos memoizados por rota/domínio com limpeza automática em caso de falha.
 */

import { APP_BASE_URL, appState } from "./state.js";

const engineCache = new Map();
const enginePromises = new Map();
const rendererCache = new Map();
const rendererPromises = new Map();
const bundlePromises = new Map();
const modCache = new Map();

const KNOWN_ENGINES = new Set([
  "familia_social.js",
  "trabalho_inss.js",
  "clt_renda.js",
  "habitacao_campo_credito.js",
  "educacao_pcd_cidadania.js",
  "consumidor.js",
  "contratos_trabalho.js",
  "financeiro.js",
  "justica.js",
  "mobilidade_cidadania.js",
  "saude.js",
  "tributario.js",
]);

const KNOWN_RENDERERS = new Set([
  "render-familia-social.js",
  "render-trabalho-inss.js",
  "render-moradia-campo-credito.js",
  "render-cidadania-edu-pcd.js",
  "render-consumidor-saude.js",
  "render-fin-trib-justica.js",
]);

const BUNDLE_ERROR_LABELS = {
  consumidor: "parâmetros de consumidor",
  saude: "parâmetros de saúde SUS",
  financeiro: "parâmetros financeiros",
  tributario: "parâmetros tributários",
  justica: "parâmetros de justiça",
};

function memoizeMod(key, loader) {
  if (!modCache.has(key)) {
    const p = Promise.resolve()
      .then(loader)
      .catch((err) => {
        if (modCache.get(key) === p) modCache.delete(key);
        throw err;
      });
    modCache.set(key, p);
  }
  return modCache.get(key);
}

export function loadDomainEngine(filename) {
  if (!KNOWN_ENGINES.has(filename)) {
    return Promise.reject(new Error(`Motor desconhecido: '${filename}'.`));
  }
  if (engineCache.has(filename)) {
    return Promise.resolve(engineCache.get(filename));
  }
  if (!enginePromises.has(filename)) {
    const promise = import(new URL(`engines/${filename}`, APP_BASE_URL).href)
      .then((mod) => {
        engineCache.set(filename, mod);
        if (enginePromises.get(filename) === promise) enginePromises.delete(filename);
        return mod;
      })
      .catch((err) => {
        if (enginePromises.get(filename) === promise) enginePromises.delete(filename);
        throw err;
      });
    enginePromises.set(filename, promise);
  }
  return enginePromises.get(filename);
}

export function getDomainEngine(filename) {
  const mod = engineCache.get(filename);
  if (!mod) {
    throw new Error(`Módulo '${filename}' ainda não carregado.`);
  }
  return mod;
}

export function loadRendererChunk(filename) {
  if (!KNOWN_RENDERERS.has(filename)) {
    return Promise.reject(new Error(`Renderizador desconhecido: '${filename}'.`));
  }
  if (rendererCache.has(filename)) {
    return Promise.resolve(rendererCache.get(filename));
  }
  if (!rendererPromises.has(filename)) {
    const promise = import(new URL(`app/${filename}`, APP_BASE_URL).href)
      .then((mod) => {
        rendererCache.set(filename, mod);
        if (rendererPromises.get(filename) === promise) rendererPromises.delete(filename);
        return mod;
      })
      .catch((err) => {
        if (rendererPromises.get(filename) === promise) rendererPromises.delete(filename);
        throw err;
      });
    rendererPromises.set(filename, promise);
  }
  return rendererPromises.get(filename);
}

export function getRendererChunk(filename) {
  const mod = rendererCache.get(filename);
  if (!mod) {
    throw new Error(`Renderizador '${filename}' ainda não carregado.`);
  }
  return mod;
}

export function getCachedBundle(name) {
  if (name === "consumidor") return appState.consumidorBundle;
  if (name === "saude") return appState.saudeBundle;
  if (name === "financeiro") return appState.financeiroBundle;
  if (name === "tributario") return appState.tributarioBundle;
  if (name === "justica") return appState.justicaBundle;
  return null;
}

export function setCachedBundle(name, data) {
  if (name === "consumidor") appState.consumidorBundle = data;
  else if (name === "saude") appState.saudeBundle = data;
  else if (name === "financeiro") appState.financeiroBundle = data;
  else if (name === "tributario") appState.tributarioBundle = data;
  else if (name === "justica") appState.justicaBundle = data;
}

export function loadDomainBundle(name) {
  const existing = getCachedBundle(name);
  if (existing) return Promise.resolve(existing);
  if (!BUNDLE_ERROR_LABELS[name]) {
    return Promise.reject(new Error(`Bundle desconhecido: '${name}'.`));
  }
  if (!bundlePromises.has(name)) {
    const promise = fetch(new URL(`data/${name}.json`, APP_BASE_URL))
      .then((resp) => {
        if (!resp.ok) {
          throw new Error(
            `Falha ao carregar ${BUNDLE_ERROR_LABELS[name] || name} (HTTP ${resp.status}).`,
          );
        }
        return resp.json();
      })
      .then((data) => {
        setCachedBundle(name, data);
        if (bundlePromises.get(name) === promise) bundlePromises.delete(name);
        return data;
      })
      .catch((err) => {
        if (bundlePromises.get(name) === promise) bundlePromises.delete(name);
        throw err;
      });
    bundlePromises.set(name, promise);
  }
  return bundlePromises.get(name);
}

export function getRequiredResourcesForCalc(calcKey, submodeValue) {
  const sub = String(submodeValue || "");
  if (calcKey === "tab-btn-familia" || calcKey === "tab-btn-emprego") {
    return { engines: ["familia_social.js"], renderers: ["render-familia-social.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-seguro" || calcKey === "tab-btn-abono" || calcKey === "tab-btn-inss") {
    return { engines: ["trabalho_inss.js"], renderers: ["render-trabalho-inss.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-irrf" || calcKey === "tab-btn-mei") {
    return { engines: ["clt_renda.js"], renderers: ["render-trabalho-inss.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-clt") {
    if (sub === "empregado_domestico" || sub === "adicionais_clt") {
      return { engines: ["contratos_trabalho.js"], renderers: ["render-trabalho-inss.js"], bundles: [] };
    }
    if (sub === "fgts_saque_aniversario") {
      return { engines: ["trabalho_inss.js"], renderers: ["render-trabalho-inss.js"], bundles: [] };
    }
    return { engines: ["clt_renda.js"], renderers: ["render-trabalho-inss.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-pronaf" || calcKey === "tab-btn-credito") {
    return { engines: ["habitacao_campo_credito.js"], renderers: ["render-moradia-campo-credito.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-mcmv") {
    if (sub === "inquilinato" || sub === "distrato") {
      return { engines: ["contratos_trabalho.js"], renderers: ["render-moradia-campo-credito.js"], bundles: [] };
    }
    return { engines: ["habitacao_campo_credito.js"], renderers: ["render-moradia-campo-credito.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-educacao") {
    return { engines: ["educacao_pcd_cidadania.js"], renderers: ["render-cidadania-edu-pcd.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-pcd") {
    if (sub === "prioridades_meia_entrada") {
      return { engines: ["mobilidade_cidadania.js"], renderers: ["render-cidadania-edu-pcd.js"], bundles: [] };
    }
    return { engines: ["educacao_pcd_cidadania.js"], renderers: ["render-cidadania-edu-pcd.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-regionais") {
    if (sub === "transito_ctb") {
      return { engines: ["mobilidade_cidadania.js"], renderers: ["render-cidadania-edu-pcd.js"], bundles: [] };
    }
    return { engines: ["educacao_pcd_cidadania.js"], renderers: ["render-cidadania-edu-pcd.js"], bundles: [] };
  }
  if (calcKey === "tab-btn-consumidor") {
    if (sub === "antt") {
      return { engines: ["mobilidade_cidadania.js"], renderers: ["render-consumidor-saude.js"], bundles: [] };
    }
    return { engines: ["consumidor.js"], renderers: ["render-consumidor-saude.js"], bundles: ["consumidor"] };
  }
  if (calcKey === "tab-btn-saude") {
    return { engines: ["saude.js"], renderers: ["render-consumidor-saude.js"], bundles: ["saude"] };
  }
  if (calcKey === "tab-btn-financeiro") {
    return { engines: ["financeiro.js"], renderers: ["render-fin-trib-justica.js"], bundles: ["financeiro"] };
  }
  if (calcKey === "tab-btn-tributario") {
    return { engines: ["tributario.js"], renderers: ["render-fin-trib-justica.js"], bundles: ["tributario"] };
  }
  if (calcKey === "tab-btn-justica") {
    return { engines: ["justica.js"], renderers: ["render-fin-trib-justica.js"], bundles: ["justica"] };
  }
  return { engines: [], renderers: [], bundles: [] };
}

export function hasRequiredResources(req) {
  return (
    req.engines.every((file) => engineCache.has(file)) &&
    (req.renderers || []).every((file) => rendererCache.has(file)) &&
    req.bundles.every((name) => Boolean(getCachedBundle(name)))
  );
}

export function ensureResources(req) {
  const tasks = [
    ...req.engines.map((file) => loadDomainEngine(file)),
    ...(req.renderers || []).map((file) => loadRendererChunk(file)),
    ...req.bundles.map((name) => loadDomainBundle(name)),
  ];
  return tasks.length ? Promise.all(tasks) : Promise.resolve([]);
}

export function loadPresetsModule() {
  return memoizeMod("app:presets", () => import("./presets.js"));
}

export function loadReportActions() {
  return memoizeMod("app:report-actions", () => import("./report-actions.js"));
}

export function loadShareState() {
  return memoizeMod("mod:share-state", () => import("../share-state.js"));
}

export function loadSharedState() {
  return memoizeMod("mod:shared-state", () => import("../shared-state.js"));
}

export function loadReportTools() {
  return memoizeMod("mod:report-tools", () => import("../report-tools.js"));
}

export function loadQrCode() {
  return memoizeMod("mod:qrcode", () => import("../qrcode.js"));
}

export function loadCompareCore() {
  return memoizeMod("mod:compare-core", () => import("../vendor/ecobr/compare-core.js"));
}

export function clearLoaderCacheForTests() {
  engineCache.clear();
  enginePromises.clear();
  rendererCache.clear();
  rendererPromises.clear();
  bundlePromises.clear();
  modCache.clear();
}
