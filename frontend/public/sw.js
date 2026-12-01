// Service worker: makes the site installable and keeps it usable on weak signal.
// Pages: network first, falling back to the cached copy, then /offline.
// Static files: cache first. The API is never cached except saved cases.
const VERSION = "cor-v1";
const SHELL = ["/", "/offline", "/manifest.webmanifest", "/icons/icon-192.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION && k !== "saved-cases").map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.startsWith("/api/")) {
    // Saved cases are readable offline
    const m = url.pathname.match(/^\/api\/v1\/library\/documents\/([0-9a-f-]+)$/);
    if (m) {
      e.respondWith(fetch(e.request).catch(() =>
        caches.open("saved-cases").then((c) => c.match(`/offline-case/${m[1]}`)).then((r) => r || Response.error())));
    }
    return;
  }
  if (url.pathname.startsWith("/_next/static/") || url.pathname.startsWith("/icons/")) {
    e.respondWith(caches.match(e.request).then((hit) => hit || fetch(e.request).then((res) => {
      const copy = res.clone(); caches.open(VERSION).then((c) => c.put(e.request, copy)); return res;
    })));
    return;
  }
  if (e.request.mode === "navigate") {
    e.respondWith(fetch(e.request).then((res) => {
      const copy = res.clone(); caches.open(VERSION).then((c) => c.put(e.request, copy)); return res;
    }).catch(() => caches.match(e.request).then((hit) => hit || caches.match("/offline"))));
  }
});
