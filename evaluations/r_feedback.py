"""Update an opening prior with matched alternatives. Outputs never overwrite an incumbent."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .r_learn import SCHEMA
from .v2report import exact


def matrices(rows, keys):
    # Keep ties. A zero difference is evidence against an extreme prediction.
    x = np.asarray([[r["x_b"][k] - r["x_a"][k] for k in keys] for r in rows])
    y = np.asarray([r["winner_b"] - r["winner_a"] for r in rows])
    if not np.isfinite(x).all() or not np.isin(y, [-1, 0, 1]).all():
        raise ValueError("Invalid paired features or win labels")
    return x, y


def update(rows, prior, keys, shrinkage):
    x, y = matrices(rows, keys)
    scale = np.maximum(1., np.sqrt((x*x).mean(axis=0)))
    # Convert log odds to approximate win deltas near 25% with derivative 3/16.
    w = prior * (3/16)
    z = x / scale
    step = np.linalg.solve(z.T @ z + shrinkage*np.eye(len(keys)), z.T @ (y - x @ w))
    return w + step / scale


def score(rows, keys, weights):
    x, y = matrices(rows, keys)
    predicted = x @ weights
    # Conservative fixed threshold relative to the original Sites choice.
    switch = predicted > .025
    change = switch.astype(int) * y
    gained, lost = int((change > 0).sum()), int((change < 0).sum())
    return dict(n=len(rows), switches=int(switch.sum()), gained=gained, lost=lost,
                delta=float(change.mean()), p=exact(gained, lost),
                mse=float(((predicted-y)**2).mean()))


def learn(rows, model):
    if model["schema"] != SCHEMA:
        raise ValueError("Incompatible feature schema")
    keys = sorted(model["weights"])
    prior = np.array([model["weights"][k] for k in keys])
    groups = {"train": [], "validation": [], "test": []}
    seen = set()
    for row in rows:
        if row["seed"] in seen or row["a"] == row["b"]:
            raise ValueError("Duplicated board or alternative")
        for k in ("winner_a", "winner_b"):
            if row[k] not in (0,1):
                raise ValueError("Expected a binary outcome")
        seen.add(row["seed"])
        groups[row["fold"]].append(row)
    if not all(groups.values()):
        raise ValueError("Require three distinct sets of boards")
    train, validation, test = groups.values()
    candidates = {"prior": prior * (3/16)}
    for penalty in (400, 100, 25):
        candidates[str(penalty)] = update(train, prior, keys, penalty)
    scores = {k: score(validation, keys, w) for k, w in candidates.items()}
    chosen = min(scores, key=lambda k: scores[k]["mse"])
    weights = candidates[chosen]
    from .r_cycle_digest import digest
    return dict(schema=SCHEMA, train_count=len(train), validation=scores, selected=chosen,
                no_switch=score(test, keys, np.zeros(len(keys))),
                win_delta_weights=dict(zip(keys, weights.tolist())),
                test=score(test, keys, weights), original=score(test, keys, candidates["prior"]),
                prior_sha256=sha256(json.dumps(model, sort_keys=True).encode()).hexdigest(),
                training_sha256=digest(train))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("pairs", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    data = [json.loads(line) for line in a.pairs.read_text().splitlines()]
    expected = [(96230000+i, "train" if i < 120 else "validation" if i < 160 else "test")
                for i in range(200)]
    if [(r["seed"], r["fold"]) for r in data] != expected:
        p.error("Expected all 200 scheduled draft pairs, in order")
    model = json.loads(Path(__file__).with_name("r_opening_1.json").read_text())
    result = learn(data, model)
    with a.output.open("x") as f:
        print(json.dumps(result, indent=2, sort_keys=True), file=f)
    print(result["selected"], result["test"], result["original"])
