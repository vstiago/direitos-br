const CACHE_NAME = "direitos-br-v0.25.0-eco2";
const PRECACHE_URLS = [
  "./",
  "./index.html",
  "./styles.css",
  "./theme-init.js",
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

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) =>
        Promise.all(
          PRECACHE_URLS.map((assetUrl) =>
            fetch(new Request(assetUrl, { cache: "reload" })).then((response) => {
              if (!response.ok) {
                throw new Error(`Precache failed for ${assetUrl}: ${response.status}`);
              }
              return cache.put(assetUrl, response);
            }),
          ),
        ),
      )
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key.startsWith("direitos-br-") && key !== CACHE_NAME)
            .map((staleKey) => caches.delete(staleKey)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) {
    // Nunca intercepta CDNs externos (ex.: fontes caem naturalmente para system-ui offline).
    return;
  }

  const p = url.pathname;
  if (
    p.includes("/api/") ||
    p.endsWith("/mcp") ||
    p.includes("/mcp/") ||
    p.includes("/webhooks/")
  ) {
    return;
  }

  const isNetworkFirst =
    request.mode === "navigate" ||
    p.endsWith("/") ||
    p.endsWith("/index.html") ||
    p.endsWith("/theme-init.js") ||
    p.endsWith("/app.js") ||
    p.endsWith("/webmcp.js") ||
    p.endsWith("/shared-state.js") ||
    p.endsWith("/qrcode.js") ||
    p.endsWith("/share-state.js") ||
    p.endsWith("/report-tools.js") ||
    p.endsWith("/engine.js") ||
    p.endsWith("/engines/contratos_trabalho.js") ||
    p.endsWith("/engines/mobilidade_cidadania.js") ||
    p.endsWith("/engines/consumidor.js") ||
    p.endsWith("/engines/saude.js") ||
    p.endsWith("/engines/financeiro.js") ||
    p.endsWith("/engines/tributario.js") ||
    p.endsWith("/engines/justica.js") ||
    p.endsWith("/styles.css") ||
    p.endsWith("/data/params.json") ||
    p.endsWith("/data/consumidor.json") ||
    p.endsWith("/data/saude.json") ||
    p.endsWith("/data/financeiro.json") ||
    p.endsWith("/data/tributario.json") ||
    p.endsWith("/data/justica.json");

  if (isNetworkFirst) {
    const canonicalKey = new URL(url.pathname, url.origin).href;
    event.respondWith(
      fetch(request, { cache: "no-cache" })
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(canonicalKey, copy));
          }
          return response;
        })
        .catch(() =>
          caches
            .match(canonicalKey, { ignoreSearch: true })
            .then((cached) => cached || caches.match(request, { ignoreSearch: true }))
            .then((cached) => {
              if (cached) return cached;
              if (request.mode === "navigate") {
                const scopePath = new URL(self.registration.scope).pathname;
                const relPath = p.startsWith(scopePath) ? p.slice(scopePath.length) : "";
                const cleanSlug = relPath.replace(/\/index\.html$/, "").replace(/^\/+|\/+$/g, "");
                if (cleanSlug && !cleanSlug.includes("/")) {
                  return Response.redirect(
                    new URL(`./#${cleanSlug}`, self.registration.scope).href,
                    302,
                  );
                }
                return caches.match("./index.html");
              }
              return Response.error();
            }),
        ),
    );
    return;
  }

  event.respondWith(
    caches.match(request).then((cached) => {
      if (cached) {
        fetch(request)
          .then((response) => {
            if (response.ok) {
              caches.open(CACHE_NAME).then((cache) => cache.put(request, response));
            }
          })
          .catch(() => {});
        return cached;
      }
      return fetch(request).then((response) => {
        if (response.ok) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return response;
      });
    }),
  );
});
