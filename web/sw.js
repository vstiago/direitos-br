importScripts("./vendor/ecobr/sw-runtime.js");

const CACHE_PREFIX = "direitos-br-";
const CACHE_NAME = "direitos-br-v0.25.0-eco5";

const PRECACHE_URLS = [
  "./",
  "./index.html",
  "./styles.css",
  "./vendor/ecobr/tokens.css",
  "./vendor/ecobr/components.css",
  "./vendor/ecobr/theme-init.js",
  "./vendor/ecobr/prefs.js",
  "./vendor/ecobr/eco-shell.js",
  "./vendor/ecobr/compare-core.js",
  "./vendor/ecobr/decimal-math.js",
  "./vendor/ecobr/pii-guard.js",
  "./vendor/ecobr/qrcode.js",
  "./vendor/ecobr/report-core.js",
  "./vendor/ecobr/share-card.js",
  "./vendor/ecobr/share-state-core.js",
  "./vendor/ecobr/sw-runtime.js",
  "./vendor/ecobr/catalog-loader.js",
  "./vendor/ecobr/text-params.js",
  "./app.js",
  "./app/aneel-catalog.js",
  "./app/bcb-catalog.js",
  "./app/loaders.js",
  "./app/meta.js",
  "./app/presets.js",
  "./app/render-cidadania-edu-pcd.js",
  "./app/render-consumidor-saude.js",
  "./app/render-familia-social.js",
  "./app/render-fin-trib-justica.js",
  "./app/render-moradia-campo-credito.js",
  "./app/render-trabalho-inss.js",
  "./app/render-utils.js",
  "./app/report-actions.js",
  "./app/state.js",
  "./shared-state.js",
  "./qrcode.js",
  "./share-state.js",
  "./report-tools.js",
  "./engine.js",
  "./engines/clt_renda.js",
  "./engines/consumidor.js",
  "./engines/contratos_trabalho.js",
  "./engines/core.js",
  "./engines/educacao_pcd_cidadania.js",
  "./engines/familia_social.js",
  "./engines/financeiro.js",
  "./engines/habitacao_campo_credito.js",
  "./engines/justica.js",
  "./engines/mobilidade_cidadania.js",
  "./engines/saude.js",
  "./engines/trabalho_inss.js",
  "./engines/tributario.js",
  "./data/params.json",
  "./data/consumidor.json",
  "./data/saude.json",
  "./data/financeiro.json",
  "./data/tributario.json",
  "./data/justica.json",
  "./manifest.webmanifest",
  "./llms.txt",
  "./icons/icon.svg",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/icon-maskable-512.png",
];

const NETWORK_FIRST_SUFFIXES = [
  "/",
  "/index.html",
  "/app.js",
  "/webmcp.js",
  "/shared-state.js",
  "/qrcode.js",
  "/share-state.js",
  "/report-tools.js",
  "/engine.js",
  "/engines/contratos_trabalho.js",
  "/engines/mobilidade_cidadania.js",
  "/engines/consumidor.js",
  "/engines/saude.js",
  "/engines/financeiro.js",
  "/engines/tributario.js",
  "/engines/justica.js",
  "/styles.css",
  "/data/params.json",
  "/data/consumidor.json",
  "/data/saude.json",
  "/data/financeiro.json",
  "/data/tributario.json",
  "/data/justica.json",
];

self.EcoBrSw.registerServiceWorker(self, {
  cachePrefix: CACHE_PREFIX,
  cacheName: CACHE_NAME,
  precacheUrls: PRECACHE_URLS,
  bypassPathPrefixes: ["/api/", "/mcp", "/webhooks/"],
  offlineRedirectSingleSlug: true,
  networkFirstMatcher: (url) => {
    const p = url.pathname;
    if (
      p.includes("/vendor/ecobr/") ||
      p.includes("/app/") ||
      p.includes("/engines/") ||
      p.includes("/data/aneel/") ||
      p.includes("/data/bcb/")
    ) {
      return true;
    }
    return NETWORK_FIRST_SUFFIXES.some((suffix) => p.endsWith(suffix));
  },
});
