"""Compare V21 against the shipped modes, swapping seat assignments per board."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from time import perf_counter

from catanatron import Color, Game

from bots.v21 import V21, V21Expert
from browser.engine import Expert, Normal


def pair(task):
    seed, expert = task
    policies = (Expert, V21Expert) if expert else (Normal, V21)
    wins = []
    start = perf_counter()
    for swap in (0, 1):
        players = [policies[(i + swap) % 2](c) for i, c in enumerate(Color)]
        winner = Game(players, seed=seed).play()
        if winner is None:
            raise RuntimeError(f"Unfinished board {seed}")
        wins.append(
            int(any(p.color == winner and type(p) is policies[1] for p in players))
        )
    return seed, *wins, round(perf_counter() - start, 2)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", type=int, default=71000000)
    ap.add_argument("--boards", type=int, default=64)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--expert", action="store_true")
    args = ap.parse_args()
    with ProcessPoolExecutor(args.workers) as pool:
        tasks = [(args.start + i, args.expert) for i in range(args.boards)]
        for row in pool.map(pair, tasks):
            print(*row, flush=True)
