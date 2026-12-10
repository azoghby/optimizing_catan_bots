"""Compare the current Winter strategy against a frozen Python policy on paired boards."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from catanatron import Color, Game
from winter import WinterPlayer

BASELINE = "95e4d8bb39530ed0cbd5736d41a15208784b37e5"


def export_baseline(directory, revision=BASELINE, name="baseline"):
    package = Path(directory, name)
    package.mkdir()
    (package / "__init__.py").touch()
    names = subprocess.check_output(["git", "ls-tree", "--name-only", revision], text=True,
                                    cwd=Path(__file__).parent).splitlines()
    modules = [name[:-3] for name in names if name.endswith(".py")
               and not name.startswith(("eval_", "test_")) and name != "server.py"]
    for module in modules:
        filename = module + ".py"
        source = subprocess.check_output(["git", "show", f"{revision}:{filename}"],
                                         cwd=Path(__file__).parent, text=True)
        for dependency in modules:
            source = source.replace(f"from {dependency} import", f"from .{dependency} import")
        (package / filename).write_text(source)


def play_pair(task):
    seed, mixed, opponent, frozen_candidate = task
    if frozen_candidate:
        from candidate.winter import WinterPlayer as Current
    else:
        Current = WinterPlayer
    if opponent == "value":
        from catanatron.players.value import ValueFunctionPlayer as Previous
    else:
        from baseline.winter import WinterPlayer as Previous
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
            pairs = list(pool.map(play_pair, [(a.start+i, i % 2 == 1, a.opponent, bool(a.candidate)) for i in range(a.seeds)]))
        sys.path.remove(temp)

    total = sum((r for r, _ in pairs), Counter())
    histogram = sum((h for _, h in pairs), Counter())
    print(f"Boards {a.start}..{a.start+a.seeds-1}; {total['unfinished']} unfinished")
    for size in (1, 2, 3):
        print(f"{size} current seats: {total[size,'wins']}/{total[size,'games']} wins")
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
