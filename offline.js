const version = "practice-da5153cfa614d29f";
const hashes = {"./LICENSE.txt": "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986", "./assets/index-BffnE7xW.css": "6cb690cc42103870224e1854ebff59dbc975405a4bf147228767dc327299b893", "./assets/index-Dzw_UMSs.js": "8c464a0bc47fd3e1f8b6883f8479243937cf02e14138f9a17c718a9296c3c0da", "./engine-8c5b2a5aaff2e940.zip": "8c5b2a5aaff2e940c06f21ea300035f3ad34ce5bcbe4087556987decd26563bb", "./favicon.ico": "1540701822f1f2e58a0cb877d6737047e361d0868092a5cc999b058520d1016c", "./feedback.html": "ad21168bec4917fc83910d37de4814100e7d65fa6130d50f820fbdf2d7d1e8e2", "./index.html": "ff52a011c17af79c4d1931cb643d614f8e382e73baf2734639145ab2a5f863ca", "./logo192.png": "c386396ec70db3608075b5fbfaac4ab1ccaa86ba05a68ab393ec551eb66c3e00", "./logo512.png": "9ea4f4da7050c0cc408926f6a39c253624e9babb1d43c7977cd821445a60b461", "./manifest.json": "a4175017310712df87949578212a17241aecc21f62a8d84b37aa051efe73d200", "./offline.html": "ff52a011c17af79c4d1931cb643d614f8e382e73baf2734639145ab2a5f863ca", "./play.html": "ff52a011c17af79c4d1931cb643d614f8e382e73baf2734639145ab2a5f863ca", "./practice.html": "ff52a011c17af79c4d1931cb643d614f8e382e73baf2734639145ab2a5f863ca", "./robots.txt": "90d24bc3bf698ac1e173739502298ccca72adf1f564fab05f484b8c48d1cadd2", "./runtime/numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl": "6eaab6a7bb658d71ebe702911a3deab715323642462eb41b65565ca6a7cc23f1", "./runtime/pyodide-lock.json": "3256ffc76388de0e37f4b34d42ab484268d1afc675179ff97b2a5bb14f84ccac", "./runtime/pyodide.asm.js": "1263f02b5b26099b96112378156f242dd98b39a8201ba7765e5fe3d455c5ce91", "./runtime/pyodide.asm.wasm": "e2f4ee75b325e35eb31bfb8c613d4dd5098f5502c156a97847686875b5025480", "./runtime/pyodide.js": "718d40f1c015dd25ec724cc8fc4e2325d6a45a92ae225121ff6953f224a16f72", "./runtime/python_stdlib.zip": "4298b6ee445cb724c3973437da47789752b9e6ff4e26619026b283ec801fc46b", "./worker-e9d3282c88684ae4.js": "e9d3282c88684ae40794a0aabcb237952b7d1a77b6b4931f87939e1a0a841b69", "./": "ff52a011c17af79c4d1931cb643d614f8e382e73baf2734639145ab2a5f863ca"};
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
