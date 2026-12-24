"""Fit a public trade closure model on completed, local OpenHex replays.

The policy calls only Book and predict. Refitting and evaluation are offline.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import json
from math import exp, log, log1p
from pathlib import Path
from random import Random

SCHEMA = "openhex-original-closure-1"
NAMES = ("wood", "brick", "sheep", "wheat", "ore")
COSTS = {
    "cityBuilt": (0, 0, 0, 2, 3),
    "settlementBuilt": (1, 1, 1, 1, 0),
    "devCardBought": (0, 0, 1, 1, 1),
    "roadBuilt": (1, 1, 0, 0, 0),
}


def cards(items):
    return tuple(items.get(name, 0) for name in NAMES)


def pair(event):
    return cards(event["offering"]), cards(event["requesting"])


@dataclass
class Seat:
    known: list = field(default_factory=lambda: [0] * 5)
    count: int = 0
    points: int = 0
    asks: set = field(default_factory=set)
    gives: set = field(default_factory=set)
    responses: Counter = field(default_factory=Counter)
    deals: int = 0
    quotes: int = 0
    left: bool = False

    def reset(self):
        self.asks.clear()
        self.gives.clear()

    def transfer(self, units, sign):
        self.count += sign * sum(units)
        for i, n in enumerate(units):
            self.known[i] = max(0, self.known[i] + sign * n)


class Book:
    """Symmetric public information only, even for the player making the offer."""

    def __init__(self, colors):
        self.seats = {c: Seat() for c in colors}
        self.turn = self.slot = 0
        self.originals = {}
        self.answered = set()
        self.awards = {}
        self.duplicates = Counter()

    def observe(self, e):
        k, p, tid = e['type'], e.get('player'), e.get('tradeId')
        s = self.seats.get(p)
        if k == 'tradeProposed':
            give, ask = pair(e)
            s.gives.update(i for i, n in enumerate(give) if n)
            s.asks.update(i for i, n in enumerate(ask) if n)
            if e.get('counterTo') is None:
                self.originals[tid] = (sum(give), sum(ask))
                self.duplicates[p, give, ask] += 1
                s.quotes += 1
                self.slot += 1
                return
            tid = e['counterTo']
        if k in ('tradeAccepted', 'tradeRejected', 'tradeProposed'):
            if tid in self.originals and (tid, p) not in self.answered:
                self.answered.add((tid, p))
                ratio = self.originals[tid]
                s.responses[ratio, 'seen'] += 1
                s.responses[ratio, k] += 1
            return
        if k == 'diceRolled':
            self.turn += 1
            self.slot = 0
            s.reset()
        elif k == 'resourcesProduced':
            for actor, units in e.get('production', {}).items():
                self.seats[actor].transfer(cards(units), 1)
        elif k == 'setupResourcesGranted':
            s.transfer(cards(e.get('resources', {})), 1)
        elif k == 'resourcesDiscarded':
            s.transfer(cards(e.get('resources', {})), -1)
        elif k in COSTS:
            s.transfer(COSTS[k], -1)
            s.points += int(k in ('settlementBuilt', 'cityBuilt'))
        elif k == 'setupSettlementPlaced':
            s.points += 1
        elif k in ('largestArmyAwarded', 'longestRoadAwarded', 'longestRoadLost'):
            award = 'road' if 'Road' in k else 'army'
            previous = self.awards.pop(award, None)
            if previous is not None:
                self.seats[previous].points -= 2
            if k != 'longestRoadLost' and s is not None:
                self.awards[award] = p
                s.points += 2
        elif k in ('tradeExecuted', 'bankTradeExecuted'):
            give, ask = pair(e)
            s.transfer(give, -1)
            s.transfer(ask, 1)
            s.reset()
            if k == 'tradeExecuted':
                other = self.seats[e['partner']]
                other.transfer(ask, -1)
                other.transfer(give, 1)
                other.reset()
                other.deals += 1
                s.deals += 1
        elif k == 'resourceStolen':
            # A full replay or either involved seat may know the stolen type.
            # All models get only the count and a conservative inventory floor.
            victim = self.seats[e['target']]
            victim.count -= 1
            victim.known = [max(0, n - 1) for n in victim.known]
            s.count += 1
        elif k == 'monopolyPlayed':
            i = NAMES.index(e['resource'])
            collected = e.get('collected', {})
            for who, other in self.seats.items():
                if who != p:
                    other.known[i] = 0
                    other.count -= collected.get(who, 0)
            take = sum(collected.values())
            s.known[i] += take
            s.count += take
        elif k == 'yearOfPlentyPlayed':
            s.transfer(cards(Counter(e.get('resources', ()))), 1)
        elif k == 'playerLeft':
            s.left = True

    def features(self, actor, give, ask):
        owner = self.seats[actor]
        g, a = sum(give), sum(ask)
        ratio = g, a
        x = {
            'bias': 1., 'give': g, 'ask': a, 'parity': int(g == a),
            'pair_give': int(max(give) > 1), 'pair_ask': int(max(ask) > 1),
            'slot': log1p(self.slot), 'turn': self.turn / 60,
            'repeat': log1p(self.duplicates[actor, give, ask]),
            'cards': owner.count / 7, 'score': owner.points / 5,
            'leader': int(owner.points >= max(v.points for v in self.seats.values())),
            'past_deals': log1p(owner.deals), 'past_quotes': log1p(owner.quotes),
        }
        for i, name in enumerate(NAMES):
            x['sell_' + name], x['buy_' + name] = give[i], ask[i]
        for name in ('possible', 'certain', 'interest', 'supply', 'mutual', 'liquid',
                     'accept', 'counter', 'near', 'opens', 'city', 'progress'):
            x[name] = 0.
        for who, s in self.seats.items():
            if who == actor or s.left:
                continue
            unknown = s.count - sum(s.known)
            missing = sum(max(0, n - h) for n, h in zip(ask, s.known))
            if missing > unknown:
                continue
            x['possible'] += 1
            x['certain'] += int(missing == 0)
            wants = any(give[i] for i in s.asks)
            pays = any(ask[i] for i in s.gives)
            x['interest'] += int(wants)
            x['supply'] += int(pays)
            x['mutual'] += int(wants and pays)
            x['liquid'] = max(x['liquid'], min(12, s.count) / 7)
            n = s.responses[ratio, 'seen']
            for name, kind in (('accept', 'tradeAccepted'), ('counter', 'tradeProposed')):
                x[name] = max(x[name], s.responses[ratio, kind] / (5 + n))
            # A lower bound on this buyer's cards conditional on paying our ask.
            before = tuple(max(v, h) for v, h in zip(ask, s.known))
            after = tuple(h - v + u for h, v, u in zip(before, ask, give))
            for kind, cost in COSTS.items():
                old = sum(max(0, c - h) for c, h in zip(cost, before))
                new = sum(max(0, c - h) for c, h in zip(cost, after))
                if old > new:
                    x['progress'] = max(x['progress'], (old - new) / (new + 1))
                    x['near'] = max(x['near'], int(new == 1))
                    x['opens'] = max(x['opens'], int(new == 0))
                    x['city'] = max(x['city'], int(new == 0 and kind == 'cityBuilt'))
        return x


@dataclass
class Example:
    game: str
    actor: str
    x: dict
    outcome: str = 'unanswered'
    responses: set = field(default_factory=set)

    @property
    def y(self):
        return int(self.outcome in ('direct', 'counter'))


def examples(doc):
    """Link executed counters to their original and omit unanswered cancellations."""
    book = Book(doc['turnOrder'])
    offers, parents = {}, {}
    for e in doc['events']:
        k, p, tid = e['type'], e.get('player'), e.get('tradeId')
        if k == 'tradeProposed':
            root = e.get('counterTo')
            if root is None:
                offers[tid] = Example(doc['gameId'], p, book.features(p, *pair(e)))
            else:
                parents[tid] = root
                offers[root].responses.add(p)
        elif k in ('tradeAccepted', 'tradeRejected') and tid in offers:
            offers[tid].responses.add(p)
        elif k == 'tradeExecuted':
            offers[parents.get(tid, tid)].outcome = 'counter' if tid in parents else 'direct'
        elif k == 'tradeCancelled' and tid in offers and not offers[tid].y:
            if e.get('reason') == 'allRejected':
                offers[tid].outcome = 'refused'
            elif offers[tid].responses:
                offers[tid].outcome = 'unclosed'
        book.observe(e)
    return [row for row in offers.values() if row.outcome != 'unanswered']


def fit(rows, ridge=8.):
    """Regularized logistic regression. NumPy is needed only during training."""
    import numpy as np
    columns = sorted(rows[0].x)
    x = np.asarray([[r.x[c] for c in columns] for r in rows], dtype=float)
    y = np.asarray([r.y for r in rows])
    if min(y) == max(y):
        raise ValueError("Need both executed and failed offers")
    penalty = np.full(x.shape[1], ridge)
    penalty[columns.index('bias')] = 0
    w = np.zeros(x.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-np.clip(x @ w, -35, 35)))
        delta = np.linalg.solve((x.T * (p * (1 - p))) @ x + np.diag(penalty),
                                x.T @ (p - y) + penalty * w)
        w -= delta
        if max(abs(delta)) < 1.e-8:
            break
    return dict(schema=SCHEMA, weights={k: round(float(v), 10) for k, v in zip(columns, w)},
                offers=len(rows), executed=sum(r.y for r in rows), ridge=ridge)


def predict(model, x):
    if model['schema'] != SCHEMA:
        raise ValueError("Wrong trade model schema")
    score = sum(x[k] * v for k, v in model['weights'].items())
    return 1 / (1 + exp(-max(-35., min(35., score))))


def metrics(rows, predictions):
    """Brier score, mean log loss and tie-aware ROC area."""
    if not rows or len(rows) != len(predictions):
        raise ValueError("Expected one prediction for every test offer")
    groups = defaultdict(Counter)
    brier = nll = 0.
    positives = sum(r.y for r in rows)
    for r, pred in zip(rows, predictions):
        groups[pred][r.y] += 1
        brier += (pred - r.y)**2
        nll -= log(max(1.e-14, pred if r.y else 1 - pred))
    lower, pairs = 0, 0.
    for pred in sorted(groups):
        pos, neg = groups[pred][1], groups[pred][0]
        pairs += pos * (lower + .5 * neg)
        lower += neg
    return dict(n=len(rows), positives=positives, brier=brier / len(rows), log_loss=nll / len(rows),
                auc=pairs / (lower * positives) if lower and positives else None,
                mean_prediction=sum(predictions) / len(rows))


def evaluate(training, test, model):
    totals, wins = Counter(), Counter()
    def group(row):
        return row.x['give'], row.x['ask']
    for r in training:
        totals[group(r)] += 1
        wins[group(r)] += r.y
    prior = sum(wins.values()) / sum(totals.values())
    naive = [(wins[group(r)] + 10 * prior) / (totals[group(r)] + 10) for r in test]
    predicted = [predict(model, r.x) for r in test]
    # Resample complete held-out games. All bids for one game stay together.
    blocks = defaultdict(list)
    for row, p, q in zip(test, predicted, naive):
        blocks[row.game].append((p - row.y) ** 2 - (q - row.y) ** 2)
    games = [(sum(values), len(values)) for values in blocks.values()]
    rng = Random(441)
    draws = []
    for _ in range(2000):
        sample = rng.choices(games, k=len(games))
        draws.append(sum(v for v, _ in sample) / sum(n for _, n in sample))
    draws.sort()
    return dict(model=metrics(test, predicted), ratio=metrics(test, naive),
                paired_brier_delta_95=[draws[49], draws[1949]],
                outcomes=dict(Counter(r.outcome for r in test)))


def dataset(folder):
    records = []
    for path in sorted(folder.glob('????????????????.json')):
        doc = json.loads(path.read_text())
        if (len(doc['turnOrder']) != 4 or not doc.get('completedAt')
                or doc.get('status') != 'completed'):
            continue
        when = datetime.fromisoformat(doc['completedAt'].replace('Z', '+00:00'))
        records.append((when, doc['gameId'], examples(doc)))
    if not records:
        raise ValueError(f"No completed four-player games in {folder}")
    return sorted(records, key=lambda x: x[:2])


def learn(groups):
    """Score each time block before refitting. Keep the last block untouched."""
    seen, training, report = set(), [], []
    cutoff = None
    if len(groups) < 2:
        raise ValueError("Need at least two chronological cohorts")
    for block in groups:
        cohort = sorted(block, key=lambda x: x[:2])
        if not cohort or not any(r for _, _, r in cohort):
            raise ValueError("Need labeled offers in each cohort")
        if cutoff and cohort[0][0] <= cutoff:
            raise ValueError("Overlapping time blocks")
        for _, gid, _ in cohort:
            if gid in seen:
                raise ValueError("Repeated game")
            seen.add(gid)
        rows = [row for _, _, sample in cohort for row in sample]
        if training:
            model = fit(training)
            digest = hashlib.sha256()
            for row in training:
                encoded = json.dumps([row.game, row.actor, row.x, row.outcome], sort_keys=True)
                digest.update((encoded + '\n').encode())
            model.update(games=len(seen) - len(cohort), completed_through=cutoff.isoformat(),
                         corpus=digest.hexdigest())
            report.append(dict(train_games=model['games'], test_games=len(cohort),
                               **evaluate(training, rows, model)))
        training.extend(rows)
        cutoff = cohort[-1][0]
    return model, report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('cohorts', type=Path, nargs='+')
    cli.add_argument('--out', type=Path, required=True, help="Write a new candidate snapshot")
    args = cli.parse_args()
    model, report = learn([dataset(d) for d in args.cohorts])
    with args.out.open('x') as out:
        json.dump(model, out, sort_keys=True, indent=2)
        out.write('\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
