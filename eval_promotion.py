"""Paired, lone-seat promotion matches on unfamiliar four-player tables."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
import os
import random
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from catanatron import Color, Game
from catanatron.models.player import Player
from versions import export_policy


# Rotate the sole evaluated seat. Both policies see the exact same three
# opponents, board and random stream at the start of each pair.
TABLES = (
    (("v_11", "normal"), ("v_11", "normal"), ("v_11", "normal")),
    (("v_7", "premium"), ("v_9", "cautious"), ("v_10", "reluctant")),
    (("v_6", "reluctant"), ("v_9", "normal"), ("v_11", "wheat_premium")),
)


def play(task):
    from eval_trade_styles import styled_decision

    seed, position, tables = task
    colors = list(Color)
    group = position % len(tables)
    # The engine shuffles colors into starting seats. Rotate the physical
    # opening pick so every table has exactly equal exposure to each seat.
    order = Game([Player(c) for c in colors], seed=seed).state.colors
    seat = (position // len(tables)) % len(colors)
    hero = order[seat]
    table = tables[group]
    offset = position // (len(tables) * len(colors)) % len(table)
    opponents = {order[(seat + i + 1) % 4]: table[(offset+i) % len(table)] for i in range(3)}
    winners = []
    timing = Counter()
    for name in ("reference", "candidate"):
        players = []
        for color in colors:
            package = name if color == hero else "frozen_" + opponents[color][0]
            players.append(import_module(package + ".player").BotPlayer(color))
        game = Game(players, seed=seed)

        def decide(player, game, actions):
            if player.color != hero:
                return styled_decision(opponents[player.color][1], player, game, actions)
            start = perf_counter_ns()
            action = player.decide(game, actions)
            if name == "candidate":
                timing[(perf_counter_ns() - start) // 100000] += 1
            return action

        winner = game.play(decide_fn=decide)
        if winner is None:
            raise RuntimeError(f"Unfinished game at {seed}, {name}")
        winners.append(int(winner == hero))
    return group, winners, timing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", action="store_true",
                        help="rotate the candidate around a four-way table with v_9, v_10 and v_11")
    parser.add_argument("--candidate", required=True, help="committed revision")
    parser.add_argument("--reference", default="v_11")
    parser.add_argument("--start", type=int, default=306000)
    parser.add_argument("--boards", type=int, default=600)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--ordinary-opponents", metavar="VERSION",
                        help="seat three copies of this ordinary policy for a separate paired test")
    args = parser.parse_args()
    tables = (((args.ordinary_opponents, "normal"),) * 3,) if args.ordinary_opponents else TABLES
    if args.league and args.ordinary_opponents:
        parser.error("choose either a four-way league or ordinary opponents")
    if args.boards < 12 or args.boards % 12 or args.workers < 1:
        parser.error("use a positive multiple of 12 boards and at least one worker")
    with TemporaryDirectory() as d:
        for version in sorted({v for table in tables for v, _ in table}):
            export_policy(d, version, "frozen_" + version)
        export_policy(d, args.reference, "reference")
        export_policy(d, args.candidate, "candidate")
        sys.path.insert(0, d)
        with ProcessPoolExecutor(args.workers) as pool:
            if args.league:
                from eval_league import stage
                stage(pool, args.start, args.boards, ("candidate", "frozen_v_9", "frozen_v_10", "frozen_v_11"))
                return
            rows = list(pool.map(play, [(args.start+i, i, tables) for i in range(args.boards)]))
    groups = []
    for i, table in enumerate(tables):
        pairs = [wins for group, wins, _ in rows if group == i]
        groups.append([b-a for a,b in pairs])
        print(table, "reference and candidate wins", list(map(sum, zip(*pairs))), "/", len(pairs))
    rng = random.Random(8829)
    diffs = sorted(sum(sum(rng.choices(g, k=len(g))) for g in groups)/args.boards
                   for _ in range(5000))
    hist = sum((timing for _, _, timing in rows), Counter())
    calls = sum(hist.values())
    cumulative = 0
    for bucket in sorted(hist):
        cumulative += hist[bucket]
        if cumulative >= .95 * calls:
            break
    print(f"Paired gain {sum(map(sum, groups))/args.boards:+.2%}, "
          f"95% interval {diffs[124]:+.2%} to {diffs[4874]:+.2%}; "
          f"{2*args.boards} finished; {calls} candidate decisions, p95 < {(bucket+1)/10:.1f} ms")


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    main()
