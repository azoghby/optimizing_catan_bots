const version = "practice-0591102c1e166a59";
const files = ["./", "./LICENSE.txt", "./assets/index-B8xBR5nr.js", "./assets/index-DWAKgDzH.css", "./assets/tile_brick-Be2DK_vy.svg", "./assets/tile_desert-Bqf8wNtU.svg", "./assets/tile_maritime-h6bSoW8A.svg", "./assets/tile_ore-Buctar0M.svg", "./assets/tile_sheep-DZcEIzs0.svg", "./assets/tile_wheat-Curt2kkm.svg", "./assets/tile_wood-aAw5m9hI.svg", "./engine.zip", "./favicon.ico", "./feedback.html", "./index.html", "./logo192.png", "./logo512.png", "./manifest.json", "./robots.txt", "./runtime/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl", "./runtime/pyodide-lock.json", "./runtime/pyodide.asm.js", "./runtime/pyodide.asm.wasm", "./runtime/pyodide.js", "./runtime/python_stdlib.zip", "./worker.js"];
self.addEventListener("install", event => event.waitUntil((async () => {
  const cache = await caches.open(version);
  await cache.addAll(files);
})()));
self.addEventListener("activate", event => event.waitUntil((async () => {
  await Promise.all((await caches.keys()).filter(k => k.startsWith("practice-") && k !== version)
    .map(k => caches.delete(k)));
  await self.clients.claim();
})()));
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || !url.href.startsWith(self.registration.scope)) return;
  event.respondWith((async () => {
    const cache = await caches.open(version);
    return await cache.match(event.request, {ignoreSearch: true}) || fetch(event.request);
  })());
});
