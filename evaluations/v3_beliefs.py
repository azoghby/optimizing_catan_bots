"""Replay-only blind refusal study. Run python -m evaluations.v3_beliefs."""
from collections import Counter, defaultdict
import json
from math import exp, log
from random import Random

from .goal_inference import BUILD_COSTS, INDEX, WORLD_COUNT, _replay, _sample
from .goal_v3reply_audit import groups
from .hexbridge.position import bundle


def visible(doc, observer):
    from openhex.json_codec import convert_event_field_names
    from services.hidden_info import filter_event_for_player
    return [convert_event_field_names(filter_event_for_player(e, observer))
            for e in doc['events']]


def samples(events, offsets, observer):
    weights = _replay(events, offsets, observer)
    return tuple(weights) if len(weights) < 2 else tuple(_sample(weights, WORLD_COUNT))


def able(world, start, cost):
    return all(world[start + i] >= amount for i, amount in enumerate(cost))


def price(e):
    pair = (sum(e['offering'].values()), sum(e['requesting'].values()))
    return str(pair) if pair in ((1, 1), (1, 2)) else 'other'


def changes(e):
    kind, actor = e['type'], e.get('player')
    if kind in BUILD_COSTS or kind in ('resourcesDiscarded', 'yearOfPlentyPlayed',
                                       'setupResourcesGranted', 'bankTradeExecuted', 'playerLeft'):
        return {actor}
    if kind == 'resourceStolen':
        return {actor, e['target']}
    if kind == 'tradeExecuted':
        return {actor, e['partner']}
    if kind == 'resourcesProduced':
        return {c for c, cards in e['production'].items() if any(cards.values())}
    if kind == 'monopolyPlayed':
        return {actor} | {c for c, n in e.get('collected', {}).items() if n}
    return set()


def reweight(worlds, refusals, offsets):
    """Average log evidence per supplier. No multiplication of repeated asks."""
    scores = []
    for world in worlds:
        score = 0.
        for seat, asks in refusals.items():
            if asks:
                score += sum(log(rate) for cost, rate in asks.items()
                             if able(world, offsets[seat], cost)) / len(asks)
        scores.append(exp(score))
    total = sum(scores)
    return [score / total for score in scores]


def probes(e, offsets, observer, seen):
    actor, k = e.get('player'), e['type']
    if k == 'monopolyPlayed':
        for c in offsets:
            if c not in (actor, observer):
                yield 'monopoly', c, INDEX[e['resource']], int(e.get('collected', {}).get(c, 0) > 0)
    elif k == 'resourceStolen' and actor == observer and e.get('resource'):
        yield 'steal', e['target'], None, INDEX[e['resource']]
    elif actor != observer:
        if k in BUILD_COSTS and 'build' not in seen:
            seen.add('build')
            yield 'build', actor, bundle(Counter(BUILD_COSTS[k])), None
        if k == 'tradeProposed' and e.get('counterTo') is None and 'bid' not in seen:
            seen.add('bid')
            yield 'bid', actor, bundle(e['offering']), None


def forecast(probe, worlds, weights, offsets):
    k, seat, condition, label = probe
    start = offsets[seat]
    def features(w):
        if k == 'steal':
            hand = w[start:start + 5]
            return tuple(n / sum(hand) for n in hand)
        if k == 'monopoly':
            return (int(w[start + condition] > 0),)
        return (int(able(w, start, condition)),)
    values = [features(w) for w in worlds]
    def predict(ws):
        return tuple(sum(p * v for p, v in zip(ws, col)) for col in zip(*values))
    def score(pred):
        if label is None:  # Positive-only support, not calibration.
            return pred[0]
        if k == 'steal':
            return sum((p - int(i == label)) ** 2 for i, p in enumerate(pred))
        return (pred[0] - label) ** 2
    old, new = predict([1 / len(worlds)] * len(worlds)), predict(weights)
    return dict(kind=k, old=score(old), new=score(new), uncertain=len(set(values)) > 1,
                changed=any(abs(x-y) > 1e-10 for x, y in zip(old, new)),
                prior=old[0], revised=new[0], label=label)


def run(events, seats, observer, *, counts=None, rates=None):
    offsets = {c: i * 5 for i, c in enumerate(seats)}
    seen, offers, refusals = set(), {}, defaultdict(dict)
    rows = []
    for i, e in enumerate(events):
        k, actor = e['type'], e.get('player')
        if k == 'turnEnded':
            seen.clear()
            offers.clear()
        if rates is not None:
            targets = list(probes(e, offsets, observer, seen))
            if targets:
                worlds = samples(events[:i], offsets, observer)
                weights = reweight(worlds, refusals, offsets)
                for probe in targets:
                    row = (forecast(probe, worlds, weights, offsets) if worlds
                           else dict(kind=probe[0], missing=True))
                    if worlds and probe[0] in ('bid', 'build') and row['old'] == 0:
                        support = _replay(events[:i], offsets, observer)
                        row['recoverable'] = any(able(w, offsets[probe[1]], probe[2])
                                                 for w in support)
                    rows.append(row)
        for seat in changes(e):
            refusals.pop(seat, None)
        if k == 'tradeProposed' and e.get('counterTo') is None:
            if counts is not None and offers:
                continue  # Only first original per turn for learning.
            worlds = samples(events[:i + 1], offsets, observer) if counts is not None else ()
            offers[e['tradeId']] = bundle(e['requesting']), price(e), worlds, set(), actor
        elif k in ('tradeAccepted', 'tradeRejected', 'tradeProposed'):
            tid = e['counterTo'] if k == 'tradeProposed' else e['tradeId']
            if tid not in offers or actor == observer:
                continue
            cost, key, worlds, responded, proposer = offers[tid]
            if actor in responded or actor == proposer:
                continue
            responded.add(actor)
            reject = k == 'tradeRejected'
            if counts is not None:
                flags = {able(w, offsets[actor], cost) for w in worlds}
                if len(flags) == 1:
                    counts[key, flags.pop(), reject] += 1
            elif reject:
                refusals[actor].setdefault(cost, rates[key])
    return rows


def fit(counts):
    def rate(k, can):
        return (1 + counts[k, can, True]) / (2 + sum(counts[k, can, r] for r in (True, False)))
    return {k: max(.25, min(4., rate(k, True) / rate(k, False)))
            for k in ('(1, 1)', '(1, 2)', 'other')}


def summarize(boards):
    out = {}
    for kind in ('bid', 'build', 'monopoly', 'steal'):
        blocks = [[r for r in rows if r['kind'] == kind] for rows in boards]
        all_rows = sum(blocks, [])
        valid = [r for r in all_rows if not r.get('missing')]
        info = dict(total=len(all_rows), missing=len(all_rows)-len(valid))
        if kind in ('bid', 'build'):
            info['zero_support'] = sum('recoverable' in r for r in valid)
            info['recoverable'] = sum(r.get('recoverable', False) for r in valid)
        for key in ('all', 'uncertain', 'changed'):
            rows = [r for r in valid if key == 'all' or r[key]]
            if rows:
                info[key] = [len(rows), *[sum(r[x] for r in rows) / len(rows) for x in ('old', 'new')]]
                if kind == 'monopoly':
                    info[key].extend(sum(r[x] for r in rows) / len(rows)
                                     for x in ('prior', 'revised', 'label'))
        deltas = [(sum(r['new']-r['old'] for r in block if not r.get('missing')),
                   sum(not r.get('missing') for r in block)) for block in blocks]
        info['changed_games'] = sum(any(r.get('changed') for r in b) for b in blocks)
        if info['changed_games']:
            rng = Random(442)
            diffs = []
            for _ in range(5000):
                d, n = zip(*rng.choices(deltas, k=len(deltas)))
                if sum(n):
                    diffs.append(sum(d)/sum(n))
            diffs.sort()
            info['paired_delta_95'] = [diffs[int(len(diffs)*q)] for q in (.025, .975)]
        out[kind] = info
    return out


def main():
    data = groups()
    counts = Counter()
    for i, doc in enumerate(data['fit']):
        seats = doc['turnOrder']
        observer = seats[i % 4]
        run(visible(doc, observer), seats, observer, counts=counts)
    rates = fit(counts)
    print(counts, rates, flush=True)
    for key in ('later', 'diagnostic'):
        boards = []
        for i, doc in enumerate(data[key]):
            seats = doc['turnOrder']
            observer = (seats[i % 4] if key == 'later' else
                        next(p['color'] for p in doc['players'] if p['name'] == 'AuctionV22'))
            boards.append(run(visible(doc, observer), seats, observer, rates=rates))
        print(key, json.dumps(summarize(boards)), flush=True)


if __name__ == '__main__':
    main()
