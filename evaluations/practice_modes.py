"""Seat-swapped four-player smoke benchmark for the two browser policies."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json

from catanatron import Color, Game
from bots.practice import Normal, Expert


def match(task):
    seed, swap = task
    pair = (Normal, Expert) if swap else (Expert, Normal)
    seats = dict(zip(Color, pair * 2, strict=True))
    game = Game([policy(c) for c, policy in seats.items()], seed=seed)
    searches = []

    def decide(player, game, actions):
        move = player.decide(game, actions)
        if isinstance(player, Expert) and player.last_search is not None:
            searches.append(player.last_search)
        return move

    winner = game.play(decide_fn=decide)
    return dict(seed=seed, swap=swap, winner=seats[winner].LABEL if winner else None,
                searches=len(searches), paired=sum(n >= 2 for n, _ in searches),
                overrides=sum(index != 0 for _, index in searches))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=46300000)
    parser.add_argument("--boards", type=int, default=24)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    tasks = ((seed, swap) for seed in range(args.start, args.start + args.boards)
             for swap in (False, True))
    with ProcessPoolExecutor(args.workers) as pool:
        for result in pool.map(match, tasks):
            print(json.dumps(result), flush=True)
