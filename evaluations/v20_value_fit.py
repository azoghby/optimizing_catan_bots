"""Fit a conditional winner model, balancing contributions by game."""
import argparse
import gzip
import json
import numpy as np


def arrays(games, split):
    rows = [(x, score, winner, 1/len(states)) for fold, winner, states in games
            if fold == split for x, score in states]
    x, old, winner, weight = map(np.asarray, zip(*rows))
    return x, old, np.eye(4)[winner], weight


def predict(scores):
    exp = np.exp(scores-scores.max(axis=1, keepdims=True))
    return exp/exp.sum(axis=1, keepdims=True)


def fit(x, y, weight, ridge=2.):
    x = x-x.mean(axis=1, keepdims=True)
    w = np.zeros(x.shape[-1])
    flat = x.reshape(-1, len(w))
    for _ in range(10):
        p = predict(x @ w)
        mean = (x*p[..., None]).sum(axis=1)
        h = flat.T @ (flat*(p*weight[:, None]).reshape(-1, 1)) - mean.T @ (mean*weight[:, None])
        gradient = flat.T @ ((y-p)*weight[:, None]).ravel() - ridge*w
        w += np.linalg.solve(h+ridge*np.eye(len(w)), gradient)
    return w


def run(games):
    x, old, y, weights = arrays(games, "train")
    w = fit(x, y, weights)
    scale = fit(old[..., None], y, weights)
    for split in ("train", "validation", "test"):
        x, old, y, weights = arrays(games, split)
        print(split, round(sum(weights)), len(x))
        losses = []
        for scores in (old*scale[0], x@w):
            p = predict(scores)
            losses.append(-(np.log(p)*y).sum(axis=1))
            print(np.average(losses[-1], weights=weights),
                  np.average((p.argmax(axis=1)==y.argmax(axis=1)), weights=weights))
        lengths = [len(states) for fold, _, states in games if fold == split]
        starts = np.cumsum([0]+lengths[:-1])
        gains = np.add.reduceat(losses[0]-losses[1], starts) / lengths
        draws = np.random.default_rng(206).choice(gains, size=(2000, len(gains)))
        print("game bootstrap log loss reduction", np.quantile(draws.mean(axis=1), [.025, .975]))
    return tuple(w.round(6).tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", action="store_true")
    args = parser.parse_args()
    with gzip.open(".local/v20/public.gz" if args.public else ".local/v20/values.gz") as f:
        print(run(json.load(f)))
