import {theft,exchange,resources,type Deal,type Party} from "./Exchange";

import {createContext, useContext, useEffect, useRef, useState, type ReactNode} from "react";
import type {Color, GameState, TileCoordinate} from "../utils/api.types";
import {playerKey} from "../utils/stateUtils";

type Flight = {resource:string; tile?:string; from?:Party; to:Party};

export function production(before:GameState, game:GameState) {
  const i = game.action_records.length-1;
  const record = game.action_records[i];
  if (before.game.id !== game.game.id || before.action_records.length !== i ||
      record?.[0][1] !== "ROLL") return null;
  const [a,b] = record[1] as [number,number];
  const tiles = new Set<string>();
  const gains = new Map<string,number>();
  const sources = new Map<string,string[]>();
  const flights:Flight[]=[];
  const yields = new Map<number,Color[]>();
  for (const node of Object.values(game.nodes)) {
    if (!node.color || !node.building) continue;
    for (const adjacent of game.adjacent_tiles[node.id] ?? []) {
      if (adjacent.type !== "RESOURCE_TILE") continue;
      const owners = yields.get(adjacent.id) ?? [];
      owners.push(node.color);
      if (node.building==="CITY") owners.push(node.color);
      yields.set(adjacent.id,owners);
    }
  }
  for (const {coordinate,tile} of game.tiles) {
    if (tile.type !== "RESOURCE_TILE" || tile.number !== a+b ||
        String(coordinate) === String(game.robber_coordinate)) continue;
    tiles.add(String(coordinate));
    const field = playerKey(game,"RED")+"_"+tile.resource+"_IN_HAND";
    gains.set(tile.resource, Math.max(0, (game.player_state[field] ?? 0)-(before.player_state[field] ?? 0)));
    const resource = tile.resource;
    for (const to of yields.get(tile.id) ?? []) {
      const limit = to==="RED" ? gains.get(resource)! :
        game.roll_payouts?.[i+1]?.[to]?.[resources.indexOf(resource)] ?? 0;
      if (flights.filter(f=>f.to===to && f.resource===resource).length >= limit) continue;
      flights.push({to,resource,tile:String(coordinate)});
      if (to==="RED") sources.set(resource,[...(sources.get(resource) ?? []),String(coordinate)]);
    }
  }
  return {i,tiles,gains,sources,flights,seven:a+b === 7};
}

export function tradeFlights({from,partner,give,get}:Deal):Flight[] {
  const send = (a:Party,b:Party,counts:number[])=>resources.flatMap((resource,i)=>
    Array.from({length:counts[i]},()=>({resource,from:a,to:b})));
  return [...send(from,partner,give),...send(partner,from,get)];
}

// Measure after the board commits. Travel outside the clipped zoom surface.
function dealCards(flights:Flight[]) {
  if (!flights.length || !Element.prototype.animate || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
  const cleanup:Array<()=>void>=[];
  let bank:HTMLElement|undefined;
  function target(seat:Party,icon:Element) {
    if (seat==="RED") return icon;
    if (seat==="Bank") {
      if (!bank) {
        const board=document.querySelector(".board-container")?.getBoundingClientRect();
        if (!board) return;
        bank=document.createElement("div");
        bank.className="flight-bank";
        bank.textContent="Bank";
        bank.style.left=board.left+14+"px";
        bank.style.top=board.top+board.height/2+"px";
        document.body.append(bank);
        cleanup.push(()=>bank?.remove());
      }
      return bank;
    }
    return Array.from(document.querySelectorAll('.table-scores [data-seat="'+seat+'"] i')).reverse().find(el=>{
      const rect=el.getBoundingClientRect();
      return rect.width && rect.top>=0 && rect.bottom<=innerHeight;
    });
  }
  flights.forEach(({resource,tile,from,to},index)=>{
    const hidden=resource==="UNKNOWN";
    const icon = document.querySelector(hidden ? ".rack" : ".rack .stock-"+resource+" .piece");
    if (!icon) return;
    const origin = from ? target(from,icon) : document.querySelector('[data-harvest="'+tile+'"]');
    const dest = target(to,icon);
    const start=origin?.getBoundingClientRect(), end=dest?.getBoundingClientRect();
    if (!start?.width || !end?.width || !dest) return;
    const card = document.createElement("div");
    card.className="dealt-card stock-"+resource;
    card.dataset.recipient=to;
    card.setAttribute("aria-hidden","true");
    if (!hidden) card.append(icon.cloneNode(true));
    document.body.append(card);
    const x=start.left+start.width/2, y=start.top+start.height/2;
    const dx=end.left+end.width/2-x, dy=end.top+end.height/2-y;
    const length=Math.max(1,Math.hypot(dx,dy));
    const bend=from ? Math.min(68,length*.48) : 0;
    const pose=(t:number,arc:number,size:number,tilt:number)=>
      'translate3d('+(x+dx*t-dy/length*bend*arc)+'px,'+
      (y+dy*t+(from ? dx/length*bend : -52)*arc)+'px,0) translate(-50%,-50%) rotate('+tilt+'deg) scale('+size+')';
    const delay=(from ? 90 : 500)+Math.min(550,index*100);
    const motion=card.animate([
      {transform:pose(0,0,.32,0),opacity:0},
      {transform:pose(.05,.55,.91,-8),opacity:1,offset:.2},
      {transform:pose(.48,1,1,5),opacity:1,offset:.55},
      {transform:pose(.98,.05,.62,0),opacity:1,offset:.92},
      {transform:pose(1,0,.25,0),opacity:0},
    ],{delay,duration:740,fill:"both"});
    motion.onfinish=()=>card.remove();
    const ping=dest.animate([{transform:"scale(1)"},{transform:"scale(1.35)"},{transform:"scale(1)"}],{delay:delay+655,duration:260});
    cleanup.push(()=>{motion.cancel();ping.cancel();card.remove()});
  });
  const timer=window.setTimeout(clear,2000);
  function clear() {
    window.clearTimeout(timer);
    window.removeEventListener("resize",clear);
    cleanup.splice(0).forEach(stop=>stop());
  }
  window.addEventListener("resize",clear);
  return clear;
}

const Production = createContext<ReturnType<typeof production>>(null);
export function RollFeedback({game,children,replay=false}: {game:GameState; replay?:boolean; children:ReactNode}) {
  const previous = useRef(game);
  const [transfers,setTransfers]=useState<Flight[]>([]);
  useEffect(()=>dealCards(transfers),[transfers]);
  const [pulse,setPulse] = useState<ReturnType<typeof production>>(null);
  useEffect(()=>{
    const before=previous.current;
    const result = replay ? null : production(before,game);
    const records=game.action_records;
    if (!replay && game.game.id===before.game.id && records.length===before.action_records.length+1) {
      const deal=exchange(records[records.length-1]);
      const stolen=theft(records[records.length-1]);
      if (deal) setTransfers(tradeFlights(deal));
      if (stolen) setTransfers([{from:stolen.victim,to:stolen.thief,resource:stolen.resource ?? "UNKNOWN"}]);
    }
    if (replay || game.game.id!==before.game.id || records.length<before.action_records.length) setTransfers([]);
    if (replay || result || game.action_records[game.action_records.length-1]?.[0][1] === "MOVE_ROBBER" ||
        game.game.id !== previous.current.game.id ||
        game.action_records.length < previous.current.action_records.length) setPulse(result);
    previous.current = game;
  },[game,replay]);
  useEffect(()=>{
    if (!pulse) return;
    const stop = dealCards(pulse.flights);
    const timer = window.setTimeout(()=>setPulse(null),2600);
    return ()=>{stop?.(); window.clearTimeout(timer)};
  },[pulse]);
  return <Production.Provider value={pulse}>{children}</Production.Provider>;
}

export function useSevenRoll() {
  return useContext(Production)?.seven ?? false;
}

export function TilePing({coordinate}:{coordinate:TileCoordinate}) {
  const pulse = useContext(Production);
  return pulse?.tiles.has(String(coordinate)) ?
    <i key={pulse.i} aria-hidden="true" className="tile-ping" data-harvest={String(coordinate)}/> : null;
}

export function CardPing({resource}:{resource:string}) {
  const pulse = useContext(Production);
  const n = pulse?.gains.get(resource);
  if (!pulse || !n) return null;
  return <i key={pulse.i} className="card-ping" role="status">
    <em aria-label={n+" "+resource.toLowerCase()+" received"}>+{n}</em>
  </i>;
}
