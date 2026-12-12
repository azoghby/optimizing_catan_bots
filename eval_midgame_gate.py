"""Frozen full-game release test for the offline midgame learner.

The release schedule is fixed before training. --smoke exercises the same
match path with v_16 in the candidate seat on a separate range of boards.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
import json
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np
from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionRecord, ActionType
from catanatron.models.player import Player
from catanatron.players.weighted_random import WeightedRandomPlayer

from eval_trade_styles import styled_decision
from versions import export_policy


START = 787000
BOARDS = 360
REFERENCES = ("v_15", "v_16")
TABLES = (
    (("v_15", "normal"), ("v_16", "normal"), ("v_15", "normal")),
    (("v_7", "premium"), ("v_11", "cautious"), ("v_9", "reluctant")),
    (("upstream_weighted_random", "normal"), ("v_15", "normal"), ("v_16", "wheat_premium")),
)


def make_player(name, color, candidate_module):
    if name == "learned":
        from original_learner.midgame_policy import LearnedPlayer
        return LearnedPlayer(color)
    if name == "upstream_weighted_random":
        return WeightedRandomPlayer(color)
    module = candidate_module if name == "candidate" else "player"
    return import_module("frozen_" + name + "." + module).BotPlayer(color)


def evaluate(task):
    index, seed, candidate, references, candidate_module = task
    table_index = index % len(TABLES)
    table = TABLES[table_index]
    order = Game([Player(c) for c in Color], seed=seed).state.colors
    seat = index // len(TABLES) % 4
    offset = index // (len(TABLES) * 4) % 3
    actor = order[seat]
    rivals = {order[(seat + i + 1) % 4]: table[(offset + i) % 3] for i in range(3)}
    wins = []
    timing = Counter()
    for idx, version in enumerate((*references, candidate)):
        players = [make_player(version if c == actor else rivals[c][0], c, candidate_module) for c in Color]
        game = Game(players, seed=seed)
        dice = random.Random(seed ^ 0x47192)
        while not game.winning_color() and game.state.num_turns < TURNS_LIMIT:
            player = game.state.current_player()
            if player.color == actor and idx == 2:
                start = perf_counter_ns()
                action = player.decide(game, game.playable_actions)
                # Upper-bound latency in tenths of a millisecond.
                timing[(perf_counter_ns() - start + 99999) // 100000] += 1
            else:
                style = "normal" if player.color == actor else rivals[player.color][1]
                action = styled_decision(style, player, game, game.playable_actions)
            record = None
            if action.action_type == ActionType.ROLL:
                record = ActionRecord(action, (dice.randint(1, 6), dice.randint(1, 6)))
            game.execute(action, action_record=record)
        winner = game.winning_color()
        wins.append(None if winner is None else int(winner == actor))
    return table_index, seat, wins, timing


def report(rows, references):
    groups = {}
    unfinished = 0
    hist = Counter()
    for table, seat, wins, times in rows:
        hist.update(times)
        unfinished += wins.count(None)
        # An unfinished game has no winner and independently fails the gate.
        groups.setdefault((table, seat), []).append([w or 0 for w in wins])
    for table, lineup in enumerate(TABLES):
        outcomes = np.concatenate([groups[table, seat] for seat in range(4)])
        print(lineup, f"wins ({references[0]}, {references[1]}, candidate)", outcomes.sum(axis=0).tolist(), "/", len(outcomes))
    rng = np.random.default_rng(29183)
    sampled = np.zeros((10000, 2))
    differences = np.zeros(2)
    gained = np.zeros(2, dtype=int)
    lost = np.zeros(2, dtype=int)
    for values in groups.values():
        arr = np.asarray(values)
        diffs = arr[:, [2]] - arr[:, :2]
        differences += diffs.sum(axis=0)
        gained += (diffs > 0).sum(axis=0)
        lost += (diffs < 0).sum(axis=0)
        draws = rng.integers(len(arr), size=(len(sampled), len(arr)))
        sampled += diffs[draws].sum(axis=1)
    intervals = np.quantile(sampled / len(rows), [.025, .975], axis=0)
    for j, reference in enumerate(references):
        print(f"vs {reference} paired win difference {differences[j]/len(rows):+.2%}, "
              f"95% board interval {intervals[0,j]:+.2%} to {intervals[1,j]:+.2%}, "
              f"{gained[j]} new wins and {lost[j]} lost wins")
    calls = sum(hist.values())
    count = 0
    for bucket, frequency in sorted(hist.items()):
        count += frequency
        if count >= calls * .95:
            break
    print(f"{3*len(rows)-unfinished}/{3*len(rows)} completed, {calls} candidate calls, p95 ≤{bucket/10:.1f} ms")
    return unfinished == 0 and bucket <= 500 and bool(np.all(intervals[0] > 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", default="player", help="candidate module exporting BotPlayer")
    parser.add_argument("--references", nargs=2, default=REFERENCES, help="two frozen comparison policies")
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--candidate", help="evaluate a committed bot revision on a fresh seed block")
    parser.add_argument("--start", type=int, help="first untouched board of the 360-board gate")
    parser.add_argument("--output", type=Path, help="optional board results for reproducing individual matches")
    parser.add_argument("--smoke", action="store_true", help="12 disjoint boards, candidate is frozen v_16")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    if not args.module.isidentifier() or ((args.module != "player" or tuple(args.references) != REFERENCES) and not args.candidate):
        parser.error("use custom references or a policy module with --candidate and --start")
    boards, start, candidate = (12, 785900, "v_16") if args.smoke else (BOARDS, START, "learned")
    if args.candidate or args.start is not None:
        if args.smoke or not args.candidate or args.start is None:
            parser.error("use --candidate and --start together for a new gate")
        start, candidate = args.start, "candidate"
    with TemporaryDirectory() as directory:
        if candidate == "candidate":
            export_policy(directory, args.candidate, "frozen_candidate")
        elif candidate == "learned":
            export_policy(directory, "7a41435", "original_learner")
        packages = {name for table in TABLES for name, _ in table} | set(args.references)
        for name in sorted(packages - {"upstream_weighted_random"}):
            export_policy(directory, name, "frozen_" + name)
        sys.path.insert(0, directory)
        with ProcessPoolExecutor(args.workers) as pool:
            rows = list(pool.map(evaluate, [(i, start+i, candidate, args.references, args.module) for i in range(boards)]))
    if args.output:
        with args.output.open("w") as stream:
            for index, (table, seat, wins, _) in enumerate(rows):
                item = {"seed": start + index, "seat": seat, "table": TABLES[table],
                        "opponent_offset": index // (len(TABLES) * 4) % 3,
                        "versions": [*args.references, args.candidate or candidate], "candidate_module": args.module, "wins": wins}
                print(json.dumps(item), file=stream)
    passed = report(rows, args.references)
    if args.smoke:
        if any(wins[1] != wins[2] or None in wins for _, _, wins, _ in rows):
            raise AssertionError("identical v_16 runs differed or game unfinished")
        print("Frozen replica smoke passed")
    else:
        print("Promotion gate", "PASS" if passed else "FAIL")


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    main()
