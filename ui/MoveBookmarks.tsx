import { useEffect, useState } from "react";
import { API_URL } from "../configuration";

export default function MoveBookmarks({ game, move }: { game: string; move: number }) {
  const [saved, setSaved] = useState<number[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const url = API_URL + "/api/games/" + encodeURIComponent(game) + "/bookmarks";

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    fetch(url, { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then(setSaved)
      .catch(() => { if (!controller.signal.aborted) setError("Couldn’t load saved moves."); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [url, retry]);

  async function save() {
    setLoading(true);
    try {
      const response = await fetch(url + "/" + move, { method: "PUT" });
      if (!response.ok) throw Error();
      setSaved(previous => [...new Set([...previous, move])].sort((a, b) => a - b));
      setError("");
    } catch {
      setError("Couldn’t save this move.");
    } finally {
      setLoading(false);
    }
  }

  return <div className="move-bookmarks">
    <button disabled={!move || loading || saved.includes(move)} onClick={save}>
      {saved.includes(move) ? "Move " + move + " bookmarked" : "Bookmark this move"}
    </button>
    {saved.length > 0 && <details>
      <summary>Saved moves ({saved.length})</summary>
      <ul>{saved.map(n => <li key={n}>Move {n} · <a target="_blank" rel="noreferrer"
        href={`/games/${game}/states/${n - 1}`}>Before</a> · <a target="_blank" rel="noreferrer"
        href={`/games/${game}/states/${n}`}>After</a></li>)}</ul>
    </details>}
    {error && <small role="alert">{error} <button onClick={() => setRetry(n => n + 1)}>Reload bookmarks</button></small>}
  </div>;
}
