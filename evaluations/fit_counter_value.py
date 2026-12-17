"""Fit a counteroffer priority model on public simulator negotiations."""
import gzip
import json
import numpy as np

from bots.counter_value import features
from .v18_corpus import ARCHIVE, split_for_seed
from .v20_value import CACHE


def examples(records):
    pending = []
    original = None
    for (seat, kind, terms), *_ in records:
        if kind == "OFFER_TRADE":
            if pending:
                raise ValueError("Unresolved counters")
            original = terms
        elif kind == "COUNTER_TRADE":
            pending.append((seat, features(original, terms)))
        elif kind in ("CONFIRM_TRADE", "CANCEL_TRADE"):
            for responder, x in pending:
                yield x, int(kind == "CONFIRM_TRADE" and responder == terms[10])
            pending.clear()
    if pending:
        raise ValueError("Missing final negotiation result")


def dataset():
    for path in sorted(CACHE.glob("*.json.gz")):
        source, _, suffix = path.name[:-8].rpartition("-")
        if source not in ARCHIVE or not suffix.isdecimal():
            continue
        fold = split_for_seed(int(suffix))
        with gzip.open(path) as f:
            for x, y in examples(json.load(f)["records"]):
                yield fold, x, y


def fit(x, y):
    weights = np.zeros(x.shape[1])
    for _ in range(12):
        p = 1/(1+np.exp(-x@weights))
        curvature = (x.T*(p*(1-p))) @ x
        weights += np.linalg.solve(curvature+10*np.eye(len(weights)), x.T@(y-p)-10*weights)
    return weights


if __name__ == "__main__":
    data = list(dataset())
    for split in ("train", "validation", "test"):
        x, y = map(np.asarray, zip(*[(x,y) for fold,x,y in data if fold == split]))
        if split == "train":
            weights = fit(x,y).round(6)
            prior = y.mean()
        p = 1/(1+np.exp(-x@weights))
        print(split, len(y), sum(y), ((prior-y)**2).mean(), ((p-y)**2).mean())
    print(tuple(weights.tolist()))
