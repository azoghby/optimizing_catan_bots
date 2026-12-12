import type { GameState } from "../utils/api.types";
import { getHumanColor, playerKey } from "../utils/stateUtils";
import { resources } from "./TradeComposer";

const development = ["KNIGHT", "VICTORY_POINT", "MONOPOLY", "YEAR_OF_PLENTY", "ROAD_BUILDING"];

export default function TableScores({state}: {state: GameState}) {
  const human = getHumanColor(state);
  const order = human ? [human, ...state.colors.filter(c => c !== human)] : state.colors;
  const seats = order.map(color => {
    const key = playerKey(state, color) + "_";
    const value = (field: string): number | undefined => state.player_state[key + field];
    const total = (cards: readonly string[]) => cards.reduce((n, card) => n + (value(card + "_IN_HAND") ?? 0), 0);
    return {
      color, vp: (color === human ? value("ACTUAL_VICTORY_POINTS") : undefined) ?? value("VICTORY_POINTS"),
      resources: value("NUM_RESOURCES_IN_HAND") ?? total(resources),
      devs: value("NUM_DEVELOPMENT_CARDS_IN_HAND") ?? total(development),
    };
  });
  return <table className="table-scores" aria-label="Player scores and cards in hand">
    <caption>Players</caption>
    <thead><tr><th scope="col">Seat</th><th scope="col">VP</th><th scope="col">Resources</th><th scope="col">Devs</th></tr></thead>
    <tbody>{seats.map(seat => <tr key={seat.color}>
      <th scope="row"><i className={seat.color} aria-hidden="true" />{seat.color === human ? "You" : seat.color.toLowerCase()}</th>
      <td className={seat.color === human ? "your-vp" : undefined}>{seat.vp}</td>
      <td>{seat.resources}</td><td>{seat.devs}</td>
    </tr>)}</tbody>
  </table>;
}
