"""Score public hand estimates on frozen opponents' games, after decisions are made."""
import argparse
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_player_freqdeck

from .eval_strategy import export_baseline
from bots.intelligence import production_rates
from bots.trade_policy import expected_hand
from bots.player import BotPlayer


def measure(seed, previous):
    game = Game([previous(c) for c in Color], seed=seed)
    observers = {c: BotPlayer(c) for c in Color}
    errors = [0., 0.]
    observed = 0
    regret = [0., 0.]
    decisions = 0
    while not game.winning_color() and game.state.num_turns < 1000:
        game.play_tick()
        if game.state.action_records[-1].action.action_type != T.ROLL:
            continue
        if game.state.num_turns % 4 or len(game.playable_actions) == 1:
            continue
        color = game.state.current_color()
        with patch("bots.player.choose", side_effect=lambda *args: args[-1]):
            table = observers[color].decide(game, game.playable_actions)
        rates = production_rates(game.state.board, game.state.colors)
        totals = [[0.] * 5 for _ in range(3)]
        for seat in table.seats:
            if seat.color == color:
                continue
            short = expected_hand(seat.recent_cards, seat.hand_size, [p + .04 for p in rates[seat.color]])
            # The scoring oracle is only consulted AFTER each forecast. Game
            # actions are selected by frozen players, independent of either model.
            actual = get_player_freqdeck(game.state, seat.color)
            for i, estimate in enumerate((short, seat.holdings)):
                errors[i] += sum(abs(n - h) for n, h in zip(estimate, actual))
            for sums, counts in zip(totals, (short, seat.holdings, actual)):
                for i, n in enumerate(counts):
                    sums[i] += n
            observed += 5
        # How many cards would a pure-volume Monopoly decision leave behind?
        available = totals[-1]
        if any(available):
            for i, estimates in enumerate(totals[:2]):
                chosen = max(range(5), key=estimates.__getitem__)
                regret[i] += max(available) - available[chosen]
            decisions += 1
    return observed, errors, decisions, regret


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=24)
    parser.add_argument("--start", type=int, default=54900)
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("seeds must be positive")
    errors = [0., 0.]
    observed = decisions = 0
    regret = [0., 0.]
    with TemporaryDirectory() as tmp:
        export_baseline(tmp, "95e4d8b")
        sys.path.insert(0, tmp)
        from baseline.winter import WinterPlayer as Previous
        for seed in range(args.start, args.start + args.seeds):
            count, err, choices, cost = measure(seed, Previous)
            decisions += choices
            observed += count
            for i in range(2):
                errors[i] += err[i]
                regret[i] += cost[i]
        sys.path.remove(tmp)
    print(f"{observed // 5} rival hand snapshots; mean absolute error in cards per resource")
    for name, err in zip(("two rounds", "full history"), errors):
        print(f"{name}: {err / observed:.3f}")
    print(f"{decisions} nonempty tables, mean missed cards per max-volume Monopoly choice")
    for name, loss in zip(("two rounds", "full history"), regret):
        print(f"{name}: {loss / decisions:.3f}")


if __name__ == "__main__":
    main()
