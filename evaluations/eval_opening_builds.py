"""Replay openings through the first production build and game end in two markets."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from functools import partial
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

import numpy as np

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T, RESOURCES

from versions import export_policy


def play(seed, compare_coverage=False, disagreements_only=False):
    baseline = import_module("old.player").BotPlayer
    new = import_module("opening.player").BotPlayer
    game = Game([baseline(c) for c in Color], seed=seed)
    decisions = {}
    for step in range(8):
        actor = game.state.current_color()
        previous = game.state.current_player().decide(game, game.playable_actions)
        if compare_coverage:
            # Rotate the focal return pick. Skip boards where this seat could
            # not legally choose both a four- and a five-resource opening.
            if step == 4 + seed % 4:
                board = game.state.board
                first = next(n for n, (c, _) in board.buildings.items() if c == actor)
                resources = {t.resource for t in board.map.adjacent_tiles[first] if t.resource}
                choices = {4: [], 5: []}
                for action in game.playable_actions:
                    coverage = resources.union(t.resource for t in board.map.adjacent_tiles[action.value]
                                               if t.resource)
                    if len(coverage) in choices:
                        choices[len(coverage)].append(action)
                if choices[4] and choices[5]:
                    player = game.state.current_player()
                    decisions = {str(k): (game.copy(), player.decide(game, options))
                                 for k, options in choices.items()}
        elif not decisions:
            candidate = new(actor).decide(game, game.playable_actions)
            if previous != candidate:
                decisions = {"old": (game.copy(), previous), "new": (game.copy(), candidate)}
        game.execute(previous)
        game.play_tick()
    counts = Counter(boards=1, changed=int(bool(decisions)))
    if compare_coverage:
        counts[f"eligible_seat_{4 - seed % 4}"] += int(bool(decisions))
    # Measure all four seats on every frozen opening, including boards without
    # disagreements. Analyze opening trade policies on these identical layouts.
    cases = decisions if compare_coverage or disagreements_only else {"survey": (game, None), **decisions}
    for name, (position, move) in cases.items():
        for market in ("ordinary", "closed"):
            branch = position.copy()
            branch.random = branch.state.random = random.Random(seed * 107 + 3)
            branch.state.players = [baseline(c) for c in branch.state.colors]
            if move:
                branch.execute(move)
                while branch.state.is_initial_build_phase:
                    branch.play_tick()
            board = branch.state.board
            coverage = {c: {t.resource for n, (owner, _) in board.buildings.items() if owner == c
                            for t in board.map.adjacent_tiles[n] if t.resource} for c in Color}
            turns = Counter()
            first_build = {}

            def decide(player, g, actions):
                if market == "closed":
                    decline = next((a for a in actions if a.action_type == T.REJECT_TRADE), None)
                    if decline:
                        return decline
                action = player.decide(g, actions)
                if action.action_type == T.ROLL:
                    turns[player.color] += 1
                if action.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
                    first_build.setdefault(player.color, turns[player.color])
                return action

            winner = branch.play(decide_fn=decide)
            if winner is None:
                raise RuntimeError(f"Unfinished board {seed}, {name}, {market}")
            counts["finished"] += 1
            for c in ([move.color] if move else Color):
                if name == "survey":
                    groups = [("coverage", len(coverage[c]))]
                    if len(coverage[c]) == 4:
                        groups.append(("missing", next(r for r in RESOURCES if r not in coverage[c])))
                else:
                    groups = [("policy", name)]
                for group in groups:
                    key = (market, *group)
                    counts[key, "seats"] += 1
                    counts[key, "wins"] += c == winner
                    counts[key, "by_round_5"] += first_build.get(c, 999) <= 5
                    counts[key, "by_round_8"] += first_build.get(c, 999) <= 8
    return counts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", type=int, default=330000)
    p.add_argument("--boards", type=int, default=160)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--compare-coverage", action="store_true",
                   help="force the best legal five-resource and four-resource return from the same first pick")
    p.add_argument("--reference", default="v_12", help="policy for all continuation moves")
    p.add_argument("--candidate", help="committed policy for choosing the alternative opening")
    p.add_argument("--disagreements-only", action="store_true",
                   help="run continuations only when the two opening picks differ")
    args = p.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, sys.orig_argv, {**os.environ, "PYTHONHASHSEED": "0"})
    with TemporaryDirectory() as d:
        for name in ("old", "opening"):
            export_policy(d, (args.candidate or args.reference) if name == "opening" else args.reference, name)
        if not args.candidate:
            Path(d, "opening", "opening_plan.py").write_bytes((Path(__file__).resolve().parents[1] / "bots/opening_plan.py").read_bytes())
        sys.path.insert(0, d)
        with ProcessPoolExecutor(args.workers) as pool:
            rows = list(pool.map(partial(play, compare_coverage=args.compare_coverage,
                                         disagreements_only=args.disagreements_only),
                                 range(args.start, args.start + args.boards)))
            results = sum(rows, Counter())
    print("Boards", results["boards"], "paired openings", results["changed"],
          "completed games", results["finished"])
    if args.compare_coverage:
        print("Eligible opening seats 1 to 4", [results[f"eligible_seat_{i}"] for i in range(1, 5)])
    for key in sorted({k[0] for k in results if isinstance(k, tuple)}):
        print(*key, "seats, builds by turn 5, builds by turn 8, wins:",
              *(results[key, metric] for metric in ("seats", "by_round_5", "by_round_8", "wins")))

    # Resample whole boards. Seats on the same board share dice and opponents.
    rng = np.random.default_rng(2341)
    picks = rng.integers(len(rows), size=(4000, len(rows)))
    for market in ("ordinary", "closed"):
        comparisons = (("policy", "5", "4"),) if args.compare_coverage else (
            ("coverage", 5, 4), ("policy", "new", "old"))
        for group, high, low in comparisons:
            for stat in ("wins", "by_round_5"):
                def boot_rate(label):
                    key = market, group, label
                    wins = np.array([row[key, stat] for row in rows])[picks].sum(axis=1)
                    seats = np.array([row[key, "seats"] for row in rows])[picks].sum(axis=1)
                    return np.divide(wins, seats, out=np.full(len(wins), np.nan), where=seats > 0)
                delta = boot_rate(high) - boot_rate(low)
                if np.isfinite(delta).any():
                    lo, hi = 100 * np.nanquantile(delta, (.025, .975))
                    print(market, group, high, "minus", low, stat, "95% interval pp", round(lo, 2), round(hi, 2))
