/* CSOROFLIX PWA Service Worker - Network-First App Shell & Live Catalog */
const CACHE_NAME = "csoroflix-pwa-v1.0.17b";
const SHELL_ASSETS = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./css/style.css?v=1.0.17b",
  "./js/crypto.js?v=1.0.17b",
  "./js/demo-bundle.js?v=1.0.17b",
  "./js/storage.js?v=1.0.17b",
  "./js/navigation.js?v=1.0.17b",
  "./js/catalog.js?v=1.0.17b",
  "./js/recommendations.js?v=1.0.17b",
  "./js/search.js?v=1.0.17b",
  "./js/live.js?v=1.0.17b",
  "./js/remote.js?v=1.0.17b",
  "./js/player.js?v=1.0.17b",
  "./js/settings.js?v=1.0.17b",
  "./js/app.js?v=1.0.17b",
  "./assets/logo-256.png",
  "./assets/donate-qr.png",
  "./assets/icon-192.png",
  "./assets/icon-512.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      cache.addAll(SHELL_ASSETS.map((url) => new Request(url, { cache: "no-cache" }))).catch(() => {})
    )
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = req.url || "";

  // Never intercept relay API calls or external streams
  if (url.includes("/api/") || url.includes("remote-relay.php")) return;
  if (!url.startsWith(self.location.origin)) return;

  // Network-first for live catalog, HTML, JS, CSS, and manifest so updates take effect immediately
  const isAssetImg = /\.(png|jpg|jpeg|webp|svg|ico)(\?|$)/i.test(url);
  if (!isAssetImg) {
    event.respondWith(
      fetch(req, { cache: "no-cache" })
        .then((resp) => {
          if (resp && resp.ok) {
            const clone = resp.clone();
            caches.open(CACHE_NAME).then((c) => c.put(req, clone)).catch(() => {});
          }
          return resp;
        })
        .catch(() => caches.match(req))
    );
    return;
  }

  // Stale-while-revalidate for static images/icons
  event.respondWith(
    caches.match(req).then((cached) => {
      const net = fetch(req)
        .then((resp) => {
          if (resp && resp.ok) {
            const clone = resp.clone();
            caches.open(CACHE_NAME).then((c) => c.put(req, clone)).catch(() => {});
          }
          return resp;
        })
        .catch(() => cached);
      return cached || net;
    })
  );
});
