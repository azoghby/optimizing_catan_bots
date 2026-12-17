"""Alternate order and compare every Fast decision on the same state."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from time import perf_counter_ns

from catanatron import Game, Color
from catanatron.game import TURNS_LIMIT
from bots.v20 import Fast
from bots.v20_5 import Fast25


def measure(seed):
    game = Game([Fast(c) for c in Color], seed=seed)
    candidates = {c: Fast25(c) for c in Color}
    totals = [0, 0]
    moves = 0
    while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
        parent = game.state.current_player()
        policies = [parent, candidates[parent.color]]
        actions = [None, None]
        for i in ((0, 1) if (seed+moves) % 2 else (1, 0)):
            start = perf_counter_ns()
            actions[i] = policies[i].decide(game, game.playable_actions)
            totals[i] += perf_counter_ns()-start
        if actions[0] != actions[1]:
            raise ValueError((seed, moves, actions))
        game.execute(actions[0])
        moves += 1
    if not game.winning_color():
        raise RuntimeError(f"Unfinished game {seed}")
    return moves, *totals


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", type=int, default=21401000)
    ap.add_argument("--boards", type=int, default=48)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    with ProcessPoolExecutor(args.workers) as pool:
        results = list(pool.map(measure, range(args.start, args.start+args.boards)))
    moves, old, new = map(sum, zip(*results))
    print(dict(moves=moves, fast_ms=old/moves/1e6, fast25_ms=new/moves/1e6,
               faster_games=sum(b<a for _, a, b in results), savings=1-new/old))
