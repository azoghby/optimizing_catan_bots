// Each table lives in IndexedDB in the current browser. Never post data off device.
const base = new URL("./runtime/", self.location.href).href;
function progress(status) { self.postMessage({status}); }
let fs, handle;
function sync(populate) {
  return new Promise((resolve, reject) =>
    fs.syncfs(populate, err => err ? reject(err) : resolve()));
}
async function boot() {
  progress("Loading the game engine…");
  importScripts(base + "pyodide.js");
  const archive = fetch("./engine-833b7fdc8115a6a5.zip").then(r => {
    if (!r.ok) throw Error("Missing engine");
    return r.arrayBuffer();
  });
  const py = await loadPyodide({indexURL: base, packages: ["numpy"]});
  progress("Preparing the opponents…");
  py.unpackArchive(await archive, "zip");
  fs = py.FS;
  fs.mkdir("/saves");
  fs.mount(fs.filesystems.IDBFS, {}, "/saves");
  await sync(true);
  py.runPython(`
import json, engine
def bridge(raw):
    method, path, body = json.loads(raw)
    return json.dumps(engine.request(method, path, body))
`);
  handle = py.globals.get("bridge");
  progress("Ready");
}
const ready = boot().catch(error => {
  console.error(error);
  progress("Error");
  return false;
});
async function serve({id, method, path, body}) {
  if (await ready === false) throw Error("Engine unavailable");
  async function work() {
    await sync(true);
    const [code, payload] = JSON.parse(handle(JSON.stringify([method, path, body])));
    if (method !== "GET" && code < 400) await sync(false);
    self.postMessage({id, code, payload});
  }
  if (navigator.locks) await navigator.locks.request("catan-practice-storage", work);
  else await work();
}
let queue = Promise.resolve();
self.onmessage = ({data}) => {
  queue = queue.then(() => serve(data)).catch(error => {
    console.error(error);
    self.postMessage({id: data.id, code: 500, payload: {error: "Could not load or save this move."}});
  });
};
