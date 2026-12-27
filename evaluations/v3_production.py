"""Read-only opening production audit. No agent decisions, RNG replay or rollouts."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from .hexbridge.position import OFFSETS, xyz
from .v3_build_report import geography, layout
from .v3_shift import HERO, IDS, LEADERS

FIELDS = ('start', 'cities', 'sites', 'total', 'expected', 'dice', 'blocked', 'short', 'paid')


def snapshots(board, order, events, *, payouts=True):
    """Yield end-of-own-turn snapshots. Never carry a final state forward."""
    if len(order) != 4 or len(set(order)) != 4:
        raise ValueError('requires four seats')
    edges, _, pips = geography(board)
    corners = defaultdict(list)
    for tile in board['tiles']:
        if tile.get('number') and tile['terrain'] != 'desert':
            loc = xyz(tile['hex'])
            for delta in OFFSETS.values():
                corners[tuple(a + b for a, b in zip(loc, delta))].append((loc, tile['number']))
    robber = xyz(board['robber']) if payouts else None
    stats = {h: Counter() for h in order}
    homes, upgraded = {}, set()
    production = defaultdict(Counter)
    turn, rolls, setup = 0, 0, 0
    for e in events:
        k, h = e['type'], e.get('player')
        if k in ('setupSettlementPlaced', 'settlementBuilt', 'cityBuilt'):
            node = xyz(e['vertex'])
            if node not in edges:
                raise ValueError('unknown vertex')
            if k == 'cityBuilt':
                if homes.get(node) != h or node in upgraded:
                    raise ValueError('bad upgrade')
                upgraded.add(node)
                stat = 'cities'
            else:
                if node in homes:
                    raise ValueError('occupied vertex')
                homes[node] = h
                stat = 'start' if k == 'setupSettlementPlaced' else 'sites'
                setup += int(stat == 'start')
            stats[h][stat] += pips[node]
            stats[h]['total'] += pips[node]
            for loc, number in corners[node]:
                production[number, loc][h] += 1
            if stat == 'start' and setup == 8:
                if Counter(homes.values()) != Counter({c: 2 for c in order}):
                    raise ValueError('bad setup')
                for c in order:
                    yield c, 0, dict(start=stats[c]['start'], total=stats[c]['total'])
        elif k in ('knightPlayed', 'robberMoved'):
            robber = xyz(e['location'])
        elif k == 'diceRolled':
            if h != order[turn % 4] or setup != 8:
                raise ValueError('out-of-order roll')
            rolls += 1
            total = e['die1'] + e['die2']
            for row in stats.values():
                row['pips_exposed'] += row['total']
            for (number, loc), owners in production.items():
                if number == total:
                    for c, n in owners.items():
                        stats[c]['gross'] += n
                        if loc == robber:
                            stats[c]['blocked'] += n
        elif k == 'resourcesProduced':
            for c, cards in e['production'].items():
                stats[c]['paid'] += sum(cards.values())
        elif k in ('turnEnded', 'gameWon'):
            if h != order[turn % 4] or setup != 8:
                raise ValueError('out-of-order turn')
            own = turn // 4 + 1
            turn += 1
            if own not in (6, 12):
                continue
            x = stats[h]
            row = {k: x[k] for k in FIELDS[:4]}
            if payouts:
                short = x['gross'] - x['blocked'] - x['paid']
                if short < 0 or not rolls:
                    raise ValueError('payout exceeds own unblocked production')
                expected = x['pips_exposed'] / (36 * rolls)
                row.update(expected=expected, dice=x['gross'] / rolls - expected,
                           blocked=x['blocked'] / rolls, short=short / rolls, paid=x['paid'] / rolls)
            yield h, own, row
            if turn == 48:
                return


def archive():
    for group, folder in [('elite', 'v3/elite'), ('live', 'ladder/live22/replays')]:
        ids = []
        for path in sorted((Path('.local') / folder).glob('?' * 16 + '.json')):
            d = json.loads(path.read_text())
            if any(e['type'] == 'playerLeft' for e in d['events']):
                continue
            if (d['gameId'] != path.stem or d['status'] != 'completed'
                    or d['config']['victoryPoints'] != 10 or d['config']['diceMode'] != 'random'):
                raise ValueError('invalid public archive')
            ids.append(path.stem)
            board = dict(tiles=[dict(t, hex=t['location']) for t in d['board']['tiles']],
                         robber=d['board']['robber'])
            seats = {p['color']: p['botId'] == d['winnerBotId'] for p in d['players']
                     if p['name'] in (LEADERS if group == 'elite' else (HERO,))}
            yield group, path.stem, seats, snapshots(board, d['turnOrder'], d['events'])
        if sha256('\n'.join(ids).encode()).hexdigest() != IDS[group]:
            raise ValueError('unpinned replay set')


def local_snapshots(board, g):
    kinds = {'placeInitialSettlement': 'setupSettlementPlaced', 'buildSettlement': 'settlementBuilt',
             'buildCity': 'cityBuilt', 'endTurn': 'turnEnded'}
    events = [dict(m, player=c, type=kinds[m['type']]) for _, c, m in g['trace']
              if m['type'] in kinds]
    if g['turns'] != 1 + sum(e['type'] == 'turnEnded' for e in events):
        raise ValueError('incomplete control')
    events.append(dict(type='gameWon', player=g['winner']))
    return snapshots(board, ('red', 'blue', 'white', 'orange'), events, payouts=False)


def local():
    from .v3_restore import _preflight
    for folder, first, count in [('panel1/v3trade', 131003000, 128), ('trade256', 131006000, 256)]:
        cfg, pairs = _preflight(Path('.local/v3') / folder)
        if (cfg['start'], len(pairs), cfg['policies'][0]) != (first, count, 'auctionv22'):
            raise ValueError('unexpected control')
        for pair in pairs:
            g = pair['games']['auctionv22']
            stream = local_snapshots(layout(g['seed'], g['board_id']), g)
            yield 'local', g['seed'], {g['hero']: g['winner'] == g['hero']}, stream


def report(groups):
    rows = defaultdict(list)
    for group, ident, seats, stream in groups:
        states = {(c, t): row for c, t, row in stream}
        for (c, t), row in states.items():
            if c not in seats:
                continue
            peers = [x['total'] for (other, at), x in states.items() if at == t and other != c]
            above = row['total'] > mean(peers) if len(peers) == 3 else None
            rows[group, t].append((ident, seats[c], row, above))
    print('cohort turn outcome seats games', *FIELDS)
    for (group, t), records in sorted(rows.items()):
        for label in ('all', 'win', 'loss'):
            selected = [r for r in records if label == 'all' or r[1] == (label == 'win')]
            if selected:
                values = [f'{mean(r[2][k] for r in selected):.4f}' if k in selected[0][2] else '-'
                          for k in FIELDS]
                print(group, t, label, len(selected), len({r[0] for r in selected}), *values)
        for side in (True, False):
            outcome = [r[1] for r in records if r[3] is side]
            print('above' if side else 'other', sum(outcome), '/', len(outcome))


# Matched end-of-own-turn-six outcomes. Pips measure installed capacity.
METRICS = ('start', 'cities', 'sites', 'total', 'dev_buys', 'settlements', 'upgrades',
           'any_city', 'city_turn_capped7')
PURCHASES = {'buyDevCard': 'dev_buys', 'buildSettlement': 'settlements', 'buildCity': 'upgrades'}


def sixth(board, game):
    hero = game['hero']
    row = next((r for c, t, r in local_snapshots(board, game) if c == hero and t == 6), None)
    if row is None:
        return
    buys = Counter()
    first = 7
    for turn, actor, action in game['trace']:
        if turn > 21 + game['seat']:
            break
        kind = PURCHASES.get(action['type'])
        if kind and actor == hero:
            if (turn - 1) % 4 != game['seat']:
                raise ValueError('purchase outside own turn')
            buys[kind] += 1
            if kind == 'upgrades':
                first = min(first, (turn - 1) // 4 + 1)
    return dict(row, **{k: buys[k] for k in PURCHASES.values()},
                any_city=int(first < 7), city_turn_capped7=first)


def hold_split(games, first_moves=None):
    """Infer continuation provenance from the shared prefix, never from outcomes."""
    from .v3_panel import first_difference
    diff = first_difference({'games': games}, ('v3hold', 'v3city'))
    if not diff:
        return 'same'
    label = _pass_origin(games, diff)
    if first_moves is not None:
        first_moves[label][diff['control']['type'] + '->' + diff['trial']['type']] += 1
    return label


def _pass_origin(games, diff):
    if diff['player'] != diff['hero']:
        return 'rival_first'
    step = diff['step']
    prefix = games['v3hold']['trace'][:step]
    control = games['auctionv22']['trace']
    if prefix == control[:step]:
        if any(c == diff['hero'] and m['type'] == 'endTurn' and 1 <= diff['turn'] - t <= 4
               for t, c, m in prefix):
            return 'after_organic_pass'
    else:
        for a, b in zip(control, prefix):
            if a != b:
                if (a[:2] == b[:2] and a[1] == diff['hero'] and a[2]['type'] == 'buyDevCard'
                        and b[2]['type'] == 'endTurn'):
                    return 'after_forced_pass'
                break
    return 'other'


def matched(folder):
    """Require all arms. Metrics cover only boards where all heroes reached turn six.

    'cities' and 'sites' are added pips. 'upgrades' and 'settlements' count builds.
    First city timing assigns 7 when no city was built through six. Hold labels
    describe the shared action prefix, not an observed internal policy flag.
    """
    from .v3_results import extract, read
    from .v3_panel import validate
    if not (folder / 'games').is_dir():
        raise ValueError('select the full panel root')
    panel = extract(folder)
    cfg = panel['source']
    names = cfg['policies']
    if names[0] != 'auctionv22' or cfg.get('shared_control'):
        raise ValueError('expected shared V2.2 control at panel root')
    sums = {name: Counter() for name in names}
    signatures = {name: sha256() for name in names}
    splits, first_moves = Counter(), defaultdict(Counter)
    retained = 0
    for seed in range(cfg['start'], cfg['start'] + cfg['count']):
        games = {}
        for name in names[1:]:
            pair = read(folder / name / f'{seed}.json')['games']
            if games and pair[names[0]] != games[names[0]]:
                raise ValueError('inconsistent shared control')
            games.update(pair)
        board = layout(seed, games[names[0]]['board_id'])
        rows = {}
        for name, g in games.items():
            validate(g)
            if 'trace_sha256' in g and sha256(json.dumps(
                    g['trace'], sort_keys=True).encode()).hexdigest() != g['trace_sha256']:
                raise ValueError('changed trace')
            signatures[name].update(g['actions_sha256'].encode())
            rows[name] = sixth(board, g)
        if {'v3hold', 'v3city'} <= games.keys():
            splits[hold_split(games, first_moves)] += 1
        if all(rows.values()):
            retained += 1
            for name, row in rows.items():
                sums[name].update(row)
    if any(signatures[n].hexdigest() != panel['arms'][n]['actions'] for n in names):
        raise ValueError('panel changed after validation')
    if not retained:
        raise ValueError('no complete sixth-turn groups')
    result = dict(boards=cfg['count'], matched=retained, totals=sums,
                  mean_deltas={}, hold_city_first_difference_all_boards=splits,
                  hold_city_first_moves=first_moves)

    def contrast(label, positive, negative):
        result['mean_deltas'][label] = {
            k: round((sum(sums[n][k] for n in positive) -
                      sum(sums[n][k] for n in negative)) / retained, 5) for k in METRICS}

    for name in names[1:]:
        contrast(name + '-control', [name], [names[0]])
    if splits:
        contrast('city-hold', ['v3city'], ['v3hold'])
    if {'v3supplier', 'v3city', 'v3growthprice'} <= sums.keys():
        contrast('interaction', ['v3growthprice', names[0]], ['v3supplier', 'v3city'])
    return result


if __name__ == '__main__':
    import argparse
    from itertools import chain
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--panel', type=Path, help='completed shared-control panel root')
    args = parser.parse_args()
    if args.panel:
        print(json.dumps(matched(args.panel), indent=2))
    else:
        report(chain(archive(), local()))
