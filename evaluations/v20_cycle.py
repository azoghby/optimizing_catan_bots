"""Run paired self-play against a frozen incumbent on unused seeds."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from math import comb
from pathlib import Path

from catanatron import Color, Game
from catanatron.models.player import Player
from bots.v20 import Fast, Expert
from bots.v20_1 import Fast21
from bots.v20_2 import Expert22, SearchMixin
from bots.v20_3 import Fast23
from bots.v20_4 import Expert24
from bots.v20_5 import Fast25
from .v20_seeds import reserve
from .v18_gate import play, latency, schedule
from .v18_league import comparison


class Combined(SearchMixin, Fast21):
    pass


POLICIES = dict(fast=Fast, expert=Expert, opening=Fast21, closing=Expert22,
                combined=Combined, tactical=Fast23, gated=Expert24, optimized=Fast25)


def configure(weights):
    Expert24.weights = weights


def board(task):
    i, seed, names = task
    table, seat, styles = schedule(i)
    colors = Game([Player(c) for c in Color], seed=seed).state.colors
    actor = colors[seat]
    rivals = {colors[(seat+j+1) % 4]: style for j, style in enumerate(styles)}
    winners, times, changes = {}, {}, {}
    for name in names:
        moves = []
        winners[name], times[name] = play(seed, actor, rivals, POLICIES[name], moves=moves)
        if name == names[0]:
            reference = moves
        else:
            changes[name] = next(([a.action_type.name, b.action_type.name] for a, b in
                                  zip(reference, moves) if a != b), None)
            if not changes[name] and (len(reference) != len(moves) or winners[name] != winners[names[0]]):
                raise RuntimeError(f"Inconsistent replay {seed}")
    return dict(seed=seed, table=table, seat=seat, actor=actor.value, winners=winners,
                changes=changes), times


def summarize(rows, base, name):
    result = comparison(rows, base, name)
    wins, losses = result["gained"], result["lost"]
    n = wins + losses
    result["sign_p"] = sum(comb(n, k) for k in range(wins, n+1)) / 2**n
    result["changes"] = sum(bool(r["changes"][name]) for r in rows)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--boards", type=int, default=192)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--gate", type=Path)
    parser.add_argument("names", nargs="+", choices=POLICIES)
    args = parser.parse_args()
    names = args.names
    if len(set(names)) != len(names) or len(names) < 2:
        parser.error("Use a baseline followed by distinct candidates")
    if min(args.start, args.boards, args.workers) < 1 or args.boards % 12:
        parser.error("Use positive counts and complete blocks of 12 boards")
    folder = Path(".local/v20")
    if ("gated" in names) != bool(args.gate):
        parser.error("Supply --gate exactly when evaluating gated")
    weights = ()
    if args.gate:
        model = json.loads(args.gate.read_text())
        if any(args.start <= seed < args.start + args.boards
               for seed in model["training_seeds"] + model["validation_seeds"]):
            parser.error("Model seed overlap")
        weights = model["weights"]
        if not weights:
            parser.error("Empty gate")
    rows = []
    hist = {n: Counter() for n in names}
    with reserve(folder, "cycle", args.start, args.boards) as (path, out), ProcessPoolExecutor(
            args.workers, initializer=configure, initargs=(weights,)) as pool:
        for row, times in pool.map(board, [(i, args.start+i, names) for i in range(args.boards)]):
            rows.append(row)
            print(json.dumps(row), file=out, flush=True)
            for n in names:
                hist[n].update(times[n])
    report = dict(baseline=names[0], latency={n: latency(h) for n, h in hist.items()},
                  results={n: summarize(rows, names[0], n) for n in names[1:]})
    # Screening only. A second, fresh confirmation is always required.
    report["retest"] = [n for n, result in report["results"].items()
                        if not result["incomplete_pairs"] and result["sign_p"] < .05 / (len(names)-1)]
    path.with_suffix(".json").write_text(json.dumps(report, indent=2)+"\n")
    print(report)


if __name__ == "__main__":
    main()
