import {useEffect,useRef,useState} from "react";
import type {Color,GameState} from "../utils/api.types";
import {playerKey} from "../utils/stateUtils";

type Change = {color:Color; points:number; award?:string};
export function scoreChanges(before:GameState, game:GameState):Change[] {
  return game.colors.flatMap(color=>{
    const prefix=playerKey(game,color)+"_";
    const old=before.player_state, now=game.player_state;
    // End-of-game totals reveal hidden points. Only animate the points
    // that were visible to this seat while the game was in progress.
    const key=prefix+(color==="RED" ? "ACTUAL_VICTORY_POINTS" : "VICTORY_POINTS");
    const points=now[key]-old[key];
    const gained=(flag:string)=>now[prefix+flag] && !old[prefix+flag];
    const award=gained("HAS_ARMY") ? "Largest Army" : gained("HAS_ROAD") ? "Longest Road" : undefined;
    return points || award ? [{color,points,award}] : [];
  });
}

export function useLiveMove(game:GameState|null,replay:boolean) {
  const previous=useRef(game);
  const [event,setEvent]=useState<{id:string;move:number;changes:Change[]}>();
  useEffect(()=>{
    const before=previous.current;
    previous.current=game;
    if (replay || !game || !before || before.game.id!==game.game.id) {
      setEvent(undefined);
    } else if (game.state_index===before.state_index+1) {
      setEvent({id:game.game.id,move:game.state_index,changes:scoreChanges(before,game)});
    } else if (game.state_index!==before.state_index) setEvent(undefined);
  },[game,replay]);
  useEffect(()=>{
    if (!event) return;
    const timer=window.setTimeout(()=>setEvent(undefined),2600);
    return ()=>window.clearTimeout(timer);
  },[event]);
  return !replay && event && event.id===game?.game.id && event.move===game.state_index ? event : undefined;
}

export function moveDelay(game:GameState, slow:boolean) {
  const action=game.action_records[game.action_records.length-1]?.[0][1];
  if (game.is_initial_build_phase) return slow ? 850 : 450;
  switch(action) {
    case "REJECT_TRADE": case "DISCARD_RESOURCE": return slow ? 650 : 300;
    case "END_TURN": return slow ? 850 : 350;
    case "ROLL": return slow ? 2400 : 1500;
    case "CONFIRM_TRADE": return slow ? 3400 : 2300;
    case "MARITIME_TRADE": case "MOVE_ROBBER":
    case "ACCEPT_TRADE": case "COUNTER_TRADE": case "OFFER_TRADE": return slow ? 2400 : 1600;
    case "BUILD_SETTLEMENT": case "BUILD_CITY": case "BUILD_ROAD":
    case "PLAY_KNIGHT_CARD": case "PLAY_ROAD_BUILDING": case "PLAY_MONOPOLY":
    case "PLAY_YEAR_OF_PLENTY": case "BUY_DEVELOPMENT_CARD": return slow ? 2600 : 1350;
    default: return slow ? 2000 : 500;
  }
}
