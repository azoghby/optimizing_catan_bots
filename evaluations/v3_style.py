"""Opening economy and early purchases from cached public games. No policy hook."""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
from pathlib import Path

import numpy as np

from .r_elite import color, features, distance_to_site, project_setup

LEADERS = ('theoryv2', 'Nimbus-A5', 'daddy-o-1.0', 'Nimbus-A2', 'puffer-4p-v12s')
HERO = 'AuctionV22'
EXCLUDED = ('nimbus', 'theory', 'daddy-o', 'puffer', 'auction', 'catanoffline')
TYPES = ('devCardBought', 'cityBuilt', 'settlementBuilt')
RES = ('wood', 'brick', 'sheep', 'wheat', 'ore')


@dataclass(frozen=True)
class Row:
    game: str
    board: str
    at: datetime
    name: str
    bot: str
    inputs: tuple
    first: int
    totals: tuple
    road_first: bool
    growth_turn: int | None

    @property
    def group(self):
        w, b, _, g, o = self.inputs[:5]
        return int(w * b > 0), int(g * o > 0)


def labels(events, seat):
    """First nonroad investment and all such purchases through table turn 24."""
    purchases = []
    turns = 0
    road_first = False
    growth = None
    for event in events:
        if event['type'] == 'turnEnded':
            turns += 1
            if turns == 24:
                break
        elif event.get('player') == seat:
            if event['type'] == 'roadBuilt' and not purchases:
                road_first = True
            elif event['type'] in TYPES:
                purchases.append(TYPES.index(event['type']))
                if purchases[-1] != 0 and growth is None:
                    growth = turns // 4 + 1
    if turns < 24:
        raise ValueError('incomplete opening')
    return next(iter(purchases), 3), tuple(purchases.count(i) for i in range(3)), road_first, growth


def opening(replay):
    """Cut the stream at the end of setup before reconstructing the board."""
    setup = []
    for event in replay['events']:
        if event['type'] in ('setupSettlementPlaced', 'setupRoadPlaced'):
            setup.append(event)
            if len(setup) == 16:
                break
    if len(setup) != 16:
        raise ValueError('incomplete draft')
    prefix = dict(events=setup, board=replay['board'], turnOrder=replay['turnOrder'])
    steps = list(project_setup(prefix))
    if len(steps) != 16 or steps[-1][0].state.is_initial_build_phase:
        raise ValueError('invalid setup')
    board = steps[-1][0].state.board
    out = {}
    for i, seat in enumerate(prefix['turnOrder']):
        hero = color(seat)
        nodes = [n for n, (owner, _) in board.buildings.items() if owner == hero]
        if len(nodes) != 2:
            raise ValueError('invalid draft')
        f = features(board, nodes)
        cards = Counter(t.resource.lower() for t in board.map.adjacent_tiles[nodes[-1]] if t.resource)
        roads = distance_to_site(board, hero)
        out[seat] = tuple(f[r] for r in RES) + tuple(cards[r] for r in RES) + (
            f['paired'], f['city'], f['numbers'], f['port'], 4 if roads is None else min(roads, 4), i)
    return out


def board_key(board):
    return json.dumps(sorted((t['location']['x'], t['location']['y'], t['location']['z'],
                              t['terrain'], t.get('number')) for t in board['tiles']))


def collect(folder, keep):
    rows = []
    for path in sorted(Path(folder).glob('?' * 16 + '.json')):
        data = json.loads(path.read_text())
        seats = [p for p in data['players'] if keep(p['name'])]
        if (not seats or data['status'] != 'completed' or len(data['players']) != 4
                or data['config']['victoryPoints'] != 10 or
                any(e['type'] == 'playerLeft' for e in data['events'])):
            continue
        x = opening(data)
        for p in seats:
            rows.append(Row(data['gameId'], board_key(data['board']),
                            datetime.fromisoformat(data['completedAt']), p['name'], p['botId'],
                            x[p['color']], *labels(data['events'], p['color'])))
    return rows


def check_split(train, test):
    if max(r.at for r in train) >= min(r.at for r in test):
        raise ValueError('chronology')
    for field in ('game', 'board', 'bot', 'name'):
        if {getattr(r, field) for r in train} & {getattr(r, field) for r in test}:
            raise ValueError('overlap ' + field)


def probabilities(logits):
    z = np.exp(logits - logits.max(axis=1, keepdims=True))
    return z / z.sum(axis=1, keepdims=True)


def predict(train, test):
    """Fixed ridge multinomial baseline. No tuning or future covariate scaling."""
    check_split(train, test)
    x = np.asarray([r.inputs for r in train])
    z = np.asarray([r.inputs for r in test])
    center, scale = x.mean(axis=0), x.std(axis=0).clip(min=.25)
    x = np.c_[np.ones(len(x)), (x - center) / scale]
    z = np.c_[np.ones(len(z)), (z - center) / scale]
    y = np.eye(4)[[r.first for r in train]]
    beta = np.zeros((x.shape[1], 4))
    for _ in range(500):
        beta -= .25 * (x.T @ (probabilities(x @ beta) - y) / len(x) + .05 * beta)
    return probabilities(z @ beta), (1 + y.sum(axis=0)) / (len(y) + 4)


def metrics(rows, p):
    y = np.eye(4)[[r.first for r in rows]]
    return tuple(round(float(v), 4) for v in (
        -np.mean(np.sum(y * np.log(p), axis=1)), np.mean(np.sum((y - p)**2, axis=1)),
        np.mean(y.argmax(axis=1) == p.argmax(axis=-1))))


def digest(rows):
    games = sorted(set(r.game for r in rows))
    return len(games), hashlib.sha256('\n'.join(games).encode()).hexdigest()


def residuals(rows, p, rng, draws=5000):
    """Resample full games, retaining overlapping leader seats in each game."""
    keys, ids = np.unique([r.game for r in rows], return_inverse=True)
    groups = np.zeros((len(keys), 4))
    np.add.at(groups, ids, np.eye(4)[[r.first for r in rows]] - p)
    indices = rng.integers(len(keys), size=(draws, len(keys)))
    return groups[indices].sum(axis=1) / np.bincount(ids)[indices].sum(axis=1)[:, None]


def report():
    train = collect('.local/openhex/competition', lambda n: not n.lower().startswith(EXCLUDED))
    elite = collect('.local/v3/elite', lambda n: n in LEADERS)
    hero = collect('.local/ladder/live22/replays', lambda n: n == HERO)
    if {r.board for r in hero} & {r.board for r in elite}:
        raise ValueError('overlapping test boards')
    np.set_printoptions(precision=3, suppress=True)
    rng = np.random.default_rng(203)
    print('train', len(train), digest(train), Counter(r.name for r in train))
    samples = []
    for name, rows in [('leaders', elite), ('Auction', hero)]:
        p, prior = predict(train, rows)
        print(name, len(rows), digest(rows), min(r.at for r in rows), max(r.at for r in rows))
        print('Log loss / Brier / accuracy', metrics(rows, p), 'constant', metrics(rows, prior))
        samples.append(residuals(rows, p, rng))
        cuts = [('all', rows)] + [(n, [r for r in rows if r.name == n]) for n in LEADERS]
        cuts += [(g, [r for r in rows if r.group == g]) for g in [(0, 0), (0, 1), (1, 0), (1, 1)]]
        cuts += [('dev first', [r for r in rows if r.first == 0]),
                 ('road inputs', [r for r in rows if r.group[0]])]
        paired = [r for r in rows if r.group == (1, 1)]
        print('Both pairs mean pips and road range',
              np.mean([r.inputs[:5] for r in paired], axis=0), sorted({r.inputs[-2] for r in paired}))
        cuts += [('all five', [r for r in paired if r.inputs[2]])]
        for label, sub in cuts:
            if sub:
                print(label, len(sub), 'first', np.bincount([r.first for r in sub], minlength=4),
                      'total', np.sum([r.totals for r in sub], axis=0),
                      'expected', p[[rows.index(r) for r in sub]].sum(axis=0),
                      'road first', sum(r.road_first for r in sub), 'growth by 3/6',
                      [sum(r.growth_turn is not None and r.growth_turn <= turn for r in sub)
                       for turn in (3, 6)])
    print('Hero minus leader residuals, 95% game bootstrap', np.quantile(
        samples[1] - samples[0], [.025, .5, .975], axis=0))
    for g in sorted(set(r.group for r in hero)):
        print('coverage', g, sum(r.group == g for r in train))
    groups = Counter(r.group for r in hero)
    matched = np.zeros(4)
    for group, n in groups.items():
        refs = [r.first for r in elite if r.group == group]
        if not refs:
            raise ValueError('unmatched stratum')
        matched += n * np.bincount(refs, minlength=4) / len(refs)
    print('Leader mix standardized to Auction openings', matched)


if __name__ == '__main__':
    report()
