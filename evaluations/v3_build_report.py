"""Read completed panel comparisons without executing decisions or advancing games.

    python -m evaluations.v3_build_report .local/v3/panel1/CHALLENGER [--cases]

Turns are the hero's own turns, counted from one. Growth means a paid settlement
or city. Pips are gross expected production per 36 rolls without robber or bank
shortage. Routes count distinct empty settlement sites at distance zero or
exactly one additional road from the current network, ignoring resources and
piece inventory. Never add counts across different snapshots of the same site.

The action trace omits dice outcomes, theft contents, draws and hand snapshots.
A proven hold is a completed hero turn ending with at least one known sheep,
wheat and ore while the deck still contains cards. This lower bound misses
unseen receipts, and does not establish intent. Unplayed devs may include VP.

Paired estimates use only boards with both measurements, retaining the original
denominator for reach indicators. Timing and conditional pip means can therefore
have selection bias. Percentile intervals resample whole pairs within field and
seat with a fixed seed. No intervals when any represented cell has just one
usable pair. Full-game counts also reflect game duration. No multiplicity
correction or win-rate claims. Changed-only subsets are descriptive.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from openhex import generate_standard_board, to_json
from openhex.json_codec import convert_state_field_names
from openhex.types import STANDARD_DEV_DECK

from .hexbridge.position import OFFSETS, TERRAIN, xyz
from .v3_changes import read


COSTS = {'buildSettlement': ('wood', 'brick', 'wheat', 'sheep'),
         'buildRoad': ('wood', 'brick'), 'buildCity': ('ore',)*3 + ('wheat',)*2,
         'buyDevCard': ('wheat', 'ore', 'sheep')}
PLAYS = ('playKnight', 'playMonopoly', 'playYearOfPlenty', 'playRoadBuilding')


def layout(seed, board_id):
    """Only recover public starting geometry. Reject engine or seed mismatch."""
    board = convert_state_field_names({'board': to_json(generate_standard_board(seed))})['board']
    if sha256(json.dumps(board, sort_keys=True).encode()).hexdigest() != board_id:
        raise ValueError('Seed does not reproduce public board')
    return board


def geography(board):
    edges, starts, pips = defaultdict(set), defaultdict(Counter), Counter()
    for tile in board['tiles']:
        nodes = [tuple(a+b for a, b in zip(xyz(tile['hex']), d)) for d in OFFSETS.values()]
        for u, v in zip(nodes, nodes[1:] + nodes[:1]):
            edges[u].add(v)
            edges[v].add(u)
            resource = TERRAIN[tile['terrain']]
            if resource:
                starts[u][resource.lower()] += 1
                pips[u] += 6 - abs(7 - tile['number'])
    return edges, starts, pips


def routes(hero, edges, homes, roads):
    network = {n for edge, c in roads.items() if c == hero for n in edge}
    network.update(n for n, c in homes.items() if c == hero)
    def free(n):
        return n not in homes and edges[n].isdisjoint(homes)
    direct = {n for n in network if free(n)}
    one = {v for u in network if homes.get(u, hero) == hero for v in edges[u]
           if free(v) and frozenset((u, v)) not in roads}
    return direct, one - direct


def guaranteed_ends(trace, hero, grant):
    """Conservative resource floors. Never recover RNG state or private draws."""
    floor = Counter(grant)
    deck = sum(STANDARD_DEV_DECK.values())
    offers = {}
    for turn, actor, m in trace:
        k = m['type']
        if k == 'buyDevCard':
            deck -= 1
        if k == 'proposeTrade':
            offers[len(offers)+1] = actor, m
            if actor == hero:
                floor |= Counter(m['offering'])
        elif k == 'acceptTrade' and actor == hero:
            floor |= Counter(offers[m['tradeId']][1]['requesting'])
        elif k == 'confirmTrade':
            sender, quote = offers[m['tradeId']]
            partner = m.get('partner') or actor
            if hero in (sender, partner):
                give, get = quote['offering'], quote['requesting']
                if sender != hero:
                    give, get = get, give
                floor -= Counter(give)
                floor += Counter(get)
        elif k == 'playMonopoly' and actor != hero:
            floor.pop(m['resource'], None)
        elif k == 'stealFromPlayer' and m['target'] == hero:
            # Any one type may have been lost. Decrease every positive floor.
            floor -= Counter(floor.keys())
        elif actor == hero:
            if k in COSTS:
                floor -= Counter(COSTS[k])
            elif k == 'tradeWithBank':
                floor -= Counter(m['offering'])
                floor += Counter(m['requesting'])
            elif k == 'playYearOfPlenty':
                floor += Counter(m['resources'])
            elif k == 'discardResources':
                floor -= Counter(m['resources'])
            elif k == 'endTurn' and deck > 0 and all(floor[r] for r in COSTS['buyDevCard']):
                yield turn


def metrics(game, geo):
    hero, trace = game['hero'], game['trace']
    graph, starts, pips = geo
    homes, roads, cities = {}, {}, set()
    opening, upgrades, expansions = [], [], []
    purchases, usage = Counter(), Counter()
    first = {}
    turns = (game['turns'] + 3 - game['seat']) // 4
    counts = Counter()
    snapshots = {}
    def snapshot(label):
        direct, one = routes(hero, graph, homes, roads)
        snapshots[label+'_direct'] = len(direct)
        snapshots[label+'_one_road'] = len(one)
        snapshots[label+'_best_pips'] = max((pips[n] for n in direct | one), default=0)
        snapshots[label+'_production'] = sum(pips[n]*(1 + (n in cities))
                                             for n, c in homes.items() if c == hero)

    for t, c, m in trace:
        k = m['type']
        if t and 'setup_direct' not in snapshots:
            snapshot('setup')
        if k in ('placeInitialRoad', 'buildRoad', 'placeFreeRoad'):
            edge = frozenset(map(xyz, m['edge']))
            if len(edge) != 2 or edge in roads or any(edge - {n} - graph[n] for n in edge):
                raise ValueError('Invalid road geometry')
            roads[edge] = c
        if k in ('placeInitialSettlement', 'buildSettlement', 'buildCity'):
            node = xyz(m['vertex'])
            if k == 'buildCity':
                if homes.get(node) != c or node in cities:
                    raise ValueError('Expected own settlement for upgrade')
                cities.add(node)
            elif node not in graph or node in homes or not graph[node].isdisjoint(homes):
                raise ValueError('Invalid settlement')
            else:
                homes[node] = c
        if c != hero:
            continue
        if k == 'placeInitialSettlement':
            opening.append(node)
        if k in COSTS:
            own = (t-1)//4 + 1
            purchases[k] += 1
            first.setdefault(k, own)
            if k in ('buildCity', 'buildSettlement'):
                first.setdefault('growth', own)
                (upgrades if k == 'buildCity' else expansions).append(pips[node])
            elif k == 'buyDevCard' and 'growth' not in first:
                counts['dev_before_growth'] += 1
        if k in PLAYS:
            usage[k] += 1
        if k == 'tradeWithBank':
            counts['bank_paid'] += sum(m['offering'].values())
            counts['bank_received'] += sum(m['requesting'].values())
        if k == 'placeFreeRoad':
            counts['free_roads'] += 1
        if k == 'endTurn' and (t-1)//4 == 5:
            snapshot('six')
    if len(opening) != 2:
        raise ValueError('Expected two setup settlements')
    snapshot('final')
    if turns == 6 and 'six_direct' not in snapshots:
        snapshot('six')
    if turns < 6:
        for suffix in ('direct', 'one_road', 'best_pips', 'production'):
            snapshots['six_'+suffix] = None
    holds = list(guaranteed_ends(trace, hero, starts[opening[1]]))
    buys = {t for t, c, m in trace if c == hero and m['type'] == 'buyDevCard'}
    used = sum(usage.values())
    if used > purchases['buyDevCard']:
        raise ValueError('More plays than cards bought')
    out = dict(turns=turns, total_buys=sum(purchases.values()), dev_played=used,
               dev_unplayed=purchases['buyDevCard']-used, proven_holds=len(holds),
               proven_holds_no_buy=sum(t not in buys for t in holds),
               city_pips_total=sum(upgrades), settlement_pips_total=sum(expansions),
               first_city_pips=upgrades[0] if upgrades else None,
               first_settlement_pips=expansions[0] if expansions else None,
               growth_by_six=int(first.get('growth', 7) <= 6) if turns >= 6 else None,
               **snapshots)
    for key in ('free_roads', 'dev_before_growth', 'bank_paid', 'bank_received'):
        out[key] = counts[key]
    out.update({k: purchases[k] for k in COSTS})
    out.update({k: usage[k] for k in PLAYS})
    for k in ('growth', 'buildSettlement', 'buildCity', 'buyDevCard'):
        out['first_'+k] = first.get(k)
        out['ever_'+k] = int(k in first)
    return out


def aggregate(rows):
    """Equal weight per usable board. Identical sample masks on the two arms."""
    if not rows:
        return dict(pairs=0, metrics={})
    stats, weights = {}, {}
    for metric in rows[0]['control']:
        both = [r for r in rows if r['control'][metric] is not None and r['trial'][metric] is not None]
        if not both:
            stats[metric] = dict(n=0, control=None, trial=None, delta=None, ci95=None)
            continue
        x = np.array([[r[k][metric] for k in ('control', 'trial')] for r in both], dtype=float)
        delta = x[:, 1]-x[:, 0]
        groups = defaultdict(list)
        for i, row in enumerate(both):
            groups[row['field'], row['seat']].append(i)
        ci = None
        if min(map(len, groups.values())) > 1:
            # Draw counts once per coverage mask. Reuse them across metrics.
            mask = tuple(r['seed'] for r in both)
            if mask not in weights:
                rng = np.random.default_rng(842)
                w = np.zeros((4000, len(both)), dtype=np.int32)
                for cell in groups.values():
                    n = len(cell)
                    w[:, cell] = rng.multinomial(n, [1/n]*n, size=len(w))
                weights[mask] = w
            ci = np.percentile(weights[mask] @ delta / len(both), [2.5, 97.5]).tolist()
        stats[metric] = dict(n=len(both), control=float(x[:, 0].mean()), trial=float(x[:, 1].mean()),
                             delta=float(delta.mean()), ci95=ci)
    return dict(pairs=len(rows), metrics=stats)


def analyze(folder, cases=False):
    cfg, pairs, changes = read(folder)
    rows = []
    for pair in pairs:
        seed, seat, field = pair['key']
        geo = geography(layout(seed, pair['games'][cfg['policies'][0]]['board_id']))
        a, b = [metrics(pair['games'][policy], geo) for policy in cfg['policies']]
        rows.append(dict(seed=seed, seat=seat, field=field, changed=str(seed) in changes,
                         control=a, trial=b))
    out = dict(policies=cfg['policies'], notes=[
        'First purchases use hero turn numbers. Paired n excludes missing values in either arm.',
        'Production and routes are gross geometry measures. Proven holds are lower bounds.',
        'Intervals resample whole pairs within seat and field. Changed subsets are descriptive.',
    ], all=aggregate(rows),
               changed=aggregate([r for r in rows if r['changed']]))
    if cases:
        out['cases'] = rows
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--cases', action='store_true')
    print(json.dumps(analyze(**vars(parser.parse_args())), indent=2, sort_keys=True))
