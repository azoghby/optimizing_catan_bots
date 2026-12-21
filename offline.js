const version = "practice-c9124470e0d1f7bc";
const files = ["./", "./LICENSE.txt", "./assets/index-C8TDbqFD.js", "./assets/index-DxS-7E6x.css", "./engine-e5745f12db308c9a.zip", "./favicon.ico", "./feedback.html", "./index.html", "./logo192.png", "./logo512.png", "./manifest.json", "./offline.html", "./play.html", "./practice.html", "./robots.txt", "./runtime/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl", "./runtime/pyodide-lock.json", "./runtime/pyodide.asm.js", "./runtime/pyodide.asm.wasm", "./runtime/pyodide.js", "./runtime/python_stdlib.zip", "./worker-0db435b7121d19a4.js"];
self.addEventListener("install", event => event.waitUntil((async () => {
  const cache = await caches.open(version);
  // A stale HTML response can reference scripts absent from this build.
  await cache.addAll(files.map(path => new Request(path, {cache: "reload"})));
  for (const path of ["./", "./index.html", "./play.html", "./practice.html", "./offline.html"]) {
    const html = await (await cache.match(path)).text();
    if (!files.filter(f => /^\.\/assets\/index-.*\.(js|css)$/.test(f)).every(f => html.includes(f))) {
      await caches.delete(version);
      throw new Error("Incomplete practice update");
    }
  }
  // Activate only after validation. Running games keep their in-memory engine.
  await self.skipWaiting();
})()));
self.addEventListener("activate", event => event.waitUntil((async () => {
  await Promise.all((await caches.keys()).filter(k => k.startsWith("practice-") && k !== version)
    .map(k => caches.delete(k)));
  await self.clients.claim();
})()));
self.addEventListener("message", event => {
  if (event.data?.type !== "practice-check") return;
  const bundle = event.data.bundle;
  if (!files.some(path => new URL(path, self.registration.scope).href === bundle)) {
    event.source?.postMessage({type: "practice-update", bundle});
    return;
  }
  event.waitUntil((async () => {
    const cache = await caches.open(version);
    const stored = new Set((await cache.keys()).map(request => request.url));
    if (files.every(path => stored.has(new URL(path, self.registration.scope).href))) {
      event.source?.postMessage({type: "practice-ready", bundle});
    }
  })());
});
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || !url.href.startsWith(self.registration.scope)) return;
  event.respondWith((async () => {
    const cache = await caches.open(version);
    if (event.request.mode === "navigate" && url.searchParams.has("retry")) {
      try {
        const fresh = await fetch(event.request, {cache:"reload"});
        if (fresh.ok) return fresh;
      } catch { /* Still allow offline play. */ }
    }
    return await cache.match(event.request, {ignoreSearch: true}) || fetch(event.request);
  })());
});
