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
    <thead><tr><td></td>{seats.map(s => <th scope="col" key={s.color}>
      <i className={s.color} aria-hidden="true" />{s.color === human ? "You" : s.color.toLowerCase()}
    </th>)}</tr></thead>
    <tbody>{([["VP","vp"],["Resource cards","resources"],["Dev cards","devs"]] as const).map(([label,key]) =>
      <tr key={key}><th scope="row">{label}</th>{seats.map(s =>
        <td key={s.color} className={s.color === human && key === "vp" ? "your-vp" : undefined}>{s[key]}</td>)}</tr>
    )}</tbody>
  </table>;
}
