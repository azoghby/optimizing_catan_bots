"""Score public Knight predictions against held-out Fast and patient self-play."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import (get_dev_cards_in_hand, get_played_dev_cards,
                                         get_visible_victory_points)
from bots.card_memory import HandMemory
from bots.knight_inference import knight_chance
from bots.v20_negotiation import Fast211


def collect(seed):
    game = Game([Fast211(c) for c in Color], seed=seed)
    s = game.state
    memory = HandMemory(game, s.colors[0])
    rows = []

    def decide(player, game, actions):
        # Two seats deliberately conserve Knights early. Never expose style to the predictor.
        if player.color in s.colors[:2] and get_visible_victory_points(s, player.color) < 6:
            actions = [a for a in actions if a.action_type != T.PLAY_KNIGHT_CARD] or actions
        return player.decide(game, actions)

    while not game.winning_color() and s.num_turns < 1000:
        action = game.play_tick(decide_fn=decide).action
        if action.action_type != T.END_TURN:
            continue
        memory.read(game)
        color = action.color
        count = get_dev_cards_in_hand(s, color)
        odds = memory.knights.odds[color]
        if not count or odds == 1:
            continue
        observer = s.current_color()
        pool = [initial - get_dev_cards_in_hand(s, observer, card)
                - sum(get_played_dev_cards(s, c, card) for c in s.colors)
                for card, initial in zip(("KNIGHT", "VICTORY_POINT", "ROAD_BUILDING",
                                         "MONOPOLY", "YEAR_OF_PLENTY"), (14, 5, 2, 2, 2))]
        prior = knight_chance(pool[0], sum(pool), count)
        revised = knight_chance(pool[0], sum(pool), count, odds)
        # Only the evaluation target sees the opponent's private identity.
        label = bool(get_dev_cards_in_hand(s, color, "KNIGHT"))
        rows.append(("patient" if color in s.colors[:2] else "fast", label, prior, revised))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boards", type=int, default=96)
    parser.add_argument("--seed", type=int, default=30200000)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    groups = defaultdict(list)
    with ProcessPoolExecutor(args.workers) as pool:
        for rows in pool.map(collect, range(args.seed, args.seed + args.boards)):
            for style, actual, prior, revised in rows:
                groups[style].append(((actual-prior)**2, (actual-revised)**2))
    for style, errors in groups.items():
        print(style, len(errors), "affected turns, Brier score (prior, revised):",
              *(round(sum(values)/len(errors), 4) for values in zip(*errors)))
