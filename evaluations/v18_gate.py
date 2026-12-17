"""Independent v18 whole-game pilot. Reserve a new --start block after tuning."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import ceil, log, sqrt
import os
from pathlib import Path
from random import Random
import sys
from time import perf_counter_ns

from catanatron import Color, Game
from catanatron.game import TURNS_LIMIT
from catanatron.models.enums import ActionRecord, ActionType
from catanatron.models.player import Player
from catanatron.players.weighted_random import WeightedRandomPlayer

from bots.player import BotPlayer as V17
from .eval_trade_styles import styled_decision


START = 18_500_000
# Every style uses v17 except the weighted random seat.
TABLES = (
    ("normal", "normal", "normal"),
    ("premium", "cautious", "reluctant"),
    ("weighted_random", "normal", "wheat_premium"),
)


def schedule(index):
    """One focal seat per independent board. Cross all table/seat pairs in 12."""
    block, table = divmod(index, len(TABLES))
    offset, seat = divmod(block, 4)
    styles = TABLES[table]
    offset %= len(styles)
    return table, seat, styles[offset:] + styles[:offset]


def play(seed, actor, rivals, policy, *, historical=None, moves=None, history=None):
    historical = historical or {}
    players = []
    for color in Color:
        cls = policy if color == actor else (
            WeightedRandomPlayer if rivals[color] == "weighted_random" else historical.get(rivals[color], V17))
        players.append(cls(color))
    game = Game(players, seed=seed)
    # Draw by roll index, independently of trade, steal and opponent RNG use.
    dice = Random(seed ^ 0x18A47192)
    timing = Counter()
    while game.winning_color() is None and game.state.num_turns < TURNS_LIMIT:
        player = game.state.current_player()
        if player.color == actor:
            start = perf_counter_ns()
            action = player.decide(game, game.playable_actions)
            timing[(perf_counter_ns() - start + 99_999) // 100_000] += 1
        else:
            style = rivals[player.color]
            if style in historical:
                style = "normal"
            action = styled_decision("normal" if style == "weighted_random" else style,
                                     player, game, game.playable_actions)
        if history is not None:
            history.append(action)
        if moves is not None and player.color == actor:
            moves.append(action)
        record = None
        if action.action_type == ActionType.ROLL:
            record = ActionRecord(action, (dice.randint(1, 6), dice.randint(1, 6)))
        game.execute(action, action_record=record)
    winner = game.winning_color()
    return (None if winner is None else winner.value), timing


def pair(index, seed, candidate):
    table, seat, styles = schedule(index)
    colors = Game([Player(color) for color in Color], seed=seed).state.colors
    actor = colors[seat]
    rivals = {colors[(seat + i + 1) % 4]: style for i, style in enumerate(styles)}
    baseline, old_time = play(seed, actor, rivals, V17)
    challenger, new_time = play(seed, actor, rivals, candidate)
    return dict(seed=seed, table=table, seat=seat, actor=actor.value, opponents=styles,
                v17_winner=baseline, v18_winner=challenger), old_time, new_time


def evaluate(task):
    from bots.v18 import BotPlayer
    return pair(*task, BotPlayer)


def latency(hist):
    calls = sum(hist.values())
    threshold = ceil(calls * .95)
    for bucket, count in sorted(hist.items()):
        threshold -= count
        if threshold <= 0:
            return dict(calls=calls, p95_ms_upper=bucket / 10)
    return dict(calls=0, p95_ms_upper=None)


def summarize(rows):
    outcomes = Counter()
    for row in rows:
        if None in (row["v17_winner"], row["v18_winner"]):
            continue
        outcomes[row["actor"] == row["v17_winner"], row["actor"] == row["v18_winner"]] += 1
    n = sum(outcomes.values())
    gained, lost = outcomes[False, True], outcomes[True, False]
    summary = dict(pairs=len(rows), incomplete_pairs=len(rows)-n, gained=gained, lost=lost,
                   v17_wins=outcomes[True, True]+lost, v18_wins=outcomes[True, True]+gained,
                   paired_difference=None, hoeffding_95=None)
    if n and n == len(rows):
        # One independent [-1,1] difference per board. Conservative even with
        # one sample per table/seat or no discordant pairs in a tiny pilot.
        delta = (gained-lost) / n
        width = sqrt(2 * log(40) / n)
        summary.update(paired_difference=delta, hoeffding_95=[max(-1., delta-width), min(1., delta+width)])
    return summary


def check_block(directory, start, count):
    for path in directory.glob("selfplay-*.jsonl"):
        for line in path.read_text().splitlines():
            seed = json.loads(line)["seed"]
            if start <= seed < start + count:
                raise ValueError(f"Seed {seed} already used for self-play in {path.name}")
    for pattern in ("league-*.json", "pilot*.json"):
        for path in directory.glob(pattern):
            for row in json.loads(path.read_text())["boards"]:
                if start <= row["seed"] < start + count:
                    raise ValueError(f"Seed {row['seed']} already evaluated in {path.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boards", type=int, default=12)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--start", type=int, default=START)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if min(args.boards, args.workers) < 1 or args.start < 0:
        parser.error("use positive --boards and --workers and a nonnegative --start")
    model = Path(__file__).resolve().parents[1] / ".local/v18/model.json"
    check_block(model.parent, args.start, args.boards)
    if args.output is None:
        args.output = model.parent / f"pilot-{args.start}.json"
    if args.output.exists():
        parser.error('Choose an unused output path')
    digest = sha256(model.read_bytes()).hexdigest()
    baseline, candidate = Counter(), Counter()
    rows = []
    with ProcessPoolExecutor(args.workers) as pool:
        for row, old_time, new_time in pool.map(evaluate, ((i, args.start+i) for i in range(args.boards))):
            rows.append(row)
            baseline.update(old_time)
            candidate.update(new_time)
    if sha256(model.read_bytes()).hexdigest() != digest:
        raise RuntimeError("Model changed during evaluation")
    report = dict(pilot=True, model_sha256=digest, summary=summarize(rows),
                  latency={"v17":latency(baseline), "v18":latency(candidate)},
                  by_table=[summarize([r for r in rows if r["table"] == i]) for i in range(len(TABLES))],
                  by_seat=[summarize([r for r in rows if r["seat"] == i]) for i in range(4)])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(dict(report, boards=rows), indent=2)+"\n")
    print(json.dumps({k:report[k] for k in ("summary","latency")}, indent=2))
    if report["summary"]["incomplete_pairs"]:
        raise SystemExit("Unfinished games. See " + str(args.output))


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, sys.orig_argv, {**os.environ, "PYTHONHASHSEED":"0"})
    main()
