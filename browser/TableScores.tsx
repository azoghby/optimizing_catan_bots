import type {scoreChanges} from "./LiveMove";
import type { GameState } from "../utils/api.types";
import { getHumanColor, playerKey } from "../utils/stateUtils";
import { resources } from "./Exchange";
import {Illustration} from "./Development";

const development = ["KNIGHT", "VICTORY_POINT", "MONOPOLY", "YEAR_OF_PLENTY", "ROAD_BUILDING"];

export default function TableScores({state,changes=[]}: {state: GameState;changes?:ReturnType<typeof scoreChanges>}) {
  const human = getHumanColor(state);
  const order = human ? [human, ...state.colors.filter(c => c !== human)] : state.colors;
  const seats = order.map(color => {
    const key = playerKey(state, color) + "_";
    const value = (field: string): number | undefined => state.player_state[key + field];
    const total = (cards: readonly string[]) => cards.reduce((n, card) => n + (value(card + "_IN_HAND") ?? 0), 0);
    const visible = value("VICTORY_POINTS") ?? 0;
    const actual = color === human ? value("ACTUAL_VICTORY_POINTS") : undefined;
    const privateTotal = !state.winning_color && actual !== undefined && actual > visible ? actual : undefined;
    const vp = state.winning_color
      ? state.final_points?.[color] ?? (color === state.winning_color ? state.winner_points : undefined) ?? actual ?? visible
      : visible;
    return {
      color, vp, privateTotal,
      resources: value("NUM_RESOURCES_IN_HAND") ?? total(resources),
      devs: color===human ? total(development) : value("NUM_DEVELOPMENT_CARDS_IN_HAND") ?? 0,
      knights: value("PLAYED_KNIGHT") ?? 0,
      army: !!value("HAS_ARMY"),
      road: !!value("HAS_ROAD"),
      delta: changes.find(change=>change.color===color)?.points,
    };
  });
  return <table className="table-scores" aria-label="Player scores and cards in hand">
    <caption>Players</caption>
    <thead><tr><th scope="col">Seat</th><th scope="col">Points</th><th scope="col">Res.</th><th scope="col">Devs</th><th scope="col" title="Knights played">Knights</th></tr></thead>
    <tbody>{seats.map(seat => <tr key={seat.color} data-seat={seat.color} aria-current={seat.color === (state.winning_color || state.current_color)}>
      <th scope="row"><i className={seat.color} aria-hidden="true" />{seat.color === human ? "You" : seat.color[0]+seat.color.slice(1).toLowerCase()}{seat.road && <span className="road-holder" title="Longest Road" aria-label="Longest Road">Longest Road</span>}</th>
      <td data-change={seat.delta ? (seat.delta>0 ? "gain" : "loss") : undefined} className={seat.color === human ? "your-vp" : undefined}
        title={seat.privateTotal !== undefined ? "Public score (your total including hidden points)" : undefined}
        aria-label={seat.privateTotal !== undefined ? seat.vp+" public points, "+seat.privateTotal+" total including hidden points" : undefined}>
        {seat.vp}{seat.privateTotal !== undefined && <span className="private-vp"> ({seat.privateTotal})</span>}
      </td>
      <td aria-label={seat.resources+" resources"}>{seat.resources}</td>
      <td aria-label={seat.devs+" development cards"}>{seat.devs}</td>
      <td className="army-count" title={seat.knights+" Knights played"+(seat.army ? " · Largest Army" : "")}>
        <span data-army={seat.army}><Illustration kind="KNIGHT"/>{seat.knights}
          <span className="sr-cost"> Knights played</span>
          {seat.army && <small>Largest<span className="sr-cost"> Army</span></small>}
        </span>
      </td>
    </tr>)}</tbody>
  </table>;
}
