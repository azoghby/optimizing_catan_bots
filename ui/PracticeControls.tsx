import { useCallback, useEffect, useRef, useState } from "react";
import { API_URL } from "../configuration";
import { getState, postAction } from "../utils/apiClient";
import type { GameState } from "../utils/api.types";
import { humanizeActionRecord } from "../utils/promptUtils";
import { bundleText } from "./TradeComposer";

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
  const delegated = state.seat_control?.controller === "v_17";
  const active = !state.winning_color && (delegated || state.bot_colors.includes(state.current_color));
  const singleHuman = state.colors.filter(c => !state.bot_colors.includes(c)).length === 1;
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  const run = useCallback(async (switchSeat = false) => {
    if (busy.current || (!switchSeat && !active && !failed)) return;
    busy.current = true;
    setPending(true);
    const id = state.game.id;
    try {
      let next: GameState;
      if (failed) {
        // A lost response may already have changed the seat or made the move.
        next = await getState(id);
      } else if (switchSeat || delegated) {
        const url = API_URL + "/api/games/" + encodeURIComponent(id) + "/controller";
        const response = await fetch(switchSeat ? url : url + "/step", {
          method: switchSeat ? "PUT" : "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            state_index: state.state_index,
            revision: state.seat_control?.revision ?? 0,
            controller: switchSeat ? (delegated ? "human" : "v_17") : undefined,
          }),
        });
        if (!response.ok) throw Error();
        next = await getState(id);
      } else {
        next = await postAction(id);
      }
      if (mounted.current) {
        update(next);
        setFailed(false);
      }
    } catch {
      setFailed(true);
    } finally {
      busy.current = false;
      setPending(false);
    }
  }, [active, delegated, failed, state, update]);

  useEffect(() => {
    if (!active || pending || failed || pace === "Manual") return;
    const timer = window.setTimeout(() => run(), delays[pace]);
    return () => window.clearTimeout(timer);
  }, [run, active, pending, failed, pace]);

  return <section className="practice-controls" aria-label="Practice controls">
    {singleHuman && !state.winning_color && <div className="seat-control">
      <strong>{delegated ? "v_17 plays your seat" : "Your seat"}</strong>
      <button disabled={pending || failed} onClick={() => run(true)}>
        {delegated ? "Take back" : "Let v_17 play"}
      </button>
    </div>}
    <label>Bot pace <select value={pace} onChange={e => {
      const next = e.target.value as Pace;
      localStorage.setItem("winter-pace", next);
      setPace(next);
    }}>{Object.keys(delays).map(p => <option key={p}>{p}</option>)}</select></label>
    {(pace === "Manual" || failed) && <button disabled={(!active && !failed) || pending} onClick={() => run()}>
      {failed ? "Reload move" : "Next bot move"}</button>}
    <span role="status">{failed ? "Couldn’t sync the game. Reload to check your seat." : lastMove(state)}</span>
    <MoveBookmarks key={state.game.id} game={state.game.id} move={state.state_index} />
  </section>;
}
