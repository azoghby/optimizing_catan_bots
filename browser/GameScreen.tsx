import { useState, useEffect, useCallback, useContext } from "react";
import { useParams } from "react-router-dom";
import { BankSupply, Cube, Roll, RollResult } from "./Pieces";

import PracticeControls from "./PracticeControls";
import type { GameState } from "../utils/api.types";

import ZoomableBoard from "./ZoomableBoard";
import ActionsToolbar from "./ActionsToolbar";

import "./GameScreen.scss";
import { RollFeedback } from "./Production";
import {theft} from "./Exchange";
import {useLiveMove} from "./LiveMove";
import History, { describe, LatestMove, StealResult, TurnPanel } from "./History";
import TableScores from "./TableScores";
import { store } from "../store";
import ACTIONS from "../actions";
import {
  type StateIndex,
  getState,
  setPerspective,
} from "../utils/apiClient";
import { isPlayersTurn, playerKey } from "../utils/stateUtils";
import "./practice.css";
import Recap from "./Recap";
import Guide from "./Guide";
import Feedback from "./Feedback";
import { LiveOffer, seatName, tradeUpdate } from "./Negotiation";

function GameScreen({ replayMode }: { replayMode: boolean }) {
  const { gameId, stateIndex } = useParams();
  const { state, dispatch } = useContext(store);
  const update = useCallback((data: GameState) => dispatch({type: ACTIONS.SET_GAME_STATE, data}), [dispatch]);

  // Only stage a newly played roll. Restores and replay jumps show the saved board immediately.
  const next = state.gameState;
  const [shown, setShown] = useState(next);
  const record = next?.action_records[next.action_records.length-1];
  const throwing = !replayMode && shown && next && next.game.id === gameId && shown.game.id === next.game.id &&
    next.state_index === shown.state_index + 1 && record?.[0][1] === "ROLL" &&
    !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  useEffect(() => {
    if (!throwing) { setShown(next); return; }
    const timer = window.setTimeout(() => setShown(next), 820);
    return () => window.clearTimeout(timer);
  }, [next, throwing]);
  const visible = throwing ? shown : next;
  const live=useLiveMove(visible,replayMode);
  const [panel, setPanel] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!gameId) {
      return;
    }

    setPerspective(state.perspective);
    (async () => {
      const gameState = await getState(gameId, stateIndex as StateIndex);
      dispatch({ type: ACTIONS.SET_GAME_STATE, data: gameState });
    })().catch(() => setFailed(true));
  }, [gameId, stateIndex, state.perspective, dispatch]);

  const [stale, setStale] = useState(false);
  useEffect(() => {
    const changed = (event: Event) => {
      if ((event as CustomEvent).detail === gameId) setStale(true);
    };
    window.addEventListener("practice-stale", changed);
    return () => window.removeEventListener("practice-stale", changed);
  }, [gameId]);
  if (stale) return <div className="web-error" role="alert">The game moved ahead. Your move wasn’t applied. <button onClick={() => window.location.reload()}>Reload game</button></div>;
  if (failed) return <div className="web-error">This game isn’t available in this browser. <a href="#/">Go home</a></div>;
  if (!visible || visible.game.id !== gameId) {
    return <main className="web-error" role="status">Opening the table…</main>;
  }

  const game = visible;
  const mine = isPlayersTurn(game);
  const delegated = game.seat_control?.controller === "v_17";
  const color = game.winning_color || game.current_color;
  const name = color[0]+color.slice(1).toLowerCase();
  const rolling = game.current_playable_actions.some(a => a[1] === "ROLL");
  const beforeBotRoll = !mine && game.current_prompt === "PLAY_TURN" &&
    game.player_state[playerKey(game,color)+"_HAS_ROLLED"] === false;
  const instruction: Record<string,string> = {
    BUILD_INITIAL_SETTLEMENT: "Choose an outlined corner for your settlement",
    BUILD_INITIAL_ROAD: "Choose a dashed edge for your road",
    MOVE_ROBBER: "Tap a circled tile to move the robber",
    DISCARD: "Choose which cards to discard",
    DECIDE_TRADE: "Review the trade offer",
    DECIDE_ACCEPTEES: "Choose a trading partner",
    PLAY_TURN: rolling ? "Roll the dice to collect resources" : "Trade, build or end your turn",
  };
  const title = game.winning_color ? name+" wins" : replayMode ? "Move "+game.state_index :
    mine ? "Your turn" : name+"’s turn";
  const placement = state.isBuildingSettlement ? "Choose a corner for your settlement" :
    state.isBuildingCity ? "Choose a settlement to upgrade" :
    state.isBuildingRoad || state.isRoadBuilding ? "Choose a dashed edge for your road" :
    "";
  const hint = game.winning_color ? "Game over" : replayMode ? "Saved position" :
    delegated ? "A bot is playing for you" : mine ? placement || instruction[game.current_prompt] :
    game.current_prompt === "DECIDE_TRADE" ? name+" is reviewing the offer" :
    game.current_prompt === "DECIDE_ACCEPTEES" ? name+" is choosing a trading partner" :
    game.is_initial_build_phase ? "Placing starting pieces" : beforeBotRoll ? "Ready to roll" : "Waiting for " + name;
  const last=game.action_records[game.action_records.length-1];
  const actor=last?.[0][0];
  const gain=live?.changes.find(change=>change.award) ?? live?.changes.find(change=>change.points>0);
  const showMove=last && !game.winning_color && !replayMode && !placement && last[0][1]!=="END_TURN" &&
    (gain || (!mine && actor!=="RED" && game.current_prompt!=="DECIDE_TRADE"));
  const rolled = !replayMode && !game.winning_color && !placement && last?.[0][1]==="ROLL";
  const stolen = !replayMode && !game.winning_color && !placement && theft(game.action_records[game.action_records.length-1]);
  const trade = !replayMode && !game.winning_color && !placement && tradeUpdate(game);
  const dice = throwing ? record[1] as [number, number] : null;
  return <store.Provider value={{state: throwing ? {...state,gameState:game} : state,dispatch}}>
  <RollFeedback replay={replayMode} game={game} key={gameId}><main className="island-table" data-panel={panel} data-live={!!live} onKeyDown={e => {
    if (e.key === "Escape" && !document.querySelector("dialog[open]")) setPanel(false);
  }}>
    <nav className="table-nav" aria-label="Table">
      <a className="table-home" href="#/" aria-label="Home">
        <svg width="29" height="32" viewBox="0 0 30 34" aria-hidden="true">
          <path fill="#ebc777" d="M15 1 29 9v16l-14 8L1 25V9Z"/>
          <path fill="#174438" d="m6 17 9-8 9 8v7h-7v-6h-4v6H6Z"/>
        </svg><span>Catan Offline</span>
      </a>
      <BankSupply counts={game.resource_freqdeck}/>
      {game.winning_color && !replayMode ? <Recap game={game}/> : <Guide/>}
      <button className="panel-toggle" aria-expanded={panel} aria-controls="table-info"
        onClick={()=>setPanel(!panel)}>{panel ? "Close" : "Table"}</button>
    </nav>
    <div className="phone-scores" aria-label="Victory points"><TableScores state={game} changes={live?.changes}/></div>
    <header className="turn-heading" aria-live="polite" aria-atomic="true" data-trade={!!trade}>
      {dice && record ? <>
        <strong><i className={"house "+record[0][0]}/>{record[0][0]==="RED" ? "You’re rolling" : seatName(record[0][0])+" is rolling"}</strong>
        <div className="dice-pair tumble" aria-hidden="true"><Cube value={dice[0]}/><Cube value={dice[1]}/></div>
      </> : rolled ? <>
        <RollResult game={game}/>
        {mine && <span>{hint}</span>}
      </> : stolen ? <><StealResult event={stolen}/><span>{hint}</span></> : trade ? <>
        <strong key={trade.headline} className="accepted-note">{trade.headline}</strong>
        <span>{trade.detail ?? (mine ? hint : name+(game.current_prompt === "DECIDE_TRADE" ? " is reviewing the offer" : " is choosing a partner"))}</span>
      </> : showMove ? <>
        <strong className="move-head"><i className={"house "+actor}/>{seatName(actor)} {describe(game,last)}</strong>
        {gain && <b className="point-note">{gain.color!==actor ? seatName(gain.color)+" " : ""}{gain.award && gain.award+" · "}+{gain.points} VP</b>}
        {mine && <span>{hint}</span>}
      </> : <>
        <strong><i className={"house "+color} />{title}</strong>
        <span>{hint}</span>
      </>}
    </header>
    {!replayMode && <LiveOffer game={game}/>}
    <ZoomableBoard replayMode={replayMode} />
    <div className="roll-corner" hidden={!!throwing}><Roll key={gameId} game={game}/></div>
    <LatestMove game={game} compact={!!showMove || !!trade || !!stolen}/>
    <footer className="player-tray" inert={!!throwing}>
      <ActionsToolbar isBotThinking={false} replayMode={replayMode} />
    </footer>
    <History game={game} />
    <aside className="game-panel" id="table-info" aria-label="Game panel">
      <div className="score-head"><h2>Players</h2><span>First to {game.game.vps_to_win} points</span></div>
      <TableScores state={game} changes={live?.changes} />
      <TurnPanel game={game}/>
      {!replayMode && <PracticeControls paused={!!throwing} key={gameId} state={game} update={update} />}
      <nav className="web-links"><a href="#/">Home</a>
        {!game.winning_color && !replayMode && <Feedback game={game} />}
      </nav>
    </aside>
  </main></RollFeedback></store.Provider>;
}

export default GameScreen;
