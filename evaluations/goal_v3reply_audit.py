"""Score public behavior using only prior completed turns. No game execution."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import log
from pathlib import Path

from .goal_v3reply import Evidence, forecast, low_yield, price, responses, turns
from .goal_v3retry import dominated

FOLDERS = ('openhex/competition', 'ladder/live22/replays', 'ladder/live2/replays',
           'ladder/live2/opponents', 'ladder/live2/leader', 'v3/elite')


def groups():
    seen = set()
    data = defaultdict(list)
    for folder in FOLDERS:
        for path in sorted((Path('.local') / folder).glob('*.json')):
            if len(path.stem) != 16 or path.stem in seen:
                continue
            d = json.loads(path.read_text())
            if d['status'] != 'completed' or len(d['players']) != 4 or any(
                    e['type'] == 'playerLeft' for e in d['events']):
                continue
            if d['gameId'] != path.stem:
                raise ValueError('Mismatched public game ID')
            seen.add(path.stem)
            fold = 'fit' if folder == FOLDERS[0] else 'diagnostic' if folder == FOLDERS[1] else 'later'
            data[fold].append(d)
    cutoff = max(doc['completedAt'] for doc in data['fit'])
    if any(doc['completedAt'] <= cutoff for key in ('later', 'diagnostic') for doc in data[key]):
        raise ValueError('Chronological overlap')
    return data


def fit(docs):
    model = Evidence(pooled=True)
    for doc in docs:
        for turn in turns(doc['events']):
            for row in responses(turn, doc['turnOrder']):
                model.observe(row)
    return model


def followups(turn, rows):
    """Next original after a counter, prior to any board or resource event."""
    records = {(r.tid, r.supplier): r for r in rows}
    active, pending = {}, {}
    for event in turn:
        kind = event['type']
        if kind == 'tradeProposed':
            tid, parent, who = event['tradeId'], event.get('counterTo'), event['player']
            if parent is None:
                for (actor, seat), old in list(pending.items()):
                    if actor == who:
                        new = records[tid, seat]
                        if old.original == new.original or dominated(new.original, old.original):
                            label = 'same_or_worse'
                        elif dominated(old.original, new.original):
                            label = 'sweeter'
                        else:
                            label = 'different'
                        yield (actor, seat, price(old.original)), label, new, old.original
                        del pending[actor, seat]
                active[who] = tid
            else:
                previous = records.get((parent, who))
                if previous and previous.action == 'counter' and active.get(previous.actor) == parent:
                    pending[previous.actor, who] = previous
        elif kind not in ('tradeAccepted', 'tradeRejected', 'tradeCancelled'):
            pending.clear()
            active.clear()


def record(totals, key, label, probabilities):
    totals[key, 'n'] += 1
    for name, pred in probabilities.items():
        totals[key, name, 'll'] -= log(pred[label])
        totals[key, name, 'bs'] += sum((p - int(k == label))**2 for k, p in pred.items())
    if label is True:
        totals[key, 'won'] += 1


def audit(docs, model, known, focus=None):
    totals, follow = Counter(), defaultdict(Counter)
    empty = Evidence()
    board_scores = defaultdict(list)
    for doc in docs:
        before = totals.copy()
        ids = {p['color']: p['botId'] for p in doc['players']}
        selected = {p['color'] for p in doc['players'] if not focus or p['name'] == focus}
        history = Evidence()
        for turn in turns(doc['events']):
            rows = list(responses(turn, doc['turnOrder']))
            for row in rows:
                if row.supplier not in selected:
                    continue
                totals[row.action] += 1
                if row.action == 'silence':
                    continue
                args = row.actor, row.supplier, row.original
                predictions = {name: forecast(model, counts, *args)
                               for name, counts in [('pop', empty), ('update', history)]}
                record(totals, 'reply', row.action, predictions)
                if ids[row.supplier] not in known:
                    record(totals, 'new_reply', row.action, predictions)
                if row.closed is None:
                    continue
                predictions = {name: forecast(model, counts, *args, row.action, row.quote)
                               for name, counts in [('pop', empty), ('update', history)]}
                record(totals, row.action, row.closed, predictions)
                if ids[row.actor] not in known:
                    record(totals, 'new_'+row.action, row.closed, predictions)
                if row.action == 'counter':
                    totals['explicit rejection'] += row.explicitly_rejected
                    category = ('premium' if sum(row.quote[5:]) > sum(row.quote[:5]) else 'other')
                    totals[category] += 1
                    totals[category + ' closed'] += row.closed
                    if low_yield(model, history, *args, row.quote):
                        totals['screened'] += 1
                        totals['lost'] += row.closed
                        totals['explicit in screen'] += row.explicitly_rejected
            for key, label, new, old in followups(turn, rows):
                if new.supplier not in selected or label == 'different':
                    continue
                cell = follow[(doc['gameId'], *key), label]
                cell['n'] += 1
                cell[new.action] += 1
                cell['direct'] += new.action == 'accept' and new.closed is True
                cell['closed'] += new.closed is True
                if new.original[5:] == old[5:]:
                    cell['same request'] += 1
                    cell['same request closed'] += new.closed is True
            for row in rows:
                history.observe(row)
        for key in ('reply', 'accept', 'counter'):
            n = totals[key, 'n'] - before[key, 'n']
            if n:
                board_scores[key].append(tuple((totals[key, a, 'll'] - before[key, a, 'll']) / n
                                               for a in ('pop', 'update')))
    print('events', {k: v for k, v in totals.items() if isinstance(k, str)})
    for key, pairs in board_scores.items():
        print(key, 'board means', [round(sum(v)/len(v), 5) for v in zip(*pairs)],
              'improved', sum(a > b + 1e-10 for a, b in pairs), '/', len(pairs))
    for key in ('reply', 'new_reply', 'accept', 'new_accept', 'counter', 'new_counter'):
        n = totals[key, 'n']
        if n:
            print(key, n, 'closed', totals[key, 'won'], 'logloss, Brier (pop, update)',
                  [round(totals[key, arm, metric]/n, 5)
                   for metric in ('ll', 'bs') for arm in ('pop', 'update')])
    matched = {key for key, _ in follow if (key, 'sweeter') in follow and (key, 'same_or_worse') in follow}
    print('shared strata', len(matched))
    for kind in ('sweeter', 'same_or_worse'):
        cells = [counts for (key, label), counts in follow.items() if label == kind]
        print(kind, dict(sum(cells, Counter())))
        if matched:
            print('matched counts', dict(sum((follow[k, kind] for k in matched), Counter())))
            print('matched mean close', sum(follow[k, kind]['closed']/follow[k, kind]['n']
                                             for k in matched)/len(matched))


def main():
    data = groups()
    for split, docs in data.items():
        digest = sha256('\n'.join(sorted(d['gameId'] for d in docs)).encode()).hexdigest()
        print(split, len(docs), digest, min(d['completedAt'] for d in docs), max(d['completedAt'] for d in docs))
    model = fit(data['fit'])
    known = {p['botId'] for doc in data['fit'] for p in doc['players']}
    print('new IDs', len({p['botId'] for doc in data['later'] for p in doc['players']} - known))
    audit(data['later'], model, known)
    audit(data['diagnostic'], model, known, 'AuctionV22')


if __name__ == '__main__':
    main()
