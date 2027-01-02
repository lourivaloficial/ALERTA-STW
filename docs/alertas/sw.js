// Service worker: a pagina e os icones abrem mesmo sem internet; o alertas.json sempre vai buscar o novo primeiro.
const CACHE = "alertas-v100";
// este arquivo tambem roda em /diarias/ e /loja/ (importScripts): "./" e a pagina de cada um, o resto mora em /alertas/
const BASE = ["./", ...["manifest.webmanifest", "icon-192.png", "favicon.ico", "favicon-32.png", "apple-touch-icon.png"].map(x => "../alertas/" + x)];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(BASE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  const url = new URL(e.request.url);
  const dados = url.pathname.endsWith(".json") && !url.pathname.endsWith("manifest.json");
  // dados e pagina: rede primeiro (dia novo logo apos a virada); sem rede, o que estiver guardado
  e.respondWith(
    fetch(e.request, { cache: dados ? "no-store" : "no-cache" }).then(r => {
      if (r.ok && !dados) { const copia = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copia)); }
      return r;
    }).catch(() => caches.match(e.request, { ignoreSearch: true }).then(r => r || (dados ? Response.error() : caches.match("./"))))
  );
});
