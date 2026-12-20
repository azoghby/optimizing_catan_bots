"""Compare point estimates and robber choices on the same public histories."""
import argparse
from collections import Counter, defaultdict, deque
from concurrent.futures import ProcessPoolExecutor

from catanatron import Game, Color
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (get_dev_cards_in_hand, get_played_dev_cards,
                                         get_visible_victory_points)
from bots.card_memory import HandMemory
from bots.intelligence import expected_hidden_points, reconcile_points
from bots.knight_inference import PLAYS
from bots.player import unseen_development
from bots.trade_policy import PublicSeat
from bots.v20_negotiation import Fast211


def collect(seed):
    game = Game([Fast211(c) for c in Color], seed=seed)
    state = game.state
    memory = HandMemory(game, state.colors[0])
    purchases = deque(maxlen=2 * len(state.colors))
    bought = False
    errors = defaultdict(list)
    choices = Counter()

    def decide(player, game, actions):
        if player.color in state.colors[:2] and get_visible_victory_points(state, player.color) < 6:
            actions = [a for a in actions if a.action_type not in PLAYS] or actions
        if actions[0].action_type == T.MOVE_ROBBER and len(actions) > 1:
            memory.read(game)
            if any(c != player.color and weight < 1 for c, weight in memory.knights.odds.items()):
                baseline = Fast211(player.color)
                baseline.infer_knights = False
                old = baseline.decide(game, actions)
                new = player.decide(game, actions)
                assert old in actions and new in actions
                choices["eligible"] += 1
                choices["changed"] += int(old != new)
                return new
        return player.decide(game, actions)

    while not game.winning_color() and state.num_turns < 1000:
        action = game.play_tick(decide_fn=decide).action
        if action.action_type == T.BUY_DEVELOPMENT_CARD:
            bought = True
        if action.action_type != T.END_TURN:
            continue
        memory.read(game)
        color = action.color
        purchases.append(color if bought else None)
        bought = False
        odds = memory.knights.odds[color]
        if odds == 1:
            continue
        seat = PublicSeat(color, get_visible_victory_points(state, color), 0,
                          dev_count=get_dev_cards_in_hand(state, color))
        args = color in purchases, get_played_dev_cards(state, color), game.vps_to_win
        prior = expected_hidden_points(seat, *args)
        pool = unseen_development(state, state.current_color())
        rivals = [PublicSeat(c, get_visible_victory_points(state, c), 0,
                             dev_count=get_dev_cards_in_hand(state, c),
                             knight_odds=memory.knights.odds[c])
                  for c in state.colors if c != state.current_color() and get_dev_cards_in_hand(state, c)]
        estimates = {r.color: expected_hidden_points(r, r.color in purchases,
                     get_played_dev_cards(state, r.color), game.vps_to_win, pool) for r in rivals}
        updated = reconcile_points(estimates, rivals, pool, game.vps_to_win)[color]
        # Hidden identities are labels only, never features or policy inputs.
        actual = get_dev_cards_in_hand(state, color, "VICTORY_POINT")
        style = "patient" if color in state.colors[:2] else "fast"
        errors[style].append(((actual-prior)**2, (actual-updated)**2, prior, updated, actual))
    return errors, choices


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boards", type=int, default=128)
    parser.add_argument("--seed", type=int, default=30400000)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    groups = defaultdict(list)
    counts = Counter()
    with ProcessPoolExecutor(args.workers) as pool:
        for results, choices in pool.map(collect, range(args.seed, args.seed + args.boards)):
            counts.update(choices)
            for style, rows in results.items():
                groups[style].extend(rows)
    for style, rows in groups.items():
        print(style, len(rows), "MSE before/after, predictions before/after, actual:",
              *(round(sum(values)/len(rows), 4) for values in zip(*rows)))
    print("Robber decisions", counts)
