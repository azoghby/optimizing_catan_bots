"""One rotating focal seat, same board and opponents, paired by seed."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import sys
import numpy as np
from time import perf_counter
from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from bots.adaptive import Adaptive, Fast211


def play(seed, policy):
    game = Game([Fast211(c) for c in Color], seed=seed)
    s = game.state
    hero = s.colors[seed % 4]
    actor = policy(hero)
    times = []
    path = []
    def decide(player, game, actions):
        if player.color != hero:
            return player.decide(game, actions)
        start = perf_counter()
        choice = actor.decide(game, actions)
        times.append(perf_counter() - start)
        if not s.is_initial_build_phase:
            path.append((choice.action_type.name, str(choice.value)))
        return choice

    winner = game.play(decide_fn=decide)
    assert winner is not None
    return dict(win=int(winner == hero), ms=1000 * sum(times)/len(times),
                dev=sum(t == T.BUY_DEVELOPMENT_CARD.name for t, _ in path),
                city=sum(t == T.BUILD_CITY.name for t, _ in path)), path


def run(seed, candidate=Adaptive):
    before, a = play(seed, Fast211)
    after, b = play(seed, candidate)
    diff = next(([x[0], y[0]] for x, y in zip(a, b) if x != y), None)
    return dict(seed=seed, before=before, after=after, first=diff)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=32000000)
    parser.add_argument("--boards", type=int, default=128)
    parser.add_argument("--workers", type=int, default=7)
    parser.add_argument("--planner", action="store_true")
    args = parser.parse_args()
    from functools import partial
    from bots.turn_planner import TurnPlanner
    paired = partial(run, candidate=TurnPlanner if args.planner else Adaptive)
    with ProcessPoolExecutor(args.workers) as pool:
        results = []
        for result in pool.map(paired, range(args.seed, args.seed+args.boards)):
            print(json.dumps(result), flush=True)
            results.append(result)
    delta = np.array([r["after"]["win"] - r["before"]["win"] for r in results])
    rng = np.random.default_rng(20261220)
    samples = rng.choice(delta, size=(10000, len(delta))).mean(axis=1)
    print("Changed paths:", sum(r["first"] is not None for r in results), file=sys.stderr)
    for key in ("before", "after"):
        print(key, {k: np.mean([r[key][k] for r in results]).item() for k in results[0][key]}, file=sys.stderr)
    print("Paired win difference, 95% bootstrap interval:", delta.mean(),
          np.percentile(samples, [2.5, 97.5]), file=sys.stderr)
