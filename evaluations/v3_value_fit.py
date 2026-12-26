"""Reproduce V3 value calibration on the archived, filtered V2 observer views."""
import argparse
import json
from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace

import numpy as np

from .r_valuelearn import (Batch, DATA, ROOT, batch, comparison, loss, metrics, predict,
                           prior, public_game, read_cache, validate_groups)
from .v3_value import COEF, correction

CACHE = DATA / 'rvaluelearn.jsonl.gz'
OLD_SCALE = .8596187322308594


def fit(data, width, penalty):
    """Ridge shrinks toward the original logits. Each board contributes unit mass."""
    base = prior(data.x)
    x = correction(data.x, base)[..., :width]
    x = x - x.mean(axis=1, keepdims=True)
    flat = x.reshape(-1, width)
    theta = np.zeros(width)
    for _ in range(20):
        p = predict(base + x @ theta)
        avg = (x * p[..., None]).sum(axis=1)
        h = flat.T @ (flat * (p * data.w[:, None]).reshape(-1, 1))
        h -= avg.T @ (avg * data.w[:, None])
        grad = flat.T @ ((data.y - p)*data.w[:, None]).ravel() - penalty * theta
        step = np.linalg.solve(h + penalty * np.eye(width), grad)
        theta += step
        if np.max(abs(step)) < 1e-10:
            return theta
    raise ArithmeticError("Calibration did not converge")


def score(x, theta):
    base = prior(x)
    return base + correction(x, base)[..., :len(theta)] @ theta


def train(records):
    validate_groups(records)
    dev = [g for g in records if g.split in ('train', 'validation', 'external')]
    folds = [replace(g, split=str(int(sha256(g.group.encode()).hexdigest(), 16) % 5))
             for g in dev]
    trials = {}
    for k in "01234":
        d = batch(folds, set('01234') - {k})
        for domain in ('public', 'local'):
            test = batch([g for g in folds if (g.domain == 'public') == (domain == 'public')], {k})
            for width in (1, 2, 5, 7):
                for ridge in (16, 64, 256):
                    theta = fit(d, width, ridge)
                    gaps = test.by_game(loss(test, prior(test.x)) - loss(test, score(test.x, theta)))
                    trials.setdefault((width, ridge), {}).setdefault(domain, []).extend(gaps)
    # Guard against learning which observer supplied a local trace.
    quality = {k: [float(np.mean(v[d])) for d in ('local', 'public')] for k, v in trials.items()}
    for k, gains in quality.items():
        print('features, ridge', k, 'local, public CV gains', np.round(gains, 6))
    best = max(sorted(quality), key=lambda k: min(quality[k]))
    theta = fit(batch(dev, {'train', 'validation', 'external'}), *best)
    print('selected', best, theta.tolist())
    return theta


def board_hash(doc):
    return sha256(json.dumps(doc["board"], sort_keys=True).encode()).digest()


def archive(records):
    ids = {g.group for g in records}
    boards = {board_hash(json.loads(path.read_text()))
              for path in (ROOT / "openhex/competition").glob("????????????????.json")}
    for run in ('live2', 'live22'):
        for path in sorted((DATA / run / 'replays').glob('*.json')):
            if path.stem in ids:
                raise ValueError("Repeated game id")
            ids.add(path.stem)
            doc = json.loads(path.read_text())
            fingerprint = board_hash(doc)
            if fingerprint in boards:
                raise ValueError("Duplicate public board")
            boards.add(fingerprint)
            if doc["gameId"] != path.stem:
                raise ValueError("Mismatched replay id")
            # Firebase drops empty objects. A Monopoly collecting zero cards
            # has no 'collected' field in these otherwise complete replays.
            for event in doc["events"]:
                if event["type"] == "monopolyPlayed":
                    event.setdefault("collected", {})
            row = public_game(SimpleNamespace(stem=path.stem, read_text=lambda: json.dumps(doc)))
            if row:
                yield replace(row, split=run)


def report(data, theta):
    raw = prior(data.x)
    new = score(data.x, theta)
    print(round(sum(data.w)), 'boards', len(data.x), 'positions')
    for name, logits in [('V22', raw), ('old scale', OLD_SCALE * raw), ('V3', new)]:
        print(name, {k: round(float(v), 6) for k,v in metrics(data, logits).items()})
    print('V22 minus V3', comparison(data, raw, new))
    print('old scale minus V3', comparison(data, OLD_SCALE * raw, new))
    lead = data.x[..., 0].max(axis=1)
    for lo, hi in ((4, 5), (6, 7), (8, 8)):
        sel = (lead >= lo) & (lead <= hi)
        if np.any(sel):
            part = Batch(data.x[sel], data.y[sel], data.w[sel], data.group[sel])
            print('phase', lo, hi, int(sel.sum()), 'ECE V22 / V3',
                  *(round(float(metrics(part, z[sel])['ece']), 5) for z in (raw,new)))
    for z in (raw, new):
        p = predict(z)
        print('seat ECE', [round(float(abs(np.bincount(
            np.minimum(9, (p[:, i] * 10).astype(int)),
            weights=(p[:, i] - data.y[:, i]) * data.w)).sum() / sum(data.w)), 5)
                            for i in range(4)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', action='store_true')
    args = parser.parse_args()
    print('cache SHA256', sha256(CACHE.read_bytes()).hexdigest())
    records = list(read_cache(CACHE))
    theta = train(records)
    np.testing.assert_allclose(theta, COEF, rtol=1e-8, atol=1e-10)
    print('historical test, retrospective only')
    report(batch(records, {'test'}), theta)
    if args.archive:
        rows = list(archive(records))
        validate_groups(rows)
        for name in ('live2', 'live22'):
            print(name)
            report(batch(rows, {name}), theta)
        print('combined historical replays')
        report(batch(rows, {'live2', 'live22'}), theta)


if __name__ == '__main__':
    main()
