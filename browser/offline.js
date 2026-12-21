const version = "practice-@BUILD@";
const hashes = @HASHES@;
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
