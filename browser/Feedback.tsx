import type { GameState } from "../utils/api.types";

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
    <a href="#/">Back to home</a>
  </nav>;
}
