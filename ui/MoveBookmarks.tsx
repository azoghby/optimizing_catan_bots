import { useEffect, useState } from "react";
import { API_URL } from "../configuration";

type Mark = { move: number; note: string };

function Note({ mark, url, update }: { mark: Mark; url: string; update: (text: string) => void }) {
  const [editing, edit] = useState(false);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  async function saveNote() {
    setBusy(true);
    try {
      const reply = await fetch(url + "/" + mark.move + "/note", {
        method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ note: draft }),
      });
      if (!reply.ok) throw Error();
      update(draft);
      edit(false);
    } catch { setFailed(true); }
    finally { setBusy(false); }
  }
  if (!editing) return <>
    {" · "}<button onClick={() => { setDraft(mark.note); setFailed(false); edit(true); }}>
      {mark.note ? "Edit note" : "Add note"}
    </button>
    {mark.note && <div style={{whiteSpace:"pre-wrap", overflowWrap:"anywhere"}}>{mark.note}</div>}
  </>;
  return <div>
    <textarea autoFocus aria-label={"Note for move " + mark.move} rows={3} value={draft}
      disabled={busy} onChange={e => setDraft(e.target.value)} />
    <button disabled={busy} onClick={saveNote}>Save note</button>
    <button disabled={busy} onClick={() => edit(false)}>Cancel</button>
    {failed && <small role="alert">Couldn’t save the note. Try again.</small>}
  </div>;
}

export default function MoveBookmarks({ game, move }: { game: string; move: number }) {
  const [saved, setSaved] = useState<Mark[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const url = API_URL + "/api/games/" + encodeURIComponent(game) + "/bookmarks";

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    fetch(url + "?include=notes", { signal: controller.signal })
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
      setSaved(previous => previous.some(m => m.move === move) ? previous : [...previous, {move, note: ""}].sort((a,b) => a.move-b.move));
      setError("");
    } catch {
      setError("Couldn’t save this move.");
    } finally {
      setLoading(false);
    }
  }

  return <div className="move-bookmarks">
    <button disabled={!move || loading || saved.some(m => m.move === move)} onClick={save}>
      {saved.some(m => m.move === move) ? "Move " + move + " bookmarked" : "Bookmark this move"}
    </button>
    {saved.length > 0 && <details>
      <summary>Saved moves ({saved.length})</summary>
      <ul>{saved.map(mark => <li key={mark.move}>Move {mark.move} · <a target="_blank" rel="noreferrer"
        href={`/games/${game}/states/${mark.move - 1}`}>Before</a> · <a target="_blank" rel="noreferrer"
        href={`/games/${game}/states/${mark.move}`}>After</a><Note mark={mark} url={url} update={note =>
          setSaved(previous => previous.map(m => m.move === mark.move ? {...m, note} : m))} /></li>)}</ul>
    </details>}
    {error && <small role="alert">{error} <button onClick={() => setRetry(n => n + 1)}>Reload bookmarks</button></small>}
  </div>;
}
