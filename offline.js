const version = "practice-a797a47562960966";
const hashes = {"./LICENSE.txt": "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986", "./assets/index-BffnE7xW.css": "6cb690cc42103870224e1854ebff59dbc975405a4bf147228767dc327299b893", "./assets/index-CvYNqiLB.js": "e09acb74a121d017ada1d41f532df2fb1dbde459c184489365dc087979c2a09c", "./engine-9548759a38cd6008.zip": "9548759a38cd6008c680e966c2b43da20868787a3cef69e00be0d86564c3116f", "./favicon.ico": "1540701822f1f2e58a0cb877d6737047e361d0868092a5cc999b058520d1016c", "./feedback.html": "ad21168bec4917fc83910d37de4814100e7d65fa6130d50f820fbdf2d7d1e8e2", "./index.html": "90aaf4a052bf5e0b71b5c4e9b54b2cbec304c05261c8e95a6385842f3404c021", "./logo192.png": "c386396ec70db3608075b5fbfaac4ab1ccaa86ba05a68ab393ec551eb66c3e00", "./logo512.png": "9ea4f4da7050c0cc408926f6a39c253624e9babb1d43c7977cd821445a60b461", "./manifest.json": "a4175017310712df87949578212a17241aecc21f62a8d84b37aa051efe73d200", "./offline.html": "90aaf4a052bf5e0b71b5c4e9b54b2cbec304c05261c8e95a6385842f3404c021", "./play.html": "90aaf4a052bf5e0b71b5c4e9b54b2cbec304c05261c8e95a6385842f3404c021", "./practice.html": "90aaf4a052bf5e0b71b5c4e9b54b2cbec304c05261c8e95a6385842f3404c021", "./robots.txt": "90d24bc3bf698ac1e173739502298ccca72adf1f564fab05f484b8c48d1cadd2", "./runtime/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl": "6eaab6a7bb658d71ebe702911a3deab715323642462eb41b65565ca6a7cc23f1", "./runtime/pyodide-lock.json": "3256ffc76388de0e37f4b34d42ab484268d1afc675179ff97b2a5bb14f84ccac", "./runtime/pyodide.asm.js": "1263f02b5b26099b96112378156f242dd98b39a8201ba7765e5fe3d455c5ce91", "./runtime/pyodide.asm.wasm": "e2f4ee75b325e35eb31bfb8c613d4dd5098f5502c156a97847686875b5025480", "./runtime/pyodide.js": "718d40f1c015dd25ec724cc8fc4e2325d6a45a92ae225121ff6953f224a16f72", "./runtime/python_stdlib.zip": "4298b6ee445cb724c3973437da47789752b9e6ff4e26619026b283ec801fc46b", "./worker-0cba3b2305eed504.js": "0cba3b2305eed504acebb200cb19665cdbcd2d43bbe0c6a4d2632061321ab197", "./": "90aaf4a052bf5e0b71b5c4e9b54b2cbec304c05261c8e95a6385842f3404c021"};
const files = Object.keys(hashes);

// Restore evicted files only if they belong to this exact release.
async function repair(cache, path) {
  const response = await fetch(path, {cache: "reload"});
  if (!response.ok) return false;
  const digest = await crypto.subtle.digest("SHA-256", await response.clone().arrayBuffer());
  const hash = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
  if (hash !== hashes[path]) return false;
  await cache.put(path, response);
  return true;
}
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
    const missing = files.filter(path => !stored.has(new URL(path, self.registration.scope).href));
    for (const path of missing) {
      if (!await repair(cache, path).catch(() => false)) return;
    }
    event.source?.postMessage({type: "practice-ready", bundle});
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
