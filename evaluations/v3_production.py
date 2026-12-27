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


def local():
    from .v3_restore import _preflight
    kinds = {'placeInitialSettlement': 'setupSettlementPlaced', 'buildSettlement': 'settlementBuilt',
             'buildCity': 'cityBuilt', 'endTurn': 'turnEnded'}
    for folder, first, count in [('panel1/v3trade', 131003000, 128), ('trade256', 131006000, 256)]:
        cfg, pairs = _preflight(Path('.local/v3') / folder)
        if (cfg['start'], len(pairs), cfg['policies'][0]) != (first, count, 'auctionv22'):
            raise ValueError('unexpected control')
        for pair in pairs:
            g = pair['games']['auctionv22']
            events = [dict(m, player=c, type=kinds[m['type']]) for _, c, m in g['trace']
                      if m['type'] in kinds]
            if g['turns'] != 1 + sum(e['type'] == 'turnEnded' for e in events):
                raise ValueError('incomplete control')
            events.append(dict(type='gameWon', player=g['winner']))
            board = layout(g['seed'], g['board_id'])
            stream = snapshots(board, ('red', 'blue', 'white', 'orange'), events, payouts=False)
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


if __name__ == '__main__':
    from itertools import chain
    report(chain(archive(), local()))
