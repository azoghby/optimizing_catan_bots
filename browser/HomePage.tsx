import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { createGame, getState } from "../utils/apiClient";
import forest from "../assets/tile_wood.svg";
import fields from "../assets/tile_wheat.svg";
import hills from "../assets/tile_brick.svg";
import "./HomePage.css";

const lastGameKey = "practice:last";
const runtime = window as Window & { practiceStatus?: string };
type Intent = "new" | "resume";

function readLastGame() {
  try {
    const id = localStorage.getItem(lastGameKey);
    return id && /^[A-Za-z0-9_-]+$/.test(id) ? id : null;
  } catch {
    return null;
  }
}

function OpeningExample() {
  return (
    <div className="opening-example" role="img"
      aria-label="A red settlement at a corner shared by wood, wheat and brick, with a road along one edge.">
      {[
        { image: forest, number: 5, terrain: "forest" },
        { image: fields, number: 8, terrain: "fields" },
        { image: hills, number: 10, terrain: "hills" },
      ].map(({image, number, terrain}) => (
        <div key={terrain} className={"example-hex " + terrain} style={{ backgroundImage: "url(" + JSON.stringify(image) + ")" }}>
          <span>{number}</span>
        </div>
      ))}
      <svg viewBox="0 0 360 360" fill="none" aria-hidden="true">
        <g transform="translate(0 -44)">
        <path d="M192 207 L256 244" stroke="#53291f" strokeWidth="18" />
        <path d="M192 205 L256 242" stroke="#f14e37" strokeWidth="12" />
        <g stroke="#51231c" strokeWidth="3.5" strokeLinejoin="round">
          <path d="M151 185 L173 165 L195 185 V216 H151Z" fill="#ec4232" />
          <path d="M173 165 H192 L214 185 H195Z" fill="#ff9372" />
          <path d="M195 185 H214 V216 H195Z" fill="#b12620" />
        </g>
        </g>
      </svg>
    </div>
  );
}

export default function HomePage() {
  const navigate = useNavigate();
  const [mode, setMode] = useState("NORMAL");
  const [lastGame] = useState(readLastGame);
  const [status, setStatus] = useState(runtime.practiceStatus ?? "");
  const [intent, setIntent] = useState<Intent | null>(null);
  const [updateReady, setUpdateReady] = useState(false);
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    // An older offline copy can control this tab while the new cache installs.
    const workers = navigator.serviceWorker;
    const bundle = document.querySelector<HTMLScriptElement>('script[type="module"][src]')?.src;
    const check = () => workers.controller?.postMessage({ type: "practice-check", bundle });
    const onMessage = (event: MessageEvent) => {
      if (event.source === workers.controller && event.data?.type === "practice-update"
          && event.data.bundle === bundle) {
        setOffline(false);
        setUpdateReady(true);
      }
      if (event.source === workers.controller && event.data?.type === "practice-ready"
          && event.data.bundle === bundle) {
        setUpdateReady(false);
        setOffline(true);
      }
    };
    workers.addEventListener("message", onMessage);
    workers.addEventListener("controllerchange", check);
    check();
    return () => {
      workers.removeEventListener("message", onMessage);
      workers.removeEventListener("controllerchange", check);
    };
  }, []);
  const [error, setError] = useState("");
  const starting = useRef(false);
  const ready = status === "Ready";
  const failed = status === "Error";

  useEffect(() => {
    const onStatus = (event: Event) => setStatus((event as CustomEvent<string>).detail);
    window.addEventListener("practice-status", onStatus);
    setStatus(runtime.practiceStatus ?? "");
    return () => window.removeEventListener("practice-status", onStatus);
  }, []);

  // Queue a single click while the engine starts. Keep the loading message visible.
  useEffect(() => {
    if (!ready || !intent || starting.current) return;
    starting.current = true;
    async function enter() {
      try {
        let id = lastGame;
        if (intent === "resume" && id) {
          await getState(id);
        } else {
          id = await createGame({
            players: ["HUMAN", mode, mode, mode],
            mapTemplate: "BASE", vpsToWin: 10, discardLimit: 7, friendlyRobber: false,
          });
          if (!id) throw new Error("Game ID missing");
          try { localStorage.setItem(lastGameKey, id); } catch { /* Storage is optional. */ }
        }
        navigate("/games/" + id);
      } catch {
        starting.current = false;
        setIntent(null);
        setError(intent === "resume"
          ? "Couldn’t open the saved game. Try again or start a new game."
          : "Couldn’t start the game. Try again or reload this page.");
      }
    }
    void enter();
  }, [ready, intent, lastGame, mode, navigate]);

  function start(next: Intent) {
    setError("");
    setIntent(next);
  }

  return (
    <div className="practice-home" role="main">
      <div className="practice-lobby">
        <OpeningExample />
        <div className="practice-intro">
          <h1>Catan Offline</h1>
          <p>Be the first to reach 10 points.</p>
          <div className="practice-level" role="radiogroup" aria-labelledby="difficulty-label">
            <span id="difficulty-label">{lastGame ? "New game difficulty" : "Difficulty"}</span>
            <div className="level-options">
              {["Normal", "Expert"].map(level => (
                <label key={level}>
                  <input type="radio" name="difficulty" value={level.toUpperCase()}
                    checked={mode === level.toUpperCase()} disabled={!!intent}
                    onChange={event => setMode(event.target.value)} />
                  <span>{level}</span>
                </label>
              ))}
            </div>
          </div>
          <div className="practice-choices">
            {failed ? (
              <button onClick={() => window.location.reload()}>Reload game</button>
            ) : (
              <>
                {lastGame && <button className="resume-game" disabled={!!intent} onClick={() => start("resume")}>
                  {intent === "resume" ? "Opening…" : "Resume game"}
                </button>}
                <button className={lastGame ? "new-game" : undefined} disabled={!!intent} onClick={() => start("new")}>
                  {intent === "new" ? "Starting game…" : lastGame ? "New game" : "Play now"}
                </button>
              </>
            )}
          </div>
          <aside className="offline-note" aria-label="Offline play">
            <svg width="20" height="22" viewBox="0 0 20 22" fill="none"
              stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" aria-hidden="true">
              <path d="M4 3.5Q4 2 5.5 2h9Q16 2 16 3.5V20l-6-4-6 4Z"/>
            </svg>
            <div>
              <strong role="status">{updateReady ? "Update ready" : ready && offline ? "Ready offline" : "Play offline"}</strong>
              {updateReady
                ? <button disabled={!!intent} onClick={() => window.location.reload()}>Reload to get the latest version</button>
                : ready && offline
                ? "Your one-time download is complete. Bookmark this page and reopen it in the same browser to play without Wi-Fi."
                : "Open this page once on Wi-Fi in your usual browser. The game downloads automatically. When it’s ready, bookmark this page."}
            </div>
          </aside>
          <div className="practice-status" role="status">
            {failed ? "The game couldn’t load. Check your connection and reload." :
              error || (!ready ? status || "Getting the game ready…" :
                intent ? "Setting up the table…" : null)}
          </div>
        </div>
        <div className="practice-help">
          <details>
            <summary>How to start</summary>
            <p>Opening a link from X? Use your regular browser outside private mode before bookmarking. Clearing site data removes your saves and the offline copy.</p>
            <p>When it’s your turn, choose an outlined corner for a settlement, then a dashed edge for a road. You’ll place two of each before rolling.</p>
            <p>Try to cover different resources and numbers. A 6 or 8 comes up more often than a 2 or 12.</p>
            <p>On a phone, tap <strong>Table</strong> for scores, costs and settings. Use <strong>Bot pace</strong> to speed up play or choose <strong>Manual</strong> to see one move at a time.</p>
          </details>
          <a href="./feedback.html" target="_blank" rel="noopener noreferrer">Give feedback</a>
        </div>
      </div>
    </div>
  );
}
