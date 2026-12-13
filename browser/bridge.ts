import axios from "axios";

const worker = new Worker(new URL("./worker.js", document.baseURI));
let seq = 0;
const pending = new Map<number, (r: Response) => void>();
function progress(status: string) {
  (window as any).practiceStatus = status;
  window.dispatchEvent(new CustomEvent("practice-status", {detail: status}));
}
worker.onmessage = ({data: {id, status, code, payload}}) => {
  if (status) return progress(status);
  const resolve = pending.get(id);
  pending.delete(id);
  resolve?.(new Response(code === 204 ? null : JSON.stringify(payload),
    {status: code, headers: {"Content-Type":"application/json"}}));
};
worker.onerror = () => {
  progress("Error");
  for (const resolve of pending.values()) resolve(new Response(null, {status: 500}));
  pending.clear();
};
export async function localFetch(url: string, init: RequestInit = {}) {
  const {pathname, search} = new URL(url, document.baseURI);
  const method = init.method || "GET";
  const body = init.body ? JSON.parse(String(init.body)) : null;
  if (init.signal?.aborted) throw new DOMException("Aborted", "AbortError");
  const response = await new Promise<Response>(resolve => {
    const id = ++seq;
    pending.set(id, resolve);
    worker.postMessage({id, method, path: pathname + search, body});
  });
  if (init.signal?.aborted) throw new DOMException("Aborted", "AbortError");
  return response;
}
// The upstream client uses Axios for moves and fetch for practice controls.
axios.defaults.adapter = async config => {
  const result = await localFetch(axios.getUri(config), {
    method: config.method?.toUpperCase(), body: config.data,
  });
  const data = await result.json();
  const response = {data, status: result.status, statusText: result.statusText, headers: {}, config};
  if (!(config.validateStatus?.(result.status) ?? result.ok)) {
    throw new axios.AxiosError("Game request failed", undefined, config, undefined, response);
  }
  return response;
};
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("./offline.js").catch(() => console.warn("Offline cache unavailable"));
}
