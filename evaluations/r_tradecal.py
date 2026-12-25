"""Prequential public calibration audit. No ranked client or live-state access."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from itertools import groupby
from math import exp, log
import json
from pathlib import Path
from random import Random

from .r_tradelearn import examples, metrics, predict

SCHEMA = 'trade-score-log-1'
SCALE = 10 ** 8
OUTCOME = ('refused', 'unclosed', 'direct', 'counter')
MODES = ('frozen', 'earlier_games', 'earlier_turns', 'combined')


@dataclass(frozen=True)
class Bid:
    turn: int
    seat: int
    give: int
    ask: int
    scaled: int
    label: int

    @property
    def p(self):
        return self.scaled / SCALE

    @property
    def y(self):
        return int(self.label >= 2)


@dataclass(frozen=True)
class Match:
    when: datetime
    gid: str
    hero: int
    bids: tuple


def timestamp(value):
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError("Expected a timezone-aware completion timestamp")
    return t


def extract(doc, model, name):
    """Store frozen scores and outcomes only, using anonymous seat indices."""
    if doc.get('status') != 'completed' or len(doc.get('turnOrder', [])) != 4:
        return
    when = timestamp(doc['completedAt'])
    if when <= timestamp(model['completed_through']):
        raise ValueError("Replay predates the end of training")
    heroes = [p['color'] for p in doc['players'] if p['name'] == name]
    if len(heroes) != 1:
        raise ValueError("Expected exactly one designated seat")
    seats = doc['turnOrder']
    bids = []
    for r in examples(doc):
        score = round(SCALE * predict(model, r.x))
        bids.append(Bid(round(60 * r.x['turn']), seats.index(r.actor), r.x['give'],
                        r.x['ask'], score, OUTCOME.index(r.outcome)))
    return Match(when, doc['gameId'], seats.index(heroes[0]), tuple(bids))


def validate(games, cutoff):
    seen = set()
    for g in games:
        if g.gid in seen or g.when <= cutoff:
            raise ValueError("Repeated or unordered games")
        if g.hero not in range(4):
            raise ValueError("Unknown hero seat")
        turn = 0
        for r in g.bids:
            if (r.turn < turn or r.seat not in range(4) or r.label not in range(4)
                    or not 0 <= r.scaled <= SCALE or min(r.give, r.ask) < 1):
                raise ValueError("Malformed public score row")
            turn = r.turn
        seen.add(g.gid)
        cutoff = g.when


def collect(folder, model_path, name, destination, limit=None):
    raw = model_path.read_bytes()
    model = json.loads(raw)
    games = sorted((g for p in folder.glob('????????????????.json')
                    if (g := extract(json.loads(p.read_text()), model, name))),
                   key=lambda g: g.when)[:limit]
    if not games:
        raise ValueError("No completed four-player games")
    validate(games, timestamp(model['completed_through']))
    header = dict(schema=SCHEMA, model_sha256=sha256(raw).hexdigest(),
                  cutoff=model['completed_through'], scale=SCALE, outcomes=OUTCOME,
                  columns=list(Bid.__annotations__))
    with destination.open('x') as out:
        print(json.dumps(header, sort_keys=True), file=out)
        for g in games:
            record = dict(game=g.gid, time=g.when.isoformat(), hero=g.hero,
                          rows=[list(vars(r).values()) for r in g.bids])
            print(json.dumps(record, separators=(',', ':')), file=out)


def load(source):
    with source.open() as data:
        header = json.loads(next(data))
        if (header.get('schema') != SCHEMA or header.get('scale') != SCALE
                or header.get('outcomes') != list(OUTCOME)
                or header.get('columns') != list(Bid.__annotations__)):
            raise ValueError("Unexpected score schema")
        games = [Match(timestamp(d['time']), d['game'], d['hero'],
                       tuple(Bid(*r) for r in d['rows'])) for d in map(json.loads, data)]
    validate(games, timestamp(header['cutoff']))
    return games


@dataclass
class Residual:
    observed: float = 0.
    expected: float = 0.
    n: int = 0

    def odds(self, prior):
        return max(.5, min(2., (self.observed + prior) / (self.expected + prior)))

    def add(self, y, p):
        self.observed += y
        self.expected += p
        self.n += 1

    def finish(self, sample):
        # Cap each completed table's influence and forget stale behavior.
        weight = min(1., 100 / max(1, sample.n))
        self.observed = .85 * self.observed + weight * sample.observed
        self.expected = .85 * self.expected + weight * sample.expected


def adjust(p, multiplier):
    mult = max(.5, min(2., multiplier))
    return p * mult / (1 - p + p * mult)


def prequential(games):
    """Predict first. Learn seat activity after a turn and cohort drift after a game."""
    prior = {True: Residual(), False: Residual()}
    for g in games:
        current = {True: Residual(), False: Residual()}
        seat = defaultdict(Residual)
        for _, turn in groupby(g.bids, key=lambda r: r.turn):
            pending = []
            for r in turn:
                hero = r.seat == g.hero
                past = prior[hero].odds(20)
                local = seat[r.seat].odds(5)
                predictions = (r.p, adjust(r.p, past), adjust(r.p, local),
                               adjust(r.p, past * local))
                yield g.gid, hero, r, predictions
                pending.append(r)
            for r in pending:
                seat[r.seat].add(r.y, r.p)
                current[r.seat == g.hero].add(r.y, r.p)
        for hero in current:
            prior[hero].finish(current[hero])


def premium_forecasts(games):
    """Test a rapidly resetting high-closure regime for one-for-two offers only."""
    carry = {True: .05, False: .05}
    for gid, table in groupby(prequential(games), key=lambda r: r[0]):
        # Keep at most one quarter of the previous posterior for the same role.
        mixture = {role: .75 * .05 + .25 * p for role, p in carry.items()}
        for _, turn in groupby(table, key=lambda r: r[2].turn):
            evidence = defaultdict(float)
            for _, hero, r, forecasts in turn:
                low = forecasts[-1]
                probability = low
                if (r.give, r.ask) == (1, 2):
                    high = 8 * r.p / (1 + 7 * r.p)
                    probability += mixture[hero] * (high - low)
                    upper = high if r.y else 1 - high
                    lower = low if r.y else 1 - low
                    evidence[hero] += log(max(1.e-12, upper) / max(1.e-12, lower))
                yield gid, hero, r, (low, probability)
            for role, delta in evidence.items():
                p = mixture[role]
                odds = log(p / (1 - p)) + delta
                mixture[role] = 1 / (1 + exp(-max(-20., min(20., odds))))
        carry = mixture


def evaluate(games, skip=0, hero_only=False, premium=False):
    if not 0 <= skip < len(games):
        raise ValueError("Need a nonempty evaluation block")
    ids = {g.gid for g in games[skip:]}
    observed, predictions = [], []
    diffs = defaultdict(list)
    modes = ('combined', 'premium') if premium else MODES
    stream = premium_forecasts(games) if premium else prequential(games)
    for gid, hero, row, probs in stream:
        if gid in ids and (hero or not hero_only):
            observed.append(row)
            predictions.append(probs)
            diffs[gid].append((probs[-1] - row.y)**2 - (probs[0] - row.y)**2)
    report = {name: metrics(observed, [p[i] for p in predictions])
              for i, name in enumerate(modes)}
    report['games_with_observations'] = len(diffs)
    # Descriptive paired game bootstrap conditions on the historical predictions.
    if len(diffs) >= 2:
        blocks = [(sum(d), len(d)) for d in diffs.values()]
        rng = Random(441)
        draws = []
        for _ in range(2000):
            sample = rng.choices(blocks, k=len(blocks))
            draws.append(sum(v for v, _ in sample) / sum(n for _, n in sample))
        draws.sort()
        report[modes[-1] + '_brier_delta_95'] = [draws[49], draws[1949]]
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('scores', type=Path)
    p.add_argument('--collect', type=Path)
    p.add_argument('--model', type=Path,
                   default=Path(__file__).with_name('r_tradelearn_weights.json'))
    p.add_argument('--hero', default='CatanOfflineExpert')
    p.add_argument('--limit', type=int)
    p.add_argument('--skip', type=int, default=0)
    p.add_argument('--premium', action='store_true', help='Compare rapid premium adaptation to combined calibration')
    args = p.parse_args()
    if args.limit is not None and args.limit < 1:
        p.error("Need a positive game limit")
    if args.collect:
        collect(args.collect, args.model, args.hero, args.scores, args.limit)
    games = load(args.scores)[:args.limit]
    print(json.dumps(dict(all_seats=evaluate(games, args.skip, premium=args.premium),
                          hero=evaluate(games, args.skip, True, args.premium)), indent=2))


if __name__ == '__main__':
    main()
