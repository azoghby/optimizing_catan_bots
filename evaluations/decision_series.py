"""Test the diverse, higher-production opening hypothesis on fresh boards."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from .decision_audit import opening, report, site, trial


def select_boards(start, count):
    for seed in range(start, start+count):
        game, (first, other) = opening(seed, 1)
        a, b = [site(game.state.board, move.value) for move in (first, other)]
        if (len({r for _,r in a["tiles"]}) < 3 and len({r for _,r in b["tiles"]}) == 3
                and b["pips"] > a["pips"]):
            yield seed


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", type=int, required=True)
    ap.add_argument("--boards", type=int, default=100)
    ap.add_argument("--worlds", type=int, default=12)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    if min(args.boards, args.workers, args.worlds) < 1:
        ap.error("Use positive counts")
    seeds = list(select_boards(args.start, args.boards))
    print(json.dumps(dict(eligible=seeds)), flush=True)
    with ProcessPoolExecutor(args.workers) as pool:
        for seed in seeds:
            pairs = list(pool.map(trial, [(seed,1,i) for i in range(args.worlds)]))
            print(json.dumps(dict(seed=seed, **report(pairs))), flush=True)
