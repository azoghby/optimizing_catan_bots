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
  for (const {coordinate,tile} of game.tiles) {
    if (tile.type !== "RESOURCE_TILE" || tile.number !== a+b ||
        String(coordinate) === String(game.robber_coordinate)) continue;
    tiles.add(String(coordinate));
    const field = playerKey(game,"RED")+"_"+tile.resource+"_IN_HAND";
    gains.set(tile.resource, Math.max(0, (game.player_state[field] ?? 0)-(before.player_state[field] ?? 0)));
  }
  return {i,tiles,gains};
}

const Production = createContext<ReturnType<typeof production>>(null);
export function RollFeedback({game,children}: {game:GameState; children:ReactNode}) {
  const previous = useRef(game);
  const [pulse,setPulse] = useState<ReturnType<typeof production>>(null);
  useEffect(()=>{
    const result = production(previous.current,game);
    previous.current = game;
    if (result) setPulse(result);
  },[game]);
  useEffect(()=>{
    if (!pulse) return;
    const timer = window.setTimeout(()=>setPulse(null),2300);
    return ()=>window.clearTimeout(timer);
  },[pulse]);
  return <Production.Provider value={pulse}>{children}</Production.Provider>;
}

export function TilePing({coordinate}:{coordinate:TileCoordinate}) {
  const pulse = useContext(Production);
  return pulse?.tiles.has(String(coordinate)) ?
    <i key={pulse.i} aria-hidden="true" className="tile-ping"/> : null;
}

export function CardPing({resource}:{resource:string}) {
  const pulse = useContext(Production);
  const n = pulse?.gains.get(resource);
  if (!pulse || n === undefined) return null;
  return <i key={pulse.i} className="card-ping" role="status">
    {n>0 && <em aria-label={n+" "+resource.toLowerCase()+" received"}>+{n}</em>}
  </i>;
}
