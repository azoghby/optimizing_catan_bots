"""Calibrate rival hidden points from hand size and whether the rival bought recently."""
import argparse
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from itertools import product
import os
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_dev_cards_in_hand, get_played_dev_cards, get_visible_victory_points
from versions import export_policy


def measure(task):
    seed, version, patient = task
    player = import_module(version + ".player").BotPlayer
    game = Game([player(c) for c in Color], seed=seed)
    result = Counter()
    purchases = deque(maxlen=8)
    bought = False
    # Stress-test the tell against seats that deliberately keep action cards
    # in reserve until midgame. The observing policy never sees this flag.
    def decide(player, game, actions):
        if patient and get_visible_victory_points(game.state, player.color) < 6:
            keep = [a for a in actions if a.action_type not in (
                T.PLAY_KNIGHT_CARD, T.PLAY_MONOPOLY, T.PLAY_YEAR_OF_PLENTY, T.PLAY_ROAD_BUILDING)]
            if keep:
                actions = keep
        return player.decide(game, actions)

    while not game.winning_color() and game.state.num_turns < 1000:
        action = game.play_tick(decide_fn=decide).action
        if action.action_type == T.BUY_DEVELOPMENT_CARD:
            bought = True
        if action.action_type != T.END_TURN:
            continue
        purchases.append(action.color if bought else None)
        bought = False
        s = game.state
        color = s.current_color()
        count = get_dev_cards_in_hand(s, color)
        if count:
            recent = color in purchases
            public = get_visible_victory_points(s, color)
            # Only the evaluation target reads a hidden card identity.
            hidden = get_dev_cards_in_hand(s, color, "VICTORY_POINT")
            result[count, recent, get_played_dev_cards(s, color) >= 2, public, hidden] += 1
    return result


def fit_shares(observations):
    # Smooth every bucket with twenty cards from the earlier prior.
    cards = Counter()
    points = Counter()
    for (count, recent, active, _, hidden), frequency in observations.items():
        key = count > 1, recent, active
        cards[key] += frequency * count
        points[key] += frequency * hidden
    return {
        key: round((20 * .21 + points[key]) / (20 + cards[key]), 2)
        for key in product((False, True), repeat=3)
    }


def score(observations, rates):
    errors = [0., 0.]
    total = sum(observations.values())
    for (count, recent, active, public_points, hidden), frequency in observations.items():
        for index, rate in enumerate((.21, rates[count > 1, recent, active])):
            estimate = min(max(0, 9 - public_points), count * rate)
            errors[index] += frequency * (estimate - hidden) ** 2
    return [round((error / total) ** .5, 3) for error in errors]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--boards", type=int, default=150)
    args = parser.parse_args()
    if min(args.workers, args.boards) < 1:
        parser.error("boards and workers must be positive")
    with TemporaryDirectory() as d:
        sys.path.insert(0, d)
        for v in ("v_11", "v_6"):
            export_policy(d, v, v)
        with ProcessPoolExecutor(args.workers) as pool:
            for phase, start, v in (("fit", 290000, "v_11"), ("test", 291000, "v_11"),
                                    ("transfer", 292000, "v_6"), ("patient", 293000, "v_11")):
                tasks = [
                    (start + i, v, phase == "patient" or (phase == "fit" and i % 2 == 1))
                    for i in range(args.boards)
                ]
                data = sum(pool.map(measure, tasks), Counter())
                if phase == "fit":
                    rates = fit_shares(data)
                    print("Fitted VP share per card (multiple cards, recent purchase, active card player)",
                          rates, flush=True)
                print(phase, v, sum(data.values()), "hands; RMSE", score(data, rates), flush=True)


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    main()
