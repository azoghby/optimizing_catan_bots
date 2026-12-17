"""Train from disagreement games, reserving the final block for validation."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
from bots.v20_4 import features, trust


def vector(fork):
    return features(fork["base"], fork["alternative"], fork["points"], fork["deltas"])


def target(fork):
    return sum(b-a for a, b in fork["outcomes"]) / len(fork["outcomes"])


def fit(rows):
    # Resample entire boards. Every contributing board has equal total weight.
    stats = []
    for row in rows:
        if not row["forks"]:
            continue
        x = np.array([vector(f) for f in row["forks"]])
        y = np.array([target(f) for f in row["forks"]])
        stats.append((x.T @ x / len(y), x.T @ y / len(y)))
    if not stats:
        raise ValueError("No disagreements on training boards")
    rng = np.random.default_rng(204)
    ridge = 8 * np.eye(len(stats[0][1]))
    weights = []
    for _ in range(64):
        draw = [stats[i] for i in rng.integers(len(stats), size=len(stats))]
        weights.append(np.linalg.solve(ridge + sum(a for a, _ in draw), sum(b for _, b in draw)).tolist())
    return weights


def validate(rows, weights):
    counts = Counter()
    for row in rows:
        for f in row["forks"]:
            keep = trust(weights, vector(f))
            counts["forks"] += 1
            counts["accepted"] += keep
            for a, b in f["outcomes"]:
                counts["futures"] += 1
                counts["fast"] += a
                counts["expert"] += b
                counts["gated"] += b if keep else a
    return dict(counts)


def train(rows, holdout):
    seeds = [r["seed"] for r in rows]
    if not 0 < holdout < len(rows) or seeds != sorted(set(seeds)):
        raise ValueError("Use increasing unique seeds and a nonempty holdout and training set")
    # Keep the holdout out of every generation. Each earlier checkpoint
    # is measured only on the next unseen block before folding it into training.
    training = rows[:-holdout]
    progress = []
    for end in range(20, len(training), 20):
        if any(r["forks"] for r in training[:end]):
            progress.append(dict(boards=end, next_block=validate(training[end:end+20], fit(training[:end]))))
    weights = fit(training)
    return dict(weights=weights, checkpoints=progress, training_seeds=seeds[:-holdout], validation_seeds=seeds[-holdout:],
                validation=validate(rows[-holdout:], weights))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--holdout", type=int, default=48)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = [json.loads(line) for path in args.files for line in path.read_text().splitlines()]
    model = train(rows, args.holdout)
    with args.output.open("x") as out:
        print(json.dumps(model), file=out)
    print(model["validation"])


if __name__ == "__main__":
    main()
