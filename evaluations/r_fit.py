"""Fit a four-seat conditional win model, freeze it, then test on later whole games."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .r_learn import SCHEMA, features

FIELDS = ("normal", "mixed", "transfer", "resistant", "ladder")


def public_rows(paths):
    from .r_elite import geometry_for
    from .hexbridge.position import xyz
    games = {}
    for folder in paths:
        for path in sorted(folder.glob("????????????????.json")):
            g = json.loads(path.read_text())
            if (g["status"] != "completed" or len(g["players"]) != 4
                    or g["config"]["victoryPoints"] != 10
                    or any(e["type"] == "playerLeft" for e in g["events"])):
                continue
            geo = geometry_for(g["board"])
            picks = {c: [] for c in g["turnOrder"]}
            for e in g["events"]:
                if e["type"] == "setupSettlementPlaced":
                    picks[e["player"]].append(geo.nodes[xyz(e["vertex"])])
            winner = next(p["color"] for p in g["players"] if p["botId"] == g["winnerBotId"])
            games[g["gameId"]] = dict(id=g["gameId"], field="public", seat=None,
                                      winner=g["turnOrder"].index(winner),
                                      x=[features(geo.map, *nodes) for nodes in picks.values()])
    return list(games.values())


def matrix(rows, keys):
    # Nuisance terms fit the strength of each seat and the local hero by field.
    # They are constant across a seat's alternatives, and never enter policy scores.
    return np.asarray([[[x[k] for k in keys] + [int(i == j) for j in range(4)]
                        + [int(i == r["seat"] and r["field"] == f) for f in FIELDS]
                        for i, x in enumerate(r["x"])] for r in rows], dtype=float)


def probabilities(x, w):
    logits = x @ w
    z = np.exp(logits - logits.max(axis=1, keepdims=True))
    return z / z.sum(axis=1, keepdims=True)


def train(rows, keys, penalty=120.):
    x = matrix(rows, keys)
    y = np.eye(4)[[r["winner"] for r in rows]]
    scale = np.maximum(.25, x.std(axis=(0, 1)))
    x = x / scale
    w = np.zeros(x.shape[-1])
    reg = np.array([penalty]*len(keys) + [5.]*(len(w)-len(keys)))
    for _ in range(20):
        p = probabilities(x, w)
        centered = x - (x * p[..., None]).sum(axis=1, keepdims=True)
        h = centered.reshape(-1, len(w))
        delta = np.linalg.solve(h.T @ (h * p.reshape(-1, 1)) + np.diag(reg),
                                x.reshape(-1, len(w)).T @ (y-p).ravel() - reg*w)
        w += delta
        if np.linalg.norm(delta) < 1e-8:
            break
    return w / scale


def evaluate(train_rows, test_rows, keys):
    w = train(train_rows, keys)
    p = probabilities(matrix(test_rows, keys), w)
    targets = np.asarray([r["winner"] for r in test_rows])
    loss = -np.log(p[np.arange(len(targets)), targets])
    return dict(zip(keys, (w[:len(keys)]).tolist())), loss, float((p.argmax(axis=1) == targets).mean())


def summarize(train_rows, test_rows):
    keys = sorted(train_rows[0]["x"][0])
    _, ref, acc0 = evaluate(train_rows, test_rows, ["pips"])
    weights, loss, acc = evaluate(train_rows, test_rows, keys)
    rng = np.random.default_rng(221051)
    diff = ref - loss
    means = [rng.choice(diff, len(diff)).mean() for _ in range(2000)]
    return weights, dict(n=len(test_rows), model_logloss=float(loss.mean()),
                         pip_logloss=float(ref.mean()), model_accuracy=acc,
                         pip_accuracy=acc0, improvement=float(diff.mean()),
                         interval=np.quantile(means, [.025, .975]).tolist())


def fit(rows, boundary, public=()):
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(rows):
        raise ValueError("Repeated board across the training or test group")
    train_rows = [r for r in rows if int(r["id"]) < boundary]
    test_rows = [r for r in rows if int(r["id"]) >= boundary]
    if not train_rows or not test_rows:
        raise ValueError("Require both earlier training and later evaluation boards")
    weights, metrics = summarize(train_rows, test_rows)
    digest = sha256(json.dumps(train_rows, sort_keys=True).encode()).hexdigest()
    result = dict(schema=SCHEMA, weights=weights, train_count=len(train_rows),
                  training_sha256=digest, boundary=boundary, validation=metrics)
    if public:
        result["external"] = summarize(train_rows, public)[1]
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--boundary", type=int, required=True)
    p.add_argument("--public", type=Path, nargs="*", default=[])
    args = p.parse_args()
    rows = [json.loads(line) for line in args.data.read_text().splitlines()]
    model = fit(rows, args.boundary, public_rows(args.public))
    with args.output.open("x") as f:
        print(json.dumps(model, sort_keys=True, indent=2), file=f)
    print(model["validation"], model.get("external"))


if __name__ == "__main__":
    main()
