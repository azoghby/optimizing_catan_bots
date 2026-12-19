import {theft,exchange,type Deal,type Party} from "./Exchange";
import { useContext, useState } from "react";
import Drawer from "@mui/material/Drawer";
import { store } from "../store";
import ACTIONS from "../actions";
import type { Color, GameState, GameActionRecord } from "../utils/api.types";
import { playerKey } from "../utils/stateUtils";
import { humanizeActionRecord } from "../utils/promptUtils";
import { Costs, Piece, resources } from "./Pieces";
import { seatName } from "./Negotiation";
import { bundleText } from "./TradeComposer";

export function describe(game: GameState, record: GameActionRecord) {
  const [color, type, terms] = record[0];
  if (type === "BUY_DEVELOPMENT_CARD") return "bought a development card";
  if (type === "MARITIME_TRADE") {
    const deal = exchange(record)!;
    return "traded "+bundleText(deal.give)+" for "+bundleText(deal.get)+" with the bank";
  }
  if (type === "MOVE_ROBBER") {
    const tile = game.tiles.find(t=>String(t.coordinate) === String(terms[0]))?.tile;
    const destination = tile?.type === "RESOURCE_TILE" ? tile.resource.toLowerCase()+" ("+tile.number+")" : "the desert";
    const victim = terms[1];
    const resource = theft(record)?.resource;
    const stolen = resource ? "1 "+resource.toLowerCase() : "a card";
    return "moved the robber to "+destination+(victim ? " and stole "+stolen+" from "+
      (victim === "RED" ? "you" : victim[0]+victim.slice(1).toLowerCase()) : "");
  }
  if (type === "DISCARD_RESOURCE" && !record[1]) return "discarded a card";
  if (type === "OFFER_TRADE" && terms) {
    return "offered " + bundleText(terms.slice(0,5)) + " for " + bundleText(terms.slice(5,10));
  }
  if (type === "ACCEPT_TRADE") return "accepted the offer";
  if (type === "REJECT_TRADE") return "declined the offer";
  if (type === "CANCEL_TRADE") return "cancelled the offer";
  if (type === "CONFIRM_TRADE" && terms) {
    const partner = String(terms[10]);
    return "traded "+bundleText(terms.slice(0,5))+" for "+bundleText(terms.slice(5,10))+
      " with "+(partner === "RED" ? "you" : partner[0]+partner.slice(1).toLowerCase());
  }
  const text = humanizeActionRecord(game, record);
  return text.replace(/^(BOT|YOU) /,"").replace(color+" ","").replace(/^· /,"").toLowerCase();
}

type Turn = {
  number: number;
  move: number;
  roller: Color;
  sum: number;
  paid: Partial<Record<Color,number[]>> | undefined;
  actions: GameActionRecord[];
};

export function turnLog(game: GameState) {
  const turns: Turn[] = [];
  const order = game.colors.slice().sort((a,b)=>Number(b==="RED")-Number(a==="RED"));
  const totals = new Map(order.map(color => [color, resources.map(()=>0)]));
  let active: Turn | undefined;
  let beforeRoll: GameActionRecord[] = [];
  game.action_records.forEach((record,index) => {
    const [color,type] = record[0];
    if (type === "END_TURN") {
      active = undefined;
      beforeRoll = [];
    } else if (type === "ROLL") {
      const [a,b] = record[1] as [number,number];
      const paid = game.roll_payouts?.[index+1];
      active = {number:turns.length+1,move:index+1,roller:color,sum:a+b,paid,actions:beforeRoll};
      turns.push(active);
      beforeRoll = [];
      for (const [seat,counts] of totals) {
        counts.forEach((_,i) => counts[i] += paid?.[seat]?.[i] ?? 0);
      }
    } else if (active) {
      active.actions.push(record);
    } else if (turns.length || type === "PLAY_KNIGHT_CARD" || beforeRoll.length) {
      beforeRoll.push(record);
    }
  });
  return {turns:turns.reverse(),totals,pending:beforeRoll.map(theft).find(Boolean)};
}

function Seat({color}: {color:Color}) {
  return <span className="log-seat"><i className={color} aria-hidden="true"/>{seatName(color)}</span>;
}

export function StealResult({event}:{event:NonNullable<ReturnType<typeof theft>>}) {
  const {thief,victim,resource}=event;
  return <strong className="steal-result">{seatName(thief)} stole
    {resource ? <b><Piece name={resource}/>1 {resource.toLowerCase()}</b> : " a card"}
    {" from "}{victim==="RED" ? "you" : seatName(victim)}
  </strong>;
}

function TradeReceipt({deal}:{deal:Deal}) {
  const party = (color:Party)=>color==="Bank" ? <strong>Bank</strong> : <Seat color={color}/>;
  const line = (from:Party,to:Party,counts:number[])=><div>
    {party(from)} <span>gave</span>
    <span className="sr-cost">{bundleText(counts)}</span>
    <span className="sent" aria-hidden="true">{counts.map((n,i)=>n>0 &&
      <b key={i} title={n+" "+resources[i].toLowerCase()}>{n}<Piece name={resources[i]}/></b>)}</span>
    <span>to</span> {party(to)}
  </div>;
  return <div className="trade-receipt">
    {line(deal.from,deal.partner,deal.give)}
    {line(deal.partner,deal.from,deal.get)}
  </div>;
}

function receipts(turn:Turn,tradesOnly=false) {
  return turn.actions.slice().reverse().map((record,i)=>{
    const event=theft(record);
    if (event && !tradesOnly) return <StealResult key={turn.actions.length-i} event={event}/>;
    const deal=exchange(record);
    return deal && <TradeReceipt key={turn.actions.length-i} deal={deal}/>;
  });
}

function Payout({turn}: {turn:Turn}) {
  const entries = Object.entries(turn.paid ?? {}).filter(([,counts])=>counts.some(n=>n>0)).sort(([a],[b])=>Number(b==="RED")-Number(a==="RED"));
  return <>
    <div className="roll-line">
      <Seat color={turn.roller}/> rolled <b>{turn.sum}</b><small>Turn {turn.number}</small>
    </div>
    {receipts(turn)}
    {entries.map(([seat,counts]) => <div className="paid-line" key={seat}>
      <Seat color={seat as Color}/>
      <span className="sr-cost">received {bundleText(counts)}</span>
      {counts.map((n,i) => n > 0 && <span key={i} className="gain" aria-hidden="true"
        title={n+" "+resources[i].toLowerCase()}><Piece name={resources[i]}/>+{n}</span>)}
    </div>)}
  </>;
}

export function TurnPanel({game}: {game:GameState}) {
  const {dispatch} = useContext(store);
  const [costs,setCosts] = useState(false);
  const {turns,pending} = turnLog(game);
  if (!turns.length) return <Costs/>;
  return <section className="turn-panel">
    <div className="log-switch">
      <button aria-pressed={!costs} onClick={()=>setCosts(false)}>Turn log</button>
      <button aria-pressed={costs} onClick={()=>setCosts(true)}>Build costs</button>
      {!costs && <button className="expand-log" onClick={()=>dispatch({type:ACTIONS.SET_LEFT_DRAWER_OPENED,data:true})}>All turns</button>}
    </div>
    {costs ? <Costs/> : <div className="recent-turns" key={turns[0].move} tabIndex={0} aria-label="Recent rolls">
      {pending && <StealResult event={pending}/>}
      {turns.slice(0,8).map(turn => <div className="turn-entry" key={turn.move}><Payout turn={turn}/></div>)}
    </div>}
  </section>;
}

function TurnDashboard({game}:{game:GameState}) {
  const {turns,totals,pending} = turnLog(game);
  if (!turns.length) return <p>After the first roll, you’ll see who collected each resource here.</p>;
  return <section className="turn-dashboard">
    <h3>Resources from rolls</h3>
    <table aria-label="Total resources collected from dice rolls">
      <thead><tr><th>Player</th>{resources.map(r=><th key={r} title={r.toLowerCase()}>
        <span className="sr-cost">{r.toLowerCase()}</span><Piece name={r}/></th>)}<th>All</th></tr></thead>
      <tbody>{Array.from(totals,([color,counts]) => <tr key={color}>
        <th scope="row"><Seat color={color}/></th>
        {counts.map((n,i)=><td key={i}>{n || "–"}</td>)}<td><b>{counts.reduce((a,b)=>a+b,0)}</b></td>
      </tr>)}</tbody>
    </table>
    <h3>Turn by turn</h3>
    {pending && <StealResult event={pending}/>}
    {turns.map(turn => <div className="turn-entry" key={turn.move}>
      <Payout turn={turn}/>
      {!!turn.actions.length && <details><summary>{turn.actions.length} {turn.actions.length === 1 ? "move" : "moves"}</summary>
        {turn.actions.map((record,i)=><p key={i}><Seat color={record[0][0]}/> {describe(game,record)}</p>)}
      </details>}
    </div>)}
  </section>;
}

export default function History({game}: {game:GameState}) {
  const {state, dispatch} = useContext(store);
  const [tab,setTab] = useState("turns");
  const close = () => { setTab("turns"); dispatch({type:ACTIONS.SET_LEFT_DRAWER_OPENED, data:false}) };
  const cards = ["KNIGHT","ROAD_BUILDING","YEAR_OF_PLENTY","MONOPOLY","VICTORY_POINT"].flatMap(name => {
    const count = game.player_state[playerKey(game,"RED")+"_"+name+"_IN_HAND"];
    return count ? [count+" × "+name.replaceAll("_"," ").toLowerCase()] : [];
  });
  return <Drawer className="table-history" anchor="left" open={state.isLeftDrawerOpen} onClose={close}>
    <header><div className="log-switch">
      <button aria-pressed={tab==="turns"} onClick={()=>setTab("turns")}>Turn log</button>
      <button aria-pressed={tab==="trades"} onClick={()=>setTab("trades")}>Trades</button>
      <button aria-pressed={tab==="moves"} onClick={()=>setTab("moves")}>All moves</button>
    </div><button onClick={close}>Close</button></header>
    {tab==="turns" ? <TurnDashboard game={game}/> : tab==="trades" ? <TradeHistory game={game}/> : <>
    <table>
      <thead><tr><th>Player</th><th>Road length</th><th>Knights played</th></tr></thead>
      <tbody>{game.colors.map(color => {
        const key = playerKey(game,color)+"_";
        const value = (field:string) => game.player_state[key+field];
        return <tr key={color}>
          <th>{color === "RED" ? "You" : color.toLowerCase()}</th>
          <td>{value("LONGEST_ROAD_LENGTH")}{value("HAS_ROAD") ? " · Longest" : ""}</td>
          <td>{value("PLAYED_KNIGHT")}{value("HAS_ARMY") ? " · Largest" : ""}</td>
        </tr>;
      })}</tbody>
    </table>
    <h3>Your development cards</h3>
    <p>{cards.join(", ") || "No cards yet"}</p>
    <h3>Latest moves</h3>
    {!game.action_records.length && <p>Moves will appear here as you play.</p>}
    <ol reversed>{game.action_records.slice().reverse().map((record,i) => {
      const color = record[0][0];
      return <li key={game.state_index-i}><strong>{color === "RED" ? "Red" : color.toLowerCase()}</strong> {describe(game,record)}</li>;
    })}</ol>
    </>}
  </Drawer>;
}

function TradeHistory({game}:{game:GameState}) {
  const trades = turnLog(game).turns.filter(t=>t.actions.some(exchange));
  return <section aria-label="Completed trades">
    {!trades.length && <p>Completed trades with players and the bank will appear here.</p>}
    {trades.map(turn=><div className="turn-entry" key={turn.move}>
      <strong>Turn {turn.number}</strong>{receipts(turn,true)}
    </div>)}
  </section>;
}
