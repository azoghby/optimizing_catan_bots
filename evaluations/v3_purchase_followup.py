"""Read-only follow-up for the completed paired learning128 arena."""
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from openhex.types import STANDARD_DEV_DECK

from . import v3_build_report as build
from . import v3_market_report as market
from .v3_panel import validate

ROOT = Path('.local/v3/learning128')
ARMS = ['v3adaptpop', 'v3adapt']
RESOURCES = ('wood', 'brick', 'sheep', 'wheat', 'ore')
PROJECTS = {k: Counter(v) for k, v in build.COSTS.items() if k != 'buildRoad'}
DRAW = 'buyDevCard'


def terms(offer, actor, move):
    """Return inactive partner, give and get from the confirming seat's view."""
    sender, quote = offer
    if quote.get('counterTo') is not None:
        if sender == actor or move.get('partner') not in (None, sender):
            raise ValueError('invalid counterparty')
        return sender, Counter(quote['requesting']), Counter(quote['offering'])
    if sender != actor or not move.get('partner') or actor == move['partner']:
        raise ValueError('invalid partner')
    return move['partner'], Counter(quote['offering']), Counter(quote['requesting'])


class Bounds:
    """Coordinatewise bounds for the actor. Hidden dice and theft are never restored."""

    def __init__(self, grant):
        self.low, self.high = Counter(grant), Counter(grant)

    def require(self, cards):
        self.low |= Counter(cards)
        if self.low - self.high:
            raise ValueError('price exceeds possible hand')

    def pay(self, give, get=()):
        self.require(give)
        for hand in (self.low, self.high):
            hand.subtract(give)
            hand.update(get)

    def roll(self, claims):
        # Different types need not attain their maxima on the same roll.
        for resource in RESOURCES:
            self.high[resource] = min(19, self.high[resource] + max(
                (cards[resource] for cards in claims.values()), default=0))

    def lost(self):
        self.low -= Counter(self.low.keys())

    def gained(self):
        self.high.update(RESOURCES)


def availability(hand, costs):
    return {k for k, c in costs.items() if not (c - hand)}


def affected(bounds, give, get, costs):
    """Direct recipes only. Declining pending deals may be required before building."""
    bounds.require(give)
    safe = availability(bounds.low, costs)
    possible = availability(bounds.high, costs)
    bounds.pay(give, get)
    after = availability(bounds.low, costs)
    maybe = availability(bounds.high, costs)
    return dict(before=sorted(safe), after=sorted(after), lost=sorted(safe - maybe),
                exposed=sorted(safe - after), new=sorted(after - possible))


def forecast(board, homes, cities, hero, robber):
    claims = defaultdict(Counter)
    for tile in board['tiles']:
        resource = build.TERRAIN[tile['terrain']]
        if not resource or build.xyz(tile['hex']) == robber:
            continue
        for delta in build.OFFSETS.values():
            node = tuple(a+b for a, b in zip(build.xyz(tile['hex']), delta))
            if homes.get(node) == hero:
                claims[tile['number']][resource.lower()] += 1 + int(node in cities)
    return claims


def analyze_game(game, board, geo):
    hero = game['hero']
    edges, starts, _ = geo
    homes, roads, cities = {}, {}, set()
    robber = build.xyz(board['robberHex'])
    hand = None
    deck = sum(STANDARD_DEV_DECK.values())
    offers, deals, purchases = {}, [], []
    turn = 0
    for i, (t, actor, move) in enumerate(game['trace']):
        if t > 24:
            break
        k = move['type']
        if t != turn:
            raise ValueError('bad trace turn')
        if k in ('placeInitialSettlement', 'buildSettlement'):
            node = build.xyz(move['vertex'])
            homes[node] = actor
            if k == 'placeInitialSettlement' and actor == hero:
                hand = Bounds(starts[node])
        if k == 'buildCity':
            cities.add(build.xyz(move['vertex']))
        if k in ('placeInitialRoad', 'buildRoad', 'placeFreeRoad'):
            roads[frozenset(map(build.xyz, move['edge']))] = actor
            if k == 'placeInitialRoad' and len(roads) == 8:
                turn = 1
        if k == 'endTurn':
            turn += 1
        if t == 0:
            continue
        if hand is None:
            raise ValueError('no opening hand')
        if k == 'rollDice':
            hand.roll(forecast(board, homes, cities, hero, robber))
        elif k in ('moveRobber', 'playKnight'):
            robber = build.xyz(move['hex'])
        elif k == 'stealFromPlayer':
            if actor == hero:
                hand.gained()
            elif move['target'] == hero:
                hand.lost()
        elif k == 'playMonopoly':
            r = move['resource']
            if actor == hero:
                hand.high[r] = 19
            else:
                hand.low[r] = hand.high[r] = 0
        elif k == 'proposeTrade':
            offers[len(offers)+1] = actor, move
            if actor == hero:
                hand.require(move['offering'])
        elif k == 'acceptTrade' and actor == hero:
            hand.require(offers[move['tradeId']][1]['requesting'])
        elif k == 'confirmTrade':
            partner, give, get = terms(offers[move['tradeId']], actor, move)
            if actor == hero:
                own = {n for n, c in homes.items() if c == hero}
                recipes = {}
                if deck > 0:
                    recipes[DRAW] = PROJECTS[DRAW]
                if len(own & cities) < 4 and own - cities:
                    recipes['buildCity'] = PROJECTS['buildCity']
                if len(own - cities) < 5 and build.routes(hero, edges, homes, roads)[0]:
                    recipes['buildSettlement'] = PROJECTS['buildSettlement']
                change = affected(hand, give, get, recipes)
                price = 'parity' if give.total() == get.total() else (
                    'premium' if get.total() > give.total() else 'paid extra')
                deals.append(dict(seed=game['seed'], hero=hero, t=t, index=i, price=price,
                                  give=dict(give), get=dict(get), partner=partner, **change))
            elif partner == hero:
                hand.pay(get, give)
        elif k == DRAW:
            deck -= 1
        if actor != hero:
            continue
        if k in build.COSTS:
            hand.pay(build.COSTS[k])
            purchases.append((t, i, k))
        elif k == 'tradeWithBank':
            hand.pay(move['offering'], move['requesting'])
        elif k == 'playYearOfPlenty':
            hand.pay((), move['resources'])
        elif k == 'discardResources':
            hand.pay(move['resources'])
            for r in RESOURCES:
                hand.high[r] = min(hand.high[r], sum(move['resources'].values()) + 1)
    if turn != 25:
        raise ValueError('incomplete six-turn horizon')
    return label(deals, purchases)


def label(deals, purchases):
    """Attach outcomes only after reconstructing all prefix estimates."""
    rows = []
    for i, deal in enumerate(deals):
        t, idx = deal['t'], deal['index']
        spent = [k for turn, j, k in purchases if turn == t and j > idx]
        earlier = [k for _, j, k in purchases if j < idx]
        last = i + 1 == len(deals) or deals[i+1]['t'] != t
        rows.append(dict(deal, spent=spent, last=last,
                         early=not any(k in ('buildCity', 'buildSettlement') for k in earlier),
                         missed=sorted(set(deal['before']) - set(spent)),
                         delay=sorted(set(deal['lost']) - set(spent))))
    return rows


def summary(rows):
    return dict(n=len(rows), boards=len({r['seed'] for r in rows}),
                draw=sum(DRAW in r['spent'] for r in rows),
                growth=sum(any(k in ('buildCity', 'buildSettlement') for k in r['spent']) for r in rows),
                before=sum(bool(r['before']) for r in rows),
                missed=sum(bool(r['missed']) for r in rows),
                exposed=sum(bool(r['exposed']) for r in rows),
                lost=sum(bool(r['lost']) for r in rows),
                delay=sum(bool(r['delay']) for r in rows),
                new=sum(bool(r['new']) for r in rows))


def contrast(rows, pairs, price, draws=4000):
    """Price-minus-parity draw rate. Resample complete boards within seat/field."""
    groups = defaultdict(list)
    for i, pair in enumerate(pairs):
        seed, seat, field = pair['key']
        groups[seat, field].append(i)
    ids = {pair['key'][0]: i for i, pair in enumerate(pairs)}
    data = np.zeros((len(ids), 4))
    for r in rows:
        if r['price'] in ('parity', price):
            col = 2 * int(r['price'] == price)
            data[ids[r['seed']], col] += 1
            data[ids[r['seed']], col+1] += int(DRAW in r['spent'])
    rng = np.random.default_rng(702)
    totals = np.zeros((draws, 4))
    for ids_in_cell in groups.values():
        sample = rng.choice(ids_in_cell, (draws, len(ids_in_cell)))
        totals += data[sample].sum(axis=1)
    if not totals[:, (0, 2)].all():
        return None
    delta = totals[:, 3]/totals[:, 2] - totals[:, 1]/totals[:, 0]
    return np.round(np.quantile(delta, [.025, .975])*100, 1).tolist()


def run():
    if (ROOT / 'SOURCE_DRIFT').exists() or (ROOT.parent / 'SOURCE_DRIFT').exists():
        raise ValueError('quarantined panel')
    cfg, report, pairs = market.read(ROOT)
    if (cfg['policies'] != ARMS or cfg['start'] != 131004000 or cfg['count'] != 128
            or cfg['revision'] != '62e083fedbd60f3cb36803e6f8678a49d7c085af'):
        raise ValueError('unexpected or quarantined panel')
    metrics, closes = [], defaultdict(list)
    for pair in pairs:
        seed, seat, field = pair['key']
        control, trial = (pair['games'][name] for name in ARMS)
        board = build.layout(seed, control['board_id'])
        if trial['board_id'] != control['board_id']:
            raise ValueError('unpaired geometry')
        geo = build.geography(board)
        row = dict(seed=seed, seat=seat, field=field)
        for key, game in [('control', control), ('trial', trial)]:
            validate(game)
            market.measures(game)
            if (Counter(m['type'] for _, _, m in game['trace']) != game['counts']
                    or Counter(m['type'] for _, c, m in game['trace'] if c == game['hero']) != game['hero_moves']):
                raise ValueError('trace counts disagree')
            row[key] = build.metrics(game, geo)
            closes[key].extend(analyze_game(game, board, geo))
        metrics.append(row)
    print(cfg, 'gains and losses', report['gains'], report['losses'])
    for k, value in build.aggregate(metrics)['metrics'].items():
        print(k, value)
    for arm, cases in closes.items():
        for scope, sub in [('all', cases), ('last', [r for r in cases if r['last']]),
                           ('last before growth', [r for r in cases if r['last'] and r['early']])]:
            for price in ('parity', 'premium', 'paid extra'):
                print(arm, scope, price, summary([r for r in sub if r['price'] == price]))
        before = [r for r in cases if r['last'] and r['early']]
        for price in ('premium', 'paid extra'):
            print(arm, price, 'minus parity CI', contrast(before, pairs, price))
        print(arm, 'known missed options and purchases',
              Counter((tuple(r['missed']), tuple(r['spent'])) for r in cases if r['missed']))
        print('delays', arm, [r for r in cases if r['delay']][:5])
        print('examples', arm, [r for r in cases if r['last'] and r['missed']][:3])
        for r in cases:
            if r['missed'] and not r['spent']:
                trace = next(p['games'][ARMS[int(arm == 'trial')]]['trace']
                             for p in pairs if p['key'][0] == r['seed'])
                later = next(((t, m['type']) for t, c, m in trace[r['index']+1:]
                              if c == r['hero'] and m['type'] in build.COSTS), None)
                print('deferred', arm, r, 'next purchase', later)
    for row in metrics:
        if row['control']['dev_before_growth'] != row['trial']['dev_before_growth']:
            print('shift', row['seed'], *[(row[k]['dev_before_growth'], row[k]['first_growth'])
                                          for k in ('control', 'trial')])
            for arm, cases in closes.items():
                print(arm, [(r['t'], r['price'], r['give'], r['get'], r['spent'], r['before'], r['after']) for r in cases
                            if r['early'] and r['seed'] == row['seed']])


if __name__ == '__main__':
    run()
