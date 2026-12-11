"""Train on rotated four-player tables and evaluate the selected policy on fresh boards."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

from catanatron import Color, Game
from versions import export_policy

# Independent traits can be inherited together by the next generation.
TRAITS = {
    "cities": ("development.py", "score = 5. + min", "score = 2.5 + min"),
    "cards": ("development.py", "score = 5. + min", "score = 8. + min"),
    "ore": ("land_strategy.py", "1.02, 1., .85, 1.35, 1.26", ".92, .92, .85, 1.55, 1.85"),
    "expansion": ("land_strategy.py", "1.02, 1., .85, 1.35, 1.26", "1.35, 1.32, .95, 1.25, 1.12"),
}


def prepare(directory, name, traits, revision="v_10"):
    export_policy(directory, revision, name)
    for trait in traits:
        filename, old, new = TRAITS[trait]
        path = Path(directory, name, filename)
        source = path.read_text()
        if source.count(old) != 1:
            raise ValueError(f"Cannot apply {trait} to {filename}")
        path.write_text(source.replace(old, new))


def board(task):
    seed, lineup = task
    classes = [import_module(name + ".player").BotPlayer for name in lineup]
    wins = Counter()
    for rotation in range(4):
        indices = [(seat + rotation) % 4 for seat in range(4)]
        colors = list(Color)
        game = Game([classes[i](c) for c, i in zip(colors, indices)], seed=seed)
        winner = game.play()
        if winner is None:
            raise RuntimeError(f"Unfinished game on {seed}, rotation {rotation}")
        wins[lineup[indices[colors.index(winner)]]] += 1
    return wins


def stage(pool, start, count, names):
    def lineup(i):
        if len(names) == 4:
            return names
        a, b = names
        return ((a, b, a, b), (a, b, b, b), (a, b, a, b), (a, a, a, b))[i % 4]
    rows = list(pool.map(board, [(start+i, lineup(i)) for i in range(count)]))
    wins = sum(rows, Counter())
    print(start, names, dict(wins), flush=True)
    if len(names) == 2:
        rng = random.Random(start)
        groups = [[r[names[0]] for r in rows[k::4]] for k in range(4)]
        samples = sorted(sum(sum(rng.choices(g, k=len(g))) for g in groups)/(4*count)
                         for _ in range(4000))
        print("Board-bootstrap 95% interval", samples[99], samples[3899], flush=True)
    return sorted(names, key=lambda n: (-wins[n], n))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=7)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        sys.path.insert(0, directory)
        for name in TRAITS:
            prepare(directory, name, [name])
        for name in ("v_9", "v_10"):
            prepare(directory, name, [], name)
        with ProcessPoolExecutor(args.workers) as pool:
            ranking = stage(pool, 250000, 128, tuple(TRAITS))
            parents = stage(pool, 251000, 128, tuple(ranking[:2]))
            partner = next(n for n in ranking if TRAITS[n][0] != TRAITS[parents[0]][0])
            prepare(directory, "offspring", [parents[0], partner])
            print("Offspring inherits", parents[0], partner, flush=True)
            champion = stage(pool, 252000, 128, ("offspring", parents[0]))[0]
            for previous in ("v_9", "v_10"):
                stage(pool, 254000 if previous == "v_9" else 255000, 256, (champion, previous))


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
    main()
