importScripts("./vendor/ecobr/sw-runtime.js");

const CACHE_PREFIX = "direitos-br-";
const CACHE_NAME = "direitos-br-v0.25.0-eco3r3";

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
  "./app.js",
  "./shared-state.js",
  "./qrcode.js",
  "./share-state.js",
  "./report-tools.js",
  "./engine.js",
  "./engines/contratos_trabalho.js",
  "./engines/mobilidade_cidadania.js",
  "./engines/consumidor.js",
  "./engines/saude.js",
  "./engines/financeiro.js",
  "./engines/tributario.js",
  "./engines/justica.js",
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
    if (p.includes("/vendor/ecobr/")) return true;
    return NETWORK_FIRST_SUFFIXES.some((suffix) => p.endsWith(suffix));
  },
});
