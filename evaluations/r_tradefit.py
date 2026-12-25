"""Replay delayed, expanding-window trade fits on anonymous public features."""
import argparse
from dataclasses import replace
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from .r_tradecal import OUTCOME, SCALE, evaluate, load
from .r_tradelearn import Example, examples, fit, predict


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(scores, replays, destination):
    """Attach just the anonymous numeric vectors to a specific r_tradecal ledger."""
    columns = None
    values = []
    for game in load(scores):
        if not re.fullmatch('[0-9a-f]{16}', game.gid):
            raise ValueError("Expected a 16-digit game identifier")
        doc = json.loads((replays / (game.gid + '.json')).read_text())
        if doc['gameId'] != game.gid or doc['status'] != 'completed':
            raise ValueError("Wrong or incomplete replay")
        for r, bid in zip(examples(doc), game.bids, strict=True):
            if (doc['turnOrder'].index(r.actor) != bid.seat
                    or OUTCOME[bid.label] != r.outcome):
                raise ValueError("Seat or outcome mismatch")
            columns = columns or sorted(r.x)
            values.append([r.x[k] for k in columns])
    payload = dict(scores_sha256=digest(scores), columns=columns, vectors=values)
    raw = json.dumps(payload, separators=(',', ':')).encode()
    with destination.open('xb') as f:
        f.write(gzip.compress(raw, mtime=0))


def decode(scores, vectors, model_path):
    """Reject stale features by reproducing every frozen prediction."""
    source = json.loads(gzip.decompress(vectors.read_bytes()))
    with scores.open() as f:
        metadata = json.loads(next(f))
    if (source['scores_sha256'] != digest(scores)
            or metadata['model_sha256'] != digest(model_path)):
        raise ValueError("Mismatched forecast, feature or model files")
    model = json.loads(model_path.read_text())
    if source['columns'] != sorted(model['weights']):
        raise ValueError("Feature schema mismatch")
    rows = iter(source['vectors'])
    dataset = []
    for g in load(scores):
        examples_in_game = []
        for bid in g.bids:
            x = dict(zip(source['columns'], next(rows, ()), strict=True))
            if (round(SCALE * predict(model, x)) != bid.scaled
                    or (round(60 * x['turn']), x['give'], x['ask']) !=
                    (bid.turn, bid.give, bid.ask)):
                raise ValueError("Frozen forecast does not match public features")
            examples_in_game.append(Example(g.gid, str(bid.seat), x, OUTCOME[bid.label]))
        dataset.append((g, examples_in_game))
    if next(rows, None) is not None:
        raise ValueError("Unexpected extra feature rows")
    return dataset


def expanding(dataset, warmup=18):
    """Only a previous, complete game can update the next game's parameters."""
    if not 1 <= warmup < len(dataset):
        raise ValueError("Need training games and at least one subsequent game")
    history, forecasts = [], []
    for i, (g, sample) in enumerate(dataset):
        if i < warmup:
            forecasts.append(g)
        else:
            model = fit(history)
            bids = tuple(replace(bid, scaled=round(SCALE * predict(model, r.x)))
                         for bid, r in zip(g.bids, sample, strict=True))
            forecasts.append(replace(g, bids=bids))
        history.extend(sample)
    return forecasts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('scores', type=Path)
    p.add_argument('vectors', type=Path)
    p.add_argument('--model', type=Path,
                   default=Path(__file__).with_name('r_tradelearn_weights.json'))
    p.add_argument('--collect', type=Path)
    p.add_argument('--limit', type=int)
    p.add_argument('--warmup', type=int, default=18)
    p.add_argument('--skip', type=int, default=18)
    args = p.parse_args()
    if args.limit is not None and args.limit < 1:
        p.error("Need a positive game limit")
    if args.skip < args.warmup:
        p.error("Exclude all warm-up games when scoring")
    if args.collect:
        encode(args.scores, args.collect, args.vectors)
    dataset = decode(args.scores, args.vectors, args.model)[:args.limit]
    out = {}
    for method, games in [('original', [g for g, _ in dataset]),
                          ('expanding', expanding(dataset, args.warmup))]:
        out[method] = {key: evaluate(games, args.skip, flag)
                       for key, flag in [('all_seats', False), ('hero', True)]}
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
