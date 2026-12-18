import { useEffect, useRef, useState } from "react";
import type { Color, GameState } from "../utils/api.types";
import { turnLog } from "./History";
import { Piece, resources } from "./Pieces";
import { seatName } from "./Negotiation";
import Analysis from "./Analysis";
import "./Recap.css";

export function recap(game: GameState) {
  const { turns, totals } = turnLog(game);
  const rolls = Array.from({length:11}, (_,i) => ({
    sum:i+2, count:0, expected:turns.length*(6-Math.abs(5-i))/36,
    payouts:new Map(game.colors.map(c => [c, resources.map(()=>0)])),
  }));
  for (const turn of turns) {
    const roll = rolls[turn.sum-2];
    roll.count++;
    for (const [color, cards] of roll.payouts) {
      cards.forEach((_,i) => cards[i] += turn.paid?.[color]?.[i] ?? 0);
    }
  }
  const seats = game.colors.map(color => ({
    color, points:game.final_points?.[color] ?? (color === game.winning_color ? game.winner_points : undefined),
    trades:0, bank:0, discarded:0,
  }));
  for (const [[actor,kind,terms]] of game.action_records) {
    for (const seat of seats) {
      if (kind === "CONFIRM_TRADE" && (actor === seat.color || terms?.[10] === seat.color)) seat.trades++;
      if (actor !== seat.color) continue;
      if (kind === "MARITIME_TRADE") seat.bank++;
      if (kind === "DISCARD_RESOURCE") seat.discarded++;
    }
  }
  seats.sort((a,b) => (b.points ?? -1)-(a.points ?? -1));
  return {seats, rolls, totals, count:turns.length};
}

export default function Recap({game}: {game:GameState}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const [analysis, analyze] = useState(false);
  const [selected, select] = useState<number|null>(null);
  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    el.querySelector("h2")?.focus();
    return () => el.close();
  }, []);
  const {seats, rolls, totals, count} = recap(game);
  const peak = Math.max(1, ...rolls.map(r=>Math.max(r.count,r.expected)));
  const current = selected === null ? undefined : rolls[selected-2];
  const payouts = current?.payouts ?? totals;
  const winner = game.winning_color!;
  const seat = (color:Color) => <th scope="row"><i className={"house "+color}/>{seatName(color)}</th>;
  return <>
    <button ref={trigger} aria-haspopup="dialog" onClick={()=>dialog.current?.showModal()}>Game recap</button>
    <dialog className="recap" ref={dialog} aria-labelledby="recap-title" onClose={()=>trigger.current?.focus()}>
      <header>
        <div><h2 id="recap-title" tabIndex={-1}>{winner === "RED" ? "You won" : seatName(winner)+" won"}</h2>
          <div>{game.winner_points} points · {count} rolls{game.seat_control?.assisted === "yes" && " · Red had bot help"}</div>
        </div>
        <button onClick={()=>dialog.current?.close()}>View board</button>
      </header>
      <div className="recap-tabs" role="group" aria-label="Postgame view">
        <button aria-pressed={!analysis} onClick={()=>analyze(false)}>Summary</button>
        <button aria-pressed={analysis} onClick={()=>analyze(true)}>Analysis</button>
      </div>
      {analysis ? <Analysis id={game.game.id}/> : <div className="recap-body">
        <table aria-label="Final standings">
          <thead><tr><th>Player</th><th>Points</th><th>Trades</th><th>Bank</th><th>Discards</th></tr></thead>
          <tbody>{seats.map(s=><tr key={s.color}>{seat(s.color)}<td><b>{s.points ?? "–"}</b></td>
            <td>{s.trades}</td><td>{s.bank}</td><td>{s.discarded}</td></tr>)}</tbody>
        </table>
        <p>Trades count completed player deals. Bank includes ports.</p>
        <section>
          <div className="recap-heading"><h3>Dice rolls</h3><span>Expected rolls</span></div>
          <div className="recap-chart" role="group" aria-label="Filter resources by dice total">
            {rolls.map(r=><button key={r.sum} aria-pressed={selected===r.sum}
              aria-label={r.sum+" rolled "+r.count+" times, expected "+r.expected.toFixed(1)}
              onClick={()=>select(selected === r.sum ? null : r.sum)}>
              <span className="recap-track">
                <b>{r.count}</b>
                <span style={{height:100*r.count/peak+"%"}}/>
                <i style={{bottom:100*r.expected/peak+"%"}}/>
              </span>
              <strong>{r.sum}</strong>
            </button>)}
          </div>
          <p aria-live="polite">{current ?
            "Rolled "+current.sum+" on "+current.count+" of "+count+" rolls. Expected "+current.expected.toFixed(1)+"." :
            "Select a number to see who collected cards."}</p>
        </section>
        <section>
          <div className="recap-heading"><h3>{current ? "Cards on a "+current.sum : "Cards from rolls"}</h3>
            {current && <button onClick={()=>select(null)}>All rolls</button>}</div>
          <table aria-label="Resource cards collected from dice rolls">
            <thead><tr><th>Player</th>{resources.map(r=><th key={r} aria-label={r} title={r.toLowerCase()}><Piece name={r}/></th>)}<th>Total</th></tr></thead>
            <tbody>{seats.map(({color})=>{
              const cards = payouts.get(color)!;
              return <tr key={color}>{seat(color)}{cards.map((n,i)=><td key={i}>{n}</td>)}
                <td><b>{cards.reduce((a,b)=>a+b,0)}</b></td></tr>;
            })}</tbody>
          </table>
        </section>
      </div>}
    </dialog>
  </>;
}
