/* CSOROFLIX PWA Service Worker - Offline App Shell + Network-First Catalog */
const CACHE_NAME = "csoroflix-pwa-v1.0.14";
const SHELL_ASSETS = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./css/style.css",
  "./js/crypto.js",
  "./js/demo-bundle.js",
  "./js/storage.js",
  "./js/navigation.js",
  "./js/catalog.js",
  "./js/recommendations.js",
  "./js/search.js",
  "./js/live.js",
  "./js/remote.js",
  "./js/player.js",
  "./js/settings.js",
  "./js/app.js",
  "./assets/logo-256.png",
  "./assets/icon-192.png",
  "./assets/icon-512.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS).catch(() => {}))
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

  // Network-first for live catalog / EPG / Doctor JSONs
  if (url.includes("/database/")) {
    event.respondWith(
      fetch(req)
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

  // Stale-while-revalidate for UI shell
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
