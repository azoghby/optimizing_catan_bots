"""Compare the current bot against a frozen Python policy on paired boards."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
from versions import export_policy
import random
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from player import BotPlayer

BASELINE = "7204a012b560ee6be7650c8ff2ec9b5f4448d7db"


def export_baseline(directory, revision=BASELINE, name="baseline"):
    export_policy(directory, revision, name)


def play_pair(task):
    seed, mixed, opponent, frozen_candidate, cautious = task
    if frozen_candidate:
        from candidate.player import BotPlayer as Current
    else:
        Current = BotPlayer
    if opponent == "value":
        from catanatron.players.value import ValueFunctionPlayer as Previous
    else:
        from baseline.player import BotPlayer as Previous
    colors = list(Color)
    # Complementary assignments give each policy exactly one turn in each
    # seat across the pair, even on asymmetric tables.
    first = {colors[seed % 4]} if mixed else {colors[seed % 4], colors[(seed + 2) % 4]}
    result = Counter()
    timing = Counter()
    for current in (first, set(colors) - first):
        size = len(current)
        game = Game([(Current if c in current else Previous)(c) for c in colors], seed=seed)

        def decide(player, position, actions):
            if cautious and any(a.action_type == T.REJECT_TRADE for a in actions):
                for record in reversed(position.state.action_records):
                    kind = record.action.action_type
                    if kind == T.END_TURN:
                        break
                    if kind in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
                        return next(a for a in actions if a.action_type == T.REJECT_TRADE)
            if opponent == "value" and player.color not in current:
                # Upstream's simulations advance the supplied RNG. Decouple
                # hypothetical dice from the real game stream for this opponent.
                position = position.copy()
                position.random = position.state.random = random.Random(len(position.state.action_records))
            start = perf_counter_ns()
            action = player.decide(position, actions)
            if player.color in current:
                us = (perf_counter_ns() - start) // 1000
                timing[us // 50] += 1
                result["microseconds"] += us
            return action

        winner = game.play(decide_fn=decide)
        turns = Counter()
        confirmed_this_turn = set()
        first_house = {}
        first_build = {}
        for record in game.state.action_records:
            action = record.action
            side = "candidate" if action.color in current else "opponent"
            if action.action_type == T.END_TURN:
                confirmed_this_turn.clear()
            if action.action_type == T.ROLL:
                turns[action.color] += 1
            if turns[action.color] and action.action_type in (T.BUILD_CITY, T.BUILD_SETTLEMENT):
                first_build.setdefault(action.color, turns[action.color])
                if action.action_type == T.BUILD_SETTLEMENT:
                    first_house.setdefault(action.color, turns[action.color])
            if action.action_type == T.OFFER_TRADE:
                offer = tuple(action.value)
                result[side, "offers"] += 1
                result[side, "one_for_two"] += sum(offer[:5]) == 1 and sum(offer[5:]) == 2
            elif action.action_type == T.CONFIRM_TRADE:
                confirmed_this_turn.add(action.color)
                result[side, "confirmed"] += 1
                result[side, "as_offered"] += tuple(action.value[:10]) == offer
        if winner in confirmed_this_turn:
            result["candidate" if winner in current else "opponent", "trade_then_win"] += 1
        for color in colors:
            side = "candidate" if color in current else "opponent"
            result[side, "seats"] += 1
            result[side, "early_house"] += first_house.get(color, 999) <= 8
            result[side, "early_build"] += first_build.get(color, 999) <= 8
        result[size, "games"] += 1
        result[size, "wins"] += winner in current
        result["wins"] += winner in current
        result["unfinished"] += winner is None
    return result, timing


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", type=int, default=73000)
    p.add_argument("--seeds", type=int, default=80)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--opponent", choices=("frozen", "value"), default="frozen")
    p.add_argument("--baseline", default=BASELINE)
    p.add_argument("--candidate", help="evaluate this committed policy instead of the working tree")
    p.add_argument("--cautious-table", action="store_true",
                   help="all responders decline offers after a city or settlement this turn")
    a = p.parse_args()
    if a.seeds < 2 or a.workers < 1:
        p.error("use at least two boards and one worker")
    with TemporaryDirectory() as temp:
        if a.opponent == "frozen":
            export_baseline(temp, a.baseline)
        if a.candidate:
            export_baseline(temp, a.candidate, "candidate")
        sys.path.insert(0, temp)
        with ProcessPoolExecutor(a.workers) as pool:
            pairs = list(pool.map(play_pair, [(a.start+i, i % 2 == 1, a.opponent, bool(a.candidate), a.cautious_table) for i in range(a.seeds)]))
        sys.path.remove(temp)

    total = sum((r for r, _ in pairs), Counter())
    histogram = sum((h for _, h in pairs), Counter())
    print(f"Boards {a.start}..{a.start+a.seeds-1}; {total['unfinished']} unfinished")
    for size in (1, 2, 3):
        print(f"{size} current seats: {total[size,'wins']}/{total[size,'games']} wins")
    for side in ("candidate", "opponent"):
        print(f"{side} by own turn 8: {total[side,'early_house']} seats with a new settlement, "
              f"{total[side,'early_build']} with any point build across {total[side,'seats']} seats")
        print(f"{side} issued {total[side,'offers']} offers, {total[side,'one_for_two']} giving one for two; "
              f"{total[side,'confirmed']} confirmed, {total[side,'as_offered']} on original terms; {total[side,'trade_then_win']} wins on a turn with a deal")
    # Resample board pairs within each table composition, preserving assignment.
    groups = [[r["wins"]/2 for r, _ in pairs[i::2]] for i in (0, 1)]
    rng = random.Random(2026)
    samples = sorted(sum(sum(rng.choices(g, k=len(g))) for g in groups)/a.seeds for _ in range(10000))
    print(f"Pooled {total['wins']/(2*a.seeds):.1%}, paired bootstrap 95% interval "
          f"{samples[249]:.1%}..{samples[9749]:.1%}")
    calls = sum(histogram.values())
    cumulative = 0
    for bucket, count in sorted(histogram.items()):
        cumulative += count
        if cumulative >= .95 * calls:
            print(f"New strategy {calls} calls, mean {total['microseconds']/calls/1000:.3f} ms, "
                  f"p95 < {(bucket+1)*.05:.2f} ms")
            break


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    main()
