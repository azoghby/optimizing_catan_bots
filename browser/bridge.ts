import axios from "axios";

const worker = new Worker(new URL("./worker.js", document.baseURI));
let seq = 0;
let crashed = false;
const unavailable = () => Response.json({error: "Reload to restart the game engine."}, {status: 500});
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
  crashed = true;
  progress("Error");
  for (const resolve of pending.values()) resolve(unavailable());
  pending.clear();
};
export async function localFetch(url: string, init: RequestInit = {}) {
  const {pathname, search} = new URL(url, document.baseURI);
  const method = init.method || "GET";
  const body = init.body ? JSON.parse(String(init.body)) : null;
  if (init.signal?.aborted) throw new DOMException("Aborted", "AbortError");
  if (crashed) return unavailable();
  const response = await new Promise<Response>(resolve => {
    const id = ++seq;
    pending.set(id, resolve);
    worker.postMessage({id, method, path: pathname + search, body});
  });
  if (init.signal?.aborted) throw new DOMException("Aborted", "AbortError");
  return response;
}
// The upstream client uses Axios for moves and fetch for practice controls.
// Track live positions per tab. History reads must never move this cursor.
const cursors = new Map<string, {state_index: number; revision: number}>();
axios.defaults.adapter = async config => {
  const url = axios.getUri(config);
  const move = new URL(url, document.baseURI).pathname.match(/^\/api\/games\/([^/]+)\/actions$/);
  const cursor = move && cursors.get(move[1]);
  const result = await localFetch(url, {
    method: config.method?.toUpperCase(), body: cursor ? JSON.stringify({...cursor, action: config.data ? JSON.parse(config.data) : null}) : config.data,
  });
  const data = await result.json();
  if (data?.game?.id && data.seat_control) {
    cursors.set(data.game.id, {state_index: data.state_index, revision: data.seat_control.revision});
  }
  if (data?.stale && move && config.data) {
    window.dispatchEvent(new CustomEvent("practice-stale", {detail: move[1]}));
  }
  const response = {data, status: result.status, statusText: result.statusText, headers: {}, config};
  if (!(config.validateStatus?.(result.status) ?? result.ok)) {
    throw new axios.AxiosError("Game request failed", undefined, config, undefined, response);
  }
  return response;
};
