import { useContext } from "react";
import Drawer from "@mui/material/Drawer";
import { store } from "../store";
import ACTIONS from "../actions";
import type { GameState, GameActionRecord } from "../utils/api.types";
import { playerKey } from "../utils/stateUtils";
import { humanizeActionRecord } from "../utils/promptUtils";
import { bundleText } from "./TradeComposer";

function describe(game: GameState, record: GameActionRecord) {
  const [color, type, terms] = record[0];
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

export default function History({game}: {game:GameState}) {
  const {state, dispatch} = useContext(store);
  const close = () => dispatch({type:ACTIONS.SET_LEFT_DRAWER_OPENED, data:false});
  const cards = ["KNIGHT","ROAD_BUILDING","YEAR_OF_PLENTY","MONOPOLY","VICTORY_POINT"].flatMap(name => {
    const count = game.player_state[playerKey(game,"RED")+"_"+name+"_IN_HAND"];
    return count ? [count+" × "+name.replaceAll("_"," ").toLowerCase()] : [];
  });
  return <Drawer className="table-history" anchor="left" open={state.isLeftDrawerOpen} onClose={close}>
    <header><h2>Game history</h2><button onClick={close}>Close</button></header>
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
  </Drawer>;
}
