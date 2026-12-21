"""Paired practice-policy trials with the same board and reversed seats."""
import argparse
from collections import Counter
import sys
from concurrent.futures import ProcessPoolExecutor
from time import perf_counter

from catanatron import Color, Game
from bots.endgame import RoadGuard
from bots.practice import Normal, Expert, TrialNormal, TrialExpert


class GuardNormal(RoadGuard, Normal):
    pass


class GuardExpert(RoadGuard, Expert):
    pass


def pair(task):
    seed, expert, guard = task
    policies = (Expert, TrialExpert) if expert else (Normal, TrialNormal)
    if guard:
        policies = (Expert, GuardExpert) if expert else (Normal, GuardNormal)
    results = []
    for swap in (0, 1):
        players = [policies[(i + swap) % 2](color) for i, color in enumerate(Color)]
        game = Game(players, seed=seed)
        winner = game.play()
        trial_colors = {p.color for p in players if isinstance(p, policies[1])}
        results.append(None if winner is None else int(winner in trial_colors))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boards", type=int, default=64)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--start", type=int, default=62100000)
    parser.add_argument("--expert", action="store_true")
    parser.add_argument("--guard", action="store_true", help="Isolate road defense")
    args = parser.parse_args()
    started = perf_counter()
    counts = Counter()
    with ProcessPoolExecutor(args.workers) as pool:
        tasks = [(args.start+i, args.expert, args.guard) for i in range(args.boards)]
        for (seed, *_), results in zip(tasks, pool.map(pair, tasks)):
            counts[None if None in results else sum(results)] += 1
            print(seed, *results, round(perf_counter() - started, 2), flush=True)
    print(f"Trial sweeps {counts[2]}, split boards {counts[1]}, baseline sweeps {counts[0]}, "
          f"incomplete boards {counts[None]}", file=sys.stderr)
