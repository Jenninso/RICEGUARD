// RiceGuard AI service worker.
// Caches only the static shell (CSS/JS/images). Pages and API calls always go to the network,
// because pages depend on the logged-in user and live data must not be stale.
const CACHE = "riceguard-shell-v1";
const SHELL = [
  "css/app.css",
  "js/app.js",
  "js/theme.js",
  "assets/logo.png",
  "assets/favicon.png",
  "assets/icon-192.png",
  "assets/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  // API, uploads and the ESP32 stream are on another origin: never cache them.
  if (url.origin !== self.location.origin) return;

  // Only static files are cached. Pages (.php) go straight to the network.
  if (!/\.(css|js|png|jpg|jpeg|svg|json)$/i.test(url.pathname)) return;

  // Network first so updates show up; fall back to cache when offline.
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((cache) => cache.put(req, copy));
        }
        return res;
      })
      .catch(() => caches.match(req))
  );
});
