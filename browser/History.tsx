import {theft,exchange,type Deal,type Party} from "./Exchange";
import { useContext, useState } from "react";
import Drawer from "@mui/material/Drawer";
import { store } from "../store";
import ACTIONS from "../actions";
import type { Color, GameState, GameActionRecord } from "../utils/api.types";
import { playerKey } from "../utils/stateUtils";
import { humanizeActionRecord } from "../utils/promptUtils";
import { Costs, Piece, resources, recipes } from "./Pieces";
import { completedTrade, seatName } from "./Negotiation";
import { bundleText } from "./TradeComposer";

export function describe(game: GameState, record: GameActionRecord) {
  const [color, type, terms] = record[0];
  if (type==="BUILD_SETTLEMENT" || type==="BUILD_CITY") {
    const numbers=(game.adjacent_tiles[terms] ?? []).flatMap(tile=>tile.type==="RESOURCE_TILE" ? [tile.number] : []);
    return (type==="BUILD_CITY" ? "upgraded to a city" : "built a settlement")+
      (numbers.length ? " on "+numbers.sort((a,b)=>a-b).join(" / ") : "");
  }
  if (type==="BUILD_ROAD") return "built a road";
  if (type==="PLAY_ROAD_BUILDING") return "played Road Building";
  if (type==="PLAY_KNIGHT_CARD") return "played a Knight";
  if (type==="PLAY_MONOPOLY") return "played Monopoly for "+terms.toLowerCase();
  if (type==="PLAY_YEAR_OF_PLENTY") return "took "+terms.map(r=>r.toLowerCase()).join(" + ")+" with Year of Plenty";
  if (type==="COUNTER_TRADE" && terms) return "countered with "+bundleText(terms.slice(5,10))+" for "+bundleText(terms.slice(0,5));
  if (type==="END_TURN") return "ended the turn";
  if (type==="ROLL") return "rolled "+(record[1] as number[]).reduce((a,b)=>a+b,0);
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
  const setup:GameActionRecord[]=[];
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
    } else if (!turns.length && !beforeRoll.length && (type==="BUILD_ROAD" || type==="BUILD_SETTLEMENT")) {
      setup.push(record);
    } else {
      beforeRoll.push(record);
    }
  });
  return {turns:turns.reverse(),totals,beforeRoll,setup};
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

function TradeReceipt({deal,headline}:{deal:Deal;headline?:string}) {
  const party = (color:Party)=>color==="Bank" ? <strong>Bank</strong> : <Seat color={color}/>;
  const line = (from:Party,to:Party,counts:number[])=><div>
    {party(from)} <span>gave</span>
    <span className="sr-cost">{bundleText(counts)}</span>
    <span className="sent" aria-hidden="true">{counts.map((n,i)=>n>0 &&
      <b key={i} title={n+" "+resources[i].toLowerCase()}>{n}<Piece name={resources[i]}/></b>)}</span>
    <span>to</span> {party(to)}
  </div>;
  return <div className="trade-receipt" data-completed={!!headline}>
    {headline && <strong className="accepted-note">{headline}</strong>}
    {line(deal.from,deal.partner,deal.give)}
    {line(deal.partner,deal.from,deal.get)}
  </div>;
}

type Block = {start:number; records:GameActionRecord[]; free:boolean};

// Keep a proposal and its replies together. A counter is expressed in the
// original proposer's order, so reverse it when describing the responder.
export function groupActions(actions:GameActionRecord[]) {
  const blocks:Block[]=[];
  let freeRoads=0;
  actions.forEach((record,start)=>{
    const [actor,type]=record[0];
    const previous=blocks[blocks.length-1];
    const first=previous?.records[0][0];
    if (type==="PLAY_ROAD_BUILDING") freeRoads=2;
    const free=type==="BUILD_ROAD" && freeRoads>0;
    if (free) freeRoads--;
    if ((first?.[1]==="OFFER_TRADE" && ["COUNTER_TRADE","ACCEPT_TRADE","REJECT_TRADE","CANCEL_TRADE","CONFIRM_TRADE"].includes(type)) ||
        (type==="DISCARD_RESOURCE" && first?.[1]===type && first[0]===actor)) {
      previous.records.push(record);
    } else blocks.push({start,records:[record],free});
  });
  return blocks.reverse();
}

function EventList({game,actions,opening=false}:{game:GameState;actions:GameActionRecord[];opening?:boolean}) {
  return <>{groupActions(actions).map(({records,start,free})=>{
    const record=records[0];
    const [actor,type]=record[0];
    const last=records[records.length-1];
    const deal=exchange(last);
    const stolen=theft(record);
    const costIndex=["BUILD_ROAD","BUILD_SETTLEMENT","BUILD_CITY","BUY_DEVELOPMENT_CARD"].indexOf(type);
    const cost=costIndex>=0 && !opening && !free ? recipes[costIndex][1] : null;
    const reply=records.length>1 && type==="OFFER_TRADE";
    return <div className="activity-row" key={start}>
      {deal ? <TradeReceipt deal={deal} headline={completedTrade(records)}/> : stolen ? <StealResult event={stolen}/> :
        <div className="activity-action">
          <span><Seat color={actor}/> {type==="DISCARD_RESOURCE" ?
            "discarded "+records.length+(records.length===1?" card":" cards") :
            free ? "built a free road" : describe(game,record)}</span>
          {cost && <span className="activity-cost" title={"Spent "+bundleText(cost)}>
            <span className="sr-cost">Spent {bundleText(cost)}</span>
            {cost.map((n,i)=>Array.from({length:n},(_,j)=>
              <Piece key={i+"-"+j} name={resources[i]}/>))}
          </span>}
        </div>}
      {reply && <details>
        <summary>{deal ? "Offer and replies" : last[0][1]==="CANCEL_TRADE" ? "Offer cancelled" :
          records.length===game.colors.length && records.slice(1).every(r=>r[0][1]==="REJECT_TRADE") ?
            "All declined" : seatName(last[0][0])+" "+describe(game,last)}</summary>
        {records.slice(deal?0:1,deal?-1:undefined).map((r,i)=>
          <p key={i}><Seat color={r[0][0]}/> {describe(game,r)}</p>)}
      </details>}
    </div>;
  })}</>;
}

function LiveTurns({game,limit}:{game:GameState;limit?:number}) {
  const {turns,beforeRoll,setup}=turnLog(game);
  const visible=turns.slice(0,limit);
  return <>
    {!!beforeRoll.length && <div className="turn-entry">
      <small>Turn {turns.length+1} · Before the roll</small>
      <EventList game={game} actions={beforeRoll}/>
    </div>}
    {visible.map(turn=><div className="turn-entry" key={turn.move}>
      <Payout turn={turn} game={game}/>
    </div>)}
    {visible.length===turns.length && !!setup.length && <div className="turn-entry">
      <small>Opening placements</small>
      <EventList game={game} actions={setup} opening/>
    </div>}
  </>;
}

function Payout({turn,game}: {turn:Turn;game:GameState}) {
  const entries = Object.entries(turn.paid ?? {}).filter(([,counts])=>counts.some(n=>n>0)).sort(([a],[b])=>Number(b==="RED")-Number(a==="RED"));
  return <>
    <div className="roll-line">
      <Seat color={turn.roller}/> rolled <b>{turn.sum}</b><small>Turn {turn.number}</small>
    </div>
    <EventList game={game} actions={turn.actions}/>
    {!!entries.length && !!turn.actions.length && <div className="payout-caption">From the roll</div>}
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
  if (!game.action_records.length) return <Costs/>;
  return <section className="turn-panel">
    <div className="log-switch">
      <button aria-pressed={!costs} onClick={()=>setCosts(false)}>Turn log</button>
      <button aria-pressed={costs} onClick={()=>setCosts(true)}>Build costs</button>
      {!costs && <button className="expand-log" onClick={()=>dispatch({type:ACTIONS.SET_LEFT_DRAWER_OPENED,data:true})}>All turns</button>}
    </div>
    {costs ? <Costs/> : <div className="recent-turns" tabIndex={0} aria-label="Recent activity">
      <LiveTurns game={game} limit={8}/>
    </div>}
  </section>;
}

function TurnDashboard({game}:{game:GameState}) {
  const {turns,totals} = turnLog(game);
  if (!game.action_records.length) return <p>Moves will appear here as you play.</p>;
  return <section className="turn-dashboard">
    {!!turns.length && <details className="roll-totals"><summary>Resources from rolls</summary>
    <table aria-label="Total resources collected from dice rolls">
      <thead><tr><th>Player</th>{resources.map(r=><th key={r} title={r.toLowerCase()}>
        <span className="sr-cost">{r.toLowerCase()}</span><Piece name={r}/></th>)}<th>All</th></tr></thead>
      <tbody>{Array.from(totals,([color,counts]) => <tr key={color}>
        <th scope="row"><Seat color={color}/></th>
        {counts.map((n,i)=><td key={i}>{n || "–"}</td>)}<td><b>{counts.reduce((a,b)=>a+b,0)}</b></td>
      </tr>)}</tbody>
    </table>
    </details>}
    <LiveTurns game={game}/>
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
      <strong>Turn {turn.number}</strong>{turn.actions.slice().reverse().map((record,i)=>{
        const deal=exchange(record);
        return deal && <TradeReceipt key={i} deal={deal}/>;
      })}
    </div>)}
  </section>;
}

export function LatestMove({game,compact=false}:{game:GameState;compact?:boolean}) {
  const {dispatch}=useContext(store);
  const record=game.action_records[game.action_records.length-1];
  if (!record) return null;
  const [actor,type]=record[0];
  const totals=type==="ROLL" ? Object.entries(game.roll_payouts?.[game.action_records.length] ?? {})
    .map(([color,counts])=>({color:color as Color,n:counts.reduce((a,b)=>a+b,0)})).filter(x=>x.n) : [];
  const earlier=game.action_records[game.action_records.length-2];
  return <button type="button" className="latest-move" onClick={()=>dispatch({type:ACTIONS.SET_LEFT_DRAWER_OPENED,data:true})}>
    <span aria-live="polite" aria-atomic="true">{!compact ? <><Seat color={actor}/> {describe(game,record)}</> : totals.length ? "Collected" :
        earlier ? <>Previously · <Seat color={earlier[0][0]}/> {describe(game,earlier)}</> : "Opening placements"}
      {totals.map(({color,n})=><span key={color} className="mini-paid" title={seatName(color)+" +"+n}>
        <i aria-hidden="true" className={"house "+color}/><span className="sr-cost">{seatName(color)} received </span>+{n}</span>)}
    </span>
    <span aria-hidden="true">›</span>
  </button>;
}
