"""Generate public-only self-play traces for opponent forecasts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import get_visible_victory_points
from bots.practice import Normal
from bots.v20_public import design


def public_event(s, action):
    c, kind = action.color, action.action_type
    value = None
    if kind in (T.OFFER_TRADE, T.CONFIRM_TRADE):
        value = list(action.value[:10])
    snapshot = design(s) if kind in (T.ROLL, T.OFFER_TRADE) else None
    return (s.colors.index(c), kind.name, value, get_visible_victory_points(s, c), snapshot)


def collect(seed):
    game = Game([Normal(c) for c in Color], seed=seed)
    s = game.state
    events = []
    while not game.winning_color() and s.num_turns < 500:
        setup = s.is_initial_build_phase
        action = game.play_tick().action
        if setup:
            continue
        events.append(public_event(s, action))
    if not game.winning_color():
        raise RuntimeError(f"unfinished game {seed}")
    return dict(seed=seed, winner=s.colors.index(game.winning_color()), events=events)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--start", type=int, default=57900000)
    parser.add_argument("--games", type=int, default=320)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    with ProcessPoolExecutor(args.workers) as pool, gzip.open(args.output, "xt", compresslevel=2) as f:
        for row in pool.map(collect, range(args.start, args.start + args.games)):
            print(json.dumps(row, separators=(",", ":")), file=f)
