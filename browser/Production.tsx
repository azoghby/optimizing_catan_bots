import {createContext, useContext, useEffect, useRef, useState, type ReactNode} from "react";
import type {GameState, TileCoordinate} from "../utils/api.types";
import {playerKey} from "../utils/stateUtils";

export function production(before:GameState, game:GameState) {
  const i = game.action_records.length-1;
  const record = game.action_records[i];
  if (before.game.id !== game.game.id || before.action_records.length !== i ||
      record?.[0][1] !== "ROLL") return null;
  const [a,b] = record[1] as [number,number];
  const tiles = new Set<string>();
  const gains = new Map<string,number>();
  const sources = new Map<string,string[]>();
  const yields = new Map<number,number>();
  for (const node of Object.values(game.nodes)) {
    if (node.color !== "RED" || !node.building) continue;
    for (const adjacent of game.adjacent_tiles[node.id] ?? []) {
      if (adjacent.type !== "RESOURCE_TILE") continue;
      yields.set(adjacent.id, (yields.get(adjacent.id) ?? 0) + (node.building === "CITY" ? 2 : 1));
    }
  }
  for (const {coordinate,tile} of game.tiles) {
    if (tile.type !== "RESOURCE_TILE" || tile.number !== a+b ||
        String(coordinate) === String(game.robber_coordinate)) continue;
    tiles.add(String(coordinate));
    const field = playerKey(game,"RED")+"_"+tile.resource+"_IN_HAND";
    gains.set(tile.resource, Math.max(0, (game.player_state[field] ?? 0)-(before.player_state[field] ?? 0)));
    const from = sources.get(tile.resource) ?? [];
    const count = Math.min(yields.get(tile.id) ?? 0, gains.get(tile.resource)! - from.length);
    for (let j=0; j<count; j++) from.push(String(coordinate));
    if (from.length) sources.set(tile.resource,from);
  }
  return {i,tiles,gains,sources,seven:a+b === 7};
}

// Measure once after the board and hand have both committed. The temporary
// pieces are outside the board's clipped, scaled coordinate system.
function dealCards(sources: Map<string,string[]>) {
  if (!sources.size || !Element.prototype.animate || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
  const flights: Array<() => void> = [];
  for (const [resource,coordinates] of sources) {
    const icon = document.querySelector(".rack .stock-"+resource+" .piece");
    if (!icon) continue;
    const hand = icon.getBoundingClientRect();
    coordinates.forEach((coordinate,index)=>{
      const tile = document.querySelector('[data-harvest="'+coordinate+'"]')?.getBoundingClientRect();
      if (!tile || !tile.width || !hand.width) return;
      const card = document.createElement("div");
      card.className = "dealt-card stock-"+resource;
      card.setAttribute("aria-hidden","true");
      card.append(icon.cloneNode(true));
      document.body.append(card);
      const x = tile.left + tile.width/2;
      const y = tile.top + tile.height/2;
      const dx = hand.left + hand.width/2 - x;
      const dy = hand.top + hand.height/2 - y;
      const tilt = index%2 ? 9 : -9;
      const pose = (t:number,lift:number,angle:number,size:number) =>
        'translate3d('+(x+dx*t)+'px,'+(y+dy*t-lift)+'px,0) translate(-50%,-50%) rotate('+angle+'deg) scale('+size+')';
      const flight = card.animate([
        {transform:pose(0,0,0,.35),opacity:0,easing:"ease-out"},
        {transform:pose(0,32,tilt,1.08),opacity:1,offset:.22},
        {transform:pose(.08,54,tilt,1),offset:.43},
        {transform:pose(.52,54,-tilt/2,1),offset:.71},
        {transform:pose(1,0,0,.78),opacity:1,offset:.94},
        {transform:pose(1,0,0,.55),opacity:0},
      ],{delay:540+Math.min(360,flights.length*95),duration:780,fill:"both"});
      flight.onfinish = () => card.remove();
      flights.push(() => { flight.cancel(); card.remove() });
    });
  }
  const clear = () => {
    flights.forEach(cancel => cancel());
  };
  window.addEventListener("resize",clear,{once:true});
  return () => {
    window.removeEventListener("resize",clear);
    clear();
  };
}

const Production = createContext<ReturnType<typeof production>>(null);
export function RollFeedback({game,children}: {game:GameState; children:ReactNode}) {
  const previous = useRef(game);
  const [pulse,setPulse] = useState<ReturnType<typeof production>>(null);
  useEffect(()=>{
    const result = production(previous.current,game);
    if (result || game.action_records[game.action_records.length-1]?.[0][1] === "MOVE_ROBBER" ||
        game.game.id !== previous.current.game.id ||
        game.action_records.length < previous.current.action_records.length) setPulse(result);
    previous.current = game;
  },[game]);
  useEffect(()=>{
    if (!pulse) return;
    const stop = dealCards(pulse.sources);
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
