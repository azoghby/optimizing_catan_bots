"""Fit public opponent forecasts on whole games and compare on unseen boards."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path

import numpy as np

from bots.opponent import BUILDS, INTENTS, History, features
from bots.v20_public import WEIGHTS


def examples(game):
    histories = [History() for _ in range(4)]
    events = game["events"]
    turns = sum(e[1] == "END_TURN" for e in events)
    turn = 0
    for i, (seat, kind, terms, vp, snapshot) in enumerate(events):
        history = histories[seat]
        if kind == "ROLL" and max(r[0] for r in snapshot) >= 5:
            for j, h in enumerate(histories):
                wins = int(turns - turn < 8 and game["winner"] == j)
                yield "win", features(snapshot, j, h), wins, snapshot[j], h.style
        elif kind == "OFFER_TRADE":
            future = []
            for event in events[i+1:]:
                if event[1] == "END_TURN":
                    break
                if event[0] == seat:
                    future.append(event)
            build = next((e[1] for e in future if e[1] in BUILDS), "NO_BUILD")
            yield "intent", features(snapshot, seat, history, terms), INTENTS.index(build), None, history.style
            # A confirmed counter is a different payment. Use only the final
            # public terms and features fixed before the negotiation started.
            if future and future[0][1] == "CONFIRM_TRADE":
                final = future[0][2]
                score = int(any(e[3] > vp for e in future[1:]))
                deal = features(snapshot, seat, history, final)
                yield "closed", deal, INTENTS.index(build), None, history.style
                yield "score", deal, score, None, history.style
        history.observe(kind, terms)
        turn += kind == "END_TURN"


def fit(x, y, classes):
    mean, scale = x.mean(axis=0), x.std(axis=0).clip(.1)
    x = np.column_stack((np.ones(len(x)), (x - mean) / scale))
    penalty = np.eye(x.shape[1]) * 8
    penalty[0, 0] = 0
    weights = []
    for label in range(classes):
        target = (y == label).astype(float) if classes > 1 else y
        w = np.zeros(x.shape[1])
        for _ in range(20):
            p = 1 / (1 + np.exp(-np.clip(x @ w, -50, 50)))
            step = np.linalg.solve((x.T * (p * (1 - p))) @ x + penalty,
                                   x.T @ (target - p) - penalty @ w)
            w += step
            if abs(step).max() < 1e-6:
                break
        weights.append(w.tolist())
    return dict(mean=mean.tolist(), scale=scale.tolist(), weights=weights)


def measure(model, x, y):
    x = np.column_stack((np.ones(len(x)), (x - model['mean']) / model['scale']))
    p = 1 / (1 + np.exp(-np.clip(x @ np.array(model['weights']).T, -50, 50)))
    if p.shape[1] > 1:
        p /= p.sum(axis=1, keepdims=True)
        return dict(accuracy=float((p.argmax(axis=1) == y).mean()),
                    loss=float(((p - np.eye(len(INTENTS))[y])**2).sum(axis=1).mean()))
    return dict(loss=float(((p[:, 0] - y)**2).mean()))


def top(scores, y):
    valid = y.reshape(-1, 4).sum(axis=1) == 1
    hits = scores.reshape(-1, 4).argmax(axis=1) == y.reshape(-1, 4).argmax(axis=1)
    return int(hits[valid].sum()), int(valid.sum())


def run(games, train, output, reference=None):
    rows = defaultdict(list)
    split = Counter()
    seen = set()
    for index, game in enumerate(games):
        if game['seed'] in seen:
            raise ValueError('Repeated seed')
        seen.add(game['seed'])
        for task, inputs, target, board, style in examples(game):
            rows[task].append((inputs, target, board, style))
            split[task] += index < train
    if not 0 < train < len(seen):
        raise ValueError('Need training and test games')
    models = {}
    for task, records in rows.items():
        n = split[task]
        y = np.array([r[1] for r in records])
        print(task, n, len(records)-n, Counter(y[n:].tolist()))
        if task == "win":
            board = np.array([r[2] for r in records[n:]])
            print('current public rank', top(board @ WEIGHTS, y[n:]))
        if task == "intent":
            print('style vs next road or dev', Counter((r[3], INTENTS[r[1]]) for r in records[n:] if r[1]<2))
        if task == "score":
            print('prior conversions vs scoring', Counter((r[0][1][-4]>=2,r[1]) for r in records[n:]))
        for version in (["board", "base", "history"] if task == "intent" else ["base", "history"]):
            x = np.array([r[0][int(version == 'history')] for r in records])
            if version == "board":
                x = x[:, :-(10 + 3 * len(BUILDS))]
            model = fit(x[:n], y[:n], len(INTENTS) if task in ("intent", "closed") else 1)
            key = task + '_' + version
            models[key] = model
            comparisons = [(version, model)]
            if reference and key in reference:
                comparisons.insert(0, ('reference_' + version, reference[key]))
            for label, fitted in comparisons:
                metrics = measure(fitted, x[n:], y[n:])
                if task == 'win':
                    scores = ((x[n:]-fitted['mean'])/fitted['scale']) @ fitted['weights'][0][1:]
                    metrics['top'] = top(scores, y[n:])
                print(label, metrics)
    selected = {key: models[key] for key in ('intent_base', 'closed_history', 'score_history', 'win_base')}
    output.write_text(json.dumps(selected, separators=(',', ':')) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--train', type=int, default=240)
    parser.add_argument('--holdout', type=Path, help='Replace the test split with separate public traces')
    parser.add_argument('--compare', type=Path, help='Score previously fitted models on the same test rows')
    args = parser.parse_args()
    reference = json.loads(args.compare.read_text()) if args.compare else None
    if args.compare and args.compare.resolve() == args.output.resolve():
        parser.error('Choose a separate output for the new fit')
    with gzip.open(args.trace, 'rt') as stream:
        if args.holdout:
            from itertools import chain, islice
            with gzip.open(args.holdout, 'rt') as fresh:
                training = list(islice(stream, args.train))
                if len(training) != args.train:
                    parser.error("Not enough training games")
                run(map(json.loads, chain(training, fresh)), args.train, args.output, reference)
        else:
            run(map(json.loads, stream), args.train, args.output, reference)
