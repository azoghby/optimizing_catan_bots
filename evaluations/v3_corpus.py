"""Pin public opening data. Offline unless --fetch is explicitly requested."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re

MANIFEST = Path(__file__).parent / 'deal_data/v3_corpus.json'
SIZES = {'fit': 100, 'later': 153, 'diagnostic': 20}
COLORS = {'red', 'blue', 'orange', 'white'}


def point(vertex):
    return tuple(vertex[k] for k in 'xyz')


def edge(vertices):
    return sorted(map(point, vertices))


def checksum(doc):
    """Hash allowlisted public geometry, placements, grants and final result."""
    order, events, board = doc['turnOrder'], doc['events'], doc['board']
    if (doc['status'] != 'completed' or doc['config']['victoryPoints'] != 10
            or len(order) != 4 or set(order) != COLORS
            or {p['color'] for p in doc['players']} != COLORS or len(doc['players']) != 4
            or any(e['type'] == 'playerLeft' for e in events)):
        raise ValueError('Not a completed four-seat game')
    result = events[-1]
    winners = [p['color'] for p in doc['players'] if p['botId'] == doc['winnerBotId']]
    if (result['type'] != 'gameWon' or winners != [result['player']]
            or result['victoryPoints'] < 10):
        raise ValueError('Inconsistent result')
    setup = []
    for i, name in enumerate(order + order[::-1]):
        for kind in ('settlement', 'grant', 'road') if i >= 4 else ('settlement', 'road'):
            event = events[len(setup)]
            expected = {'settlement': 'setupSettlementPlaced', 'grant': 'setupResourcesGranted',
                        'road': 'setupRoadPlaced'}[kind]
            if event['type'] != expected or event['player'] != name:
                raise ValueError('Unexpected setup order')
            if kind == 'settlement':
                value = point(event['vertex'])
            elif kind == 'road':
                value = edge(event['vertices'])
            else:
                value = {k: event['resources'].get(k, 0)
                         for k in ('wood', 'brick', 'sheep', 'wheat', 'ore')}
            setup.append((kind, name, value))
    if any(e['type'].startswith('setup') for e in events[len(setup):]):
        raise ValueError('Extra setup events')
    public = dict(game=doc['gameId'], order=order, setup=setup, robber=point(board['robber']),
                  tiles=sorted((point(t['location']), t['terrain'], t.get('number'))
                               for t in board['tiles']),
                  ports=sorted((edge(p['vertices']), p['rate'], p.get('resource'))
                               for p in board['ports']),
                  result=[result['player'], result['victoryPoints']])
    return sha256(json.dumps(public, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def validate(index):
    if set(index) != set(SIZES) or any(len(index[k]) != n for k, n in SIZES.items()):
        raise ValueError('Unexpected folds or sizes')
    seen = set()
    for entries in index.values():
        for gid, digest in entries:
            if (not re.fullmatch('[a-f0-9]{16}', gid) or gid in seen
                    or not re.fullmatch('[a-f0-9]{64}', digest)):
                raise ValueError('Invalid or repeated replay entry')
            seen.add(gid)


def chronological(groups):
    cutoff = max(datetime.fromisoformat(doc['completedAt']) for doc in groups['fit'])
    if any(datetime.fromisoformat(doc['completedAt']) <= cutoff
           for name in ('later', 'diagnostic') for doc in groups[name]):
        raise ValueError('Chronological overlap')


def manifest(groups):
    index = {name: [[doc['gameId'], checksum(doc)] for doc in groups[name]] for name in SIZES}
    validate(index)
    chronological(groups)
    return index


def verified(cache=None, *, fetch=False):
    """Load in frozen order. Use the original archives or a single flat cache."""
    index = json.loads(MANIFEST.read_text())
    validate(index)
    if fetch:
        if cache is None:
            raise ValueError('Supply a dedicated --cache for public downloads')
        from .goal_competition import replay
        cache.mkdir(parents=True, exist_ok=True)
    if cache is None:
        from .goal_v3reply_audit import FOLDERS
        paths = [Path('.local') / name for name in FOLDERS]
    else:
        paths = [cache]
    docs = {name: [] for name in SIZES}
    for name, entries in index.items():
        for gid, expected in entries:
            path = next((p / f'{gid}.json' for p in paths if (p / f'{gid}.json').is_file()), None)
            if path:
                doc = json.loads(path.read_text())
            elif fetch:
                doc = replay(gid, cache)
            else:
                raise FileNotFoundError(f'Missing public replay {gid}')
            if doc['gameId'] != gid or checksum(doc) != expected:
                raise ValueError(f'Public replay mismatch {gid}')
            docs[name].append(doc)
    chronological(docs)
    return docs


def score(docs):
    """Use the pinned folds even if other replays were later added to the cache."""
    import numpy as np
    from . import v3_pick as model
    train = model.rows(docs['fit'])
    data = [[(x.tolist(), y) for x, y, _ in block] for block in train]
    weights = [model.fit(block).round(10).tolist() for block in train]
    snapshot = dict(keys=model.KEYS, ridge=16, games=len(docs['fit']), weights=weights,
                    digest=sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest())
    if snapshot != json.loads(model.MODEL.read_text()):
        raise ValueError('Opening feature digest or fitted model mismatch')
    return {fold: [model.performance(block, np.asarray(w))
                   for block, w in zip(model.rows(docs[fold]), weights, strict=True)]
            for fold in ('later', 'diagnostic')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, help='Flat directory of public game ID JSON files')
    parser.add_argument('--fetch', action='store_true', help='Download missing public replays only')
    parser.add_argument('--score', action='store_true', help='Refit, verify and evaluate the frozen model')
    args = parser.parse_args()
    corpus = verified(args.cache, fetch=args.fetch)
    print('Verified public openings', SIZES)
    if args.score:
        print(json.dumps(score(corpus), indent=2))
