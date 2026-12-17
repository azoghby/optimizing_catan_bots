import { useRef, useState } from "react";
import type { GameActionRecord, GameState } from "../utils/api.types";

// Allow only known public action arguments. Never serialize private results,
// even for the human seat. Preserve a row for each move to retain its index.
function publicMove([[seat, action, value], result]: GameActionRecord) {
  switch (action) {
    case "ROLL":
      return [seat, action, result];
    case "MOVE_ROBBER":
    case "BUILD_ROAD":
    case "BUILD_CITY":
    case "BUILD_SETTLEMENT":
    case "MARITIME_TRADE":
    case "OFFER_TRADE":
    case "COUNTER_TRADE":
    case "CONFIRM_TRADE":
    case "PLAY_MONOPOLY":
      return [seat, action, value];
    default:
      return [seat, action, null];
  }
}

export function researchLog(game: GameState) {
  if (!game.winning_color) throw new Error("Only completed games can be exported.");
  const { vps_to_win, discard_limit, friendly_robber } = game.game;
  return {
    format: "practice-public-moves-v1",
    rules: { vps_to_win, discard_limit, friendly_robber },
    seats: game.colors,
    bot_mode: game.seat_control?.mode ?? "unknown",
    red_assisted: game.seat_control?.assisted ?? "unknown",
    winner: game.winning_color,
    tiles: game.tiles.map(({coordinate,tile}) => {
      switch (tile.type) {
        case "RESOURCE_TILE":
          return {coordinate, type:tile.type, resource:tile.resource, number:tile.number};
        case "PORT":
          return {coordinate, type:tile.type, resource:tile.resource, direction:tile.direction};
        default:
          return {coordinate, type:tile.type};
      }
    }),
    nodes: Object.values(game.nodes).map(({id,tile_coordinate,direction}) => ({id,tile_coordinate,direction})),
    moves: game.action_records.map(publicMove),
  };
}

function ExportMoves({ game }: { game: GameState }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [consent,setConsent] = useState(false);
  const [failed,setFailed] = useState(false);

  function download() {
    if (!consent) return;
    try {
      const blob = new Blob([JSON.stringify(researchLog(game))], {type:"application/json"});
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "practice-moves.json";
      document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(()=>URL.revokeObjectURL(url), 30000);
      dialog.current?.close();
    } catch {
      setFailed(true);
    }
  }

  return <>
    <button type="button" aria-haspopup="dialog"
      style={{background:"transparent",color:"#ffe29a",border:"1px solid #ffffff50",borderRadius:6,
        font:"inherit",fontWeight:600,width:"auto",minHeight:44,paddingInline:10}}
      onClick={()=>dialog.current?.showModal()}>Export moves</button>
    <dialog className="practice-guide" ref={dialog} aria-labelledby="export-title"
      onClose={()=>{setConsent(false); setFailed(false)}}>
      <h2 id="export-title">Export this game</h2>
      <p>Save a JSON file with the board, bot mode, public moves, dice rolls, winner and whether a bot helped Red.</p>
      <p>It leaves out private hands, card draws, stolen and discarded card types, notes and game IDs.</p>
      <p><strong>Nothing is sent.</strong> You can review the file before deciding whether to share it.</p>
      <label style={{display:"flex",alignItems:"baseline",gap:8,cursor:"pointer"}}>
        <input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>
        If I share this file, I agree it may be used to train and evaluate the bots.
      </label>
      {failed && <p role="alert">Couldn’t create the file. Try again.</p>}
      <div style={{display:"flex",flexWrap:"wrap",gap:8,justifyContent:"end",marginTop:16}}>
        <button type="button" onClick={()=>dialog.current?.close()} style={{minHeight:44,background:"transparent",color:"inherit"}}>Cancel</button>
        <button type="button" onClick={download} disabled={!consent}
          style={{width:"auto",minHeight:44,opacity:consent ? 1 : .55}}>Download JSON</button>
      </div>
    </dialog>
  </>;
}

export default function Feedback({ game }: { game: GameState }) {
  const assisted = game.seat_control?.assisted ?? "unknown";
  const outcome = game.winning_color
    ? "completed=yes&human_win=" + (game.winning_color === "RED" ? "yes" : "no")
    : "completed=no";
  const link = <a href={"./feedback.html#" + outcome + "&assisted=" + assisted}
    target="_blank" rel="noreferrer">Give feedback</a>;
  if (!game.winning_color) return link;
  return <nav className="game-result" aria-label="Game over">
    {assisted === "yes" && <span>Red played with bot help</span>}
    {link}
    <ExportMoves game={game}/>
    <a href="#/">Back to home</a>
  </nav>;
}
