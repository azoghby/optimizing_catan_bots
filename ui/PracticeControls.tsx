import { useCallback, useEffect, useRef, useState } from "react";
import { getState, postAction } from "../utils/apiClient";
import type { GameState } from "../utils/api.types";
import { humanizeActionRecord } from "../utils/promptUtils";
import { bundleText } from "./TradeComposer";

import TableScores from "./TableScores";
import MoveBookmarks from "./MoveBookmarks";

const delays = { Normal: 300, Slow: 3000, Manual: 0 };
type Pace = keyof typeof delays;

function lastMove(state: GameState) {
  const record = state.action_records[state.action_records.length - 1];
  if (!record) return "";
  const [color, type, terms] = record[0];
  if (type === "OFFER_TRADE" && terms)
    return color + " offered " + bundleText(terms.slice(0,5)) + " for " + bundleText(terms.slice(5,10));
  if (type === "DISCARD_RESOURCE" && !record[1]) return color + " discarded a card";
  return humanizeActionRecord(state, record).replace(/^BOT/,color);
}

export default function PracticeControls({state, update}: {state: GameState; update: (s: GameState) => void}) {
  const [pace, setPace] = useState<Pace>(() => {
    const saved = localStorage.getItem("winter-pace");
    return saved === "Normal" || saved === "Manual" ? saved : "Slow";
  });
  const busy = useRef(false);
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const active = !state.winning_color && state.bot_colors.includes(state.current_color);
  const advance = useCallback(async () => {
    if (!active || busy.current) return;
    busy.current = true;
    setPending(true);
    try {
      // After an interrupted request, read the saved move before advancing again.
      update(failed ? await getState(state.game.id) : await postAction(state.game.id));
      setFailed(false);
    } catch {
      setFailed(true);
    } finally {
      busy.current = false;
      setPending(false);
    }
  }, [active, failed, state, update]);

  useEffect(() => {
    if (!active || failed || pace === "Manual") return;
    const timer = window.setTimeout(advance, delays[pace]);
    return () => window.clearTimeout(timer);
  }, [advance, active, failed, pace]);

  return <section className="practice-controls" aria-label="Practice controls">
    <TableScores state={state} />
    <label>Bot pace <select value={pace} onChange={e => {
      const next = e.target.value as Pace;
      localStorage.setItem("winter-pace", next);
      setPace(next);
    }}>{Object.keys(delays).map(p => <option key={p}>{p}</option>)}</select></label>
    {(pace === "Manual" || failed) && <button disabled={!active || pending} onClick={advance}>
      {failed ? "Reload move" : "Next bot move"}</button>}
    <span role="status">{failed ? "Couldn’t load the move." : lastMove(state)}</span>
    <MoveBookmarks key={state.game.id} game={state.game.id} move={state.state_index} />
  </section>;
}
