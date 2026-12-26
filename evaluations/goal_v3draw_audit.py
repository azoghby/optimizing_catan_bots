"""Audit late buys in completed Auction V2.2 controls and filtered live replays."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from random import Random

from catanatron import state_functions as sf

from bots.endgame import rates
from bots.land_strategy import DEVELOPMENT, CITY, SETTLEMENT, ROAD_SETTLEMENT
from bots.player import unseen_development
from bots.v23 import shortage
from .goal_rfinish import witness
from .goal_v2plan import finishes
from .hexbridge.agent import connected
from .hexbridge.position import DEV, color
from .r_valuelearn import Ledger, PUBLIC_DEV
from .v3_restore import _action, _preflight, digest, local

CHECK = {'turnEnded', 'bankTradeExecuted', 'cityBuilt', 'settlementBuilt', 'roadBuilt', 'devCardBought'}
ZERO = (0,)*5


def opportunities(s, hero, gap, deck):
    """Fund draw-only or a legal single building plus draws before spending."""
    hand = tuple(sf.get_player_freqdeck(s, hero))
    pool = unseen_development(s, hero)
    board = s.board
    options = [('draw', ZERO, gap)]
    if gap == 2:
        pieces = Counter(kind for c, kind in board.buildings.values() if c == hero)
        if pieces['CITY'] < 4 and pieces['SETTLEMENT']:
            options.append(('city', CITY, 1))
        if pieces['SETTLEMENT'] < 5:
            if board.buildable_node_ids(hero):
                options.append(('settle', SETTLEMENT, 1))
            elif sum(c == hero for c in board.roads.values()) < 30 and any(
                    connected(board, hero, edge) and not board.board_buildable_ids.isdisjoint(edge)
                    for edge in board.buildable_edges(hero)):
                options.append(('extend', ROAD_SETTLEMENT, 1))
    best = (0., 0, '')
    prices = rates(board, hero)
    for kind, base, need in options:
        cap = min(deck, (sum(hand) - sum(base)) // 3, sum(pool))
        for n in range(cap, need-1, -1):
            cost = tuple(b+n*d for b,d in zip(base, DEVELOPMENT))
            if not shortage(hand, cost, prices, s.resource_freqdeck):
                chance = finishes(tuple(pool), n, need, None)[0]
                if chance > best[0]:
                    best = chance, n, kind
                break
    return best


def filtered(prefix, actor):
    for e in prefix:
        event = local.convert_event_field_names(local.filter_event_for_player(e, actor))
        if event['type'] == 'monopolyPlayed':
            event.setdefault('collected', {})
        yield event


def snapshots(board, order, hero, events):
    ledger = Ledger(board, order, hero)
    who = color(hero)
    played = Counter()
    bought = Counter()
    remaining, turn, active, used = 25, 0, None, False
    for e in events:
        t, actor = e['type'], e.get('player')
        if t == 'diceRolled':
            turn += 1
            active = actor
        points = ledger.points[hero] + ledger.dev['victoryPoint'] + 2*((ledger.road == hero)+(ledger.army == hero))
        if active == actor == hero and t in CHECK and points in (8,9):
            s = ledger.snapshot()
            s.current_turn_index = order.index(hero)
            s.is_road_building = False
            key = sf.player_key(s, who) + '_'
            s.player_state[key+'HAS_ROLLED'] = True
            s.player_state[key+'HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN'] = used
            for raw, name in DEV.items():
                s.player_state[key+name+'_OWNED_AT_START'] = ledger.dev[raw] > bought[raw]
                for seat in order:
                    s.player_state[sf.player_key(s, color(seat))+'_PLAYED_'+name] = played[seat, raw]
            hand = tuple(sf.get_player_freqdeck(s, who))
            chance, draws, plan = opportunities(s, who, 10-points, remaining)
            proof = witness(s, who, hand, 10-points) if chance or t == 'devCardBought' else None
            yield turn, points, t, chance, draws, plan, proof.action_type.name if proof else None
        if t in PUBLIC_DEV:
            played[actor, PUBLIC_DEV[t]] += 1
            used |= actor == hero
        if t == 'devCardBought':
            remaining -= 1
            if actor == hero:
                bought[e['card']] += 1
        if t == 'turnEnded':
            active, used = None, False
            bought.clear()
        ledger.apply(e)


def historical(game, check=None):
    seed = game['seed']
    state = local.GameState.new_game(local.GameConfig(),local.generate_standard_board(seed),
                                     list(local.PlayerColor))
    board = local.convert_state_field_names(local.to_json(state))['board']
    if digest(board) != game['board_id']:
        raise ValueError('board mismatch')
    order = tuple(c.value for c in state.turn_order)
    engine = local.OpenHexEngine(Random(seed))
    streams = {k: Random(f'{prefix}-{seed}') for k, prefix in
               [('rollDice', 'dice'), ('buyDevCard', 'deck'), ('stealFromPlayer', 'theft')]}
    other = Random(f'other-{seed}')
    previous, recorded = None, None
    history = []

    def stream():
        nonlocal state, previous, recorded
        for turn, actor, move in game['trace']:
            if state.turn_number != turn or state.winner:
                raise ValueError('trace desynchronization')
            engine.rng = streams.get(move['type'], other)
            previous, recorded = state, move
            result = engine.execute_action(state, _action(move, actor))
            if not result.success:
                raise ValueError('invalid prefix')
            state = result.state
            batch = list(filtered(map(local.to_json, result.events), game['hero']))
            yield from batch
            if check is not None:
                history.extend(batch)
        if state.winner.value != game['winner']:
            raise ValueError('wrong historical winner')
    rows = []
    for row in snapshots(board, order, game['hero'], stream()):
        if check is not None and (row[3] or row[6]):
            check(row, previous, recorded, board, history)
        rows.append(row)
    return rows


def live():
    for i, row in enumerate(csv.DictReader(Path('docs/auction_v22_ranked.csv').read_text().splitlines()), 1):
        doc = json.loads(Path('.local/ladder/live22/replays', row['game']+'.json').read_text())
        if (doc['status'] != 'completed' or doc['gameId'] != row['game']
                or any(e['type']=='playerLeft' for e in doc['events'])):
            raise ValueError('incomplete replay')
        hero = doc['turnOrder'][int(row['seat'])]
        if not any(p['name']=='AuctionV22' and p['color']==hero for p in doc['players']):
            raise ValueError('wrong seat')
        board = local.convert_state_field_names({'board':doc['board']})['board']
        yield i, list(snapshots(board, doc['turnOrder'], hero, filtered(doc['events'], hero)))


def panel():
    _, pairs = _preflight(Path('.local/v3/panel1/v3trade'))
    for pair in pairs:
        game = pair['games']['auctionv22']
        yield game['seed'], historical(game)


def summary(records):
    counts = Counter()
    for seed, rows in records:
        counts['games'] += 1
        counts['games_late'] += bool(rows)
        by_turn = defaultdict(list)
        for row in rows:
            by_turn[row[0]].append(row)
        for turn, window in by_turn.items():
            counts['late_turns'] += 1
            for i, (_, points, choice, chance, draws, plan, proof) in enumerate(window):
                counts[choice] += 1
                if choice == 'devCardBought' and proof:
                    counts['bought_with_proof'] += 1
                    print('proof', seed, turn, points, proof)
                if chance and not proof:
                    counts['live_'+choice] += 1
                    if i == 0 or not any(x[3] and not x[6] for x in window[:i]):
                        counts[f'window_{points}'] += 1
                        counts['at_least_20'] += chance >= .2
                        counts['at_least_50'] += chance >= .5
                        counts['first_'+plan] += 1
                        if not any(x[2]=='devCardBought' for x in window[i:]) and window[-1][2]=='turnEnded':
                            counts['unattempted'] += 1
                            print('unattempted', seed, turn, window[i:])
                if choice=='turnEnded' and chance:
                    counts['ended_funded'] += 1
                    print('end', seed, turn, window)
    return dict(counts)


def recheck():
    """Reproduce identified misses and execute only deterministic bank imports."""
    from .v3_restore import _choose, _replay, filtered as observe, restore_observer
    _, pairs = _preflight(Path('.local/v3/panel1/v3trade'))
    for seed, turn, kind in ((131003043,56,'tradeWithBank'), (131003043,64,'tradeWithBank'),
                             (131003103,56,'endTurn')):
        row = next(p['games']['auctionv22'] for p in pairs if p['key'][0] == seed)
        hero = row['hero']
        step = next(i for i,(t,c,m) in enumerate(row['trace'])
                    if t == turn and c == hero and m['type'] == kind)
        board, view, history = _replay(seed, row, step)
        if _choose('auctionv22', True, board, view, hero, history) != row['trace'][step][2]:
            raise ValueError('V2.2 choice drift')
        state = restore_observer(board, view, history, 6321, hero=hero)
        engine = local.OpenHexEngine(Random(8420))
        sequence = []
        for _ in range(4):
            move = _choose('v3draw', True, board, view, hero, history)
            action = _action(move, hero)
            if engine._validate(state, action):
                raise ValueError('invalid action')
            sequence.append(move['type'])
            if move['type'] != 'tradeWithBank':
                break
            result = engine.execute_action(state, action)
            if not result.success:
                raise ValueError('unexpected bank failure')
            history.extend(filtered(map(local.to_json,result.events),hero))
            state = result.state
            view = observe(state,hero)
        print(seed, turn, sequence)


def transfer():
    """Frozen candidate dry-run at recorded roots only. No alternate imports execute."""
    from .v3_restore import _choose, _private_check, filtered as observe
    from .v3_panel import validate

    cfg, pairs = _preflight(Path('.local/v3/trade256'))
    if (cfg['start'] != 131006000 or len(pairs) != 256 or cfg['policies'] != ['auctionv22','v3trade']
            or cfg['revision'] != '32f0c359095e137b46bb61cb2e9d7cda08fd641c'):
        raise ValueError('wrong transfer archive')
    counts = Counter()
    changed = set()

    def records():
        for pair in pairs:
            game = pair['games']['auctionv22']
            validate(game)
            seed, hero = game['seed'], game['hero']
            replies = defaultdict(list)

            def check(row, state, recorded, board, history):
                turn, points, event, chance, draws, plan, proof = row
                if (state.turn_number != turn or state.current_player.value != hero
                        or state.compute_vp(state.current_player) != points):
                    raise ValueError('ledger mismatch')
                view = observe(state,hero)
                _private_check(view,history,hero)
                base, trial = [_choose(name,cfg['cached'],board,view,hero,history)
                               for name in ('auctionv22','v3draw')]
                if local.OpenHexEngine(Random(1))._validate(state, _action(trial,hero)):
                    raise ValueError('illegal dry action')
                counts['prompts'] += 1
                counts['witness'] += bool(proof)
                counts['drift'] += base != recorded
                counts['witness_change'] += bool(proof) and trial != base
                counts['witness_drift'] += bool(proof) and base != recorded
                if trial != base:
                    counts['changes'] += 1
                    changed.add(seed)
                    print('changed',seed,turn,event,round(chance,4),proof,trial['type'],base==recorded)
                replies[turn].append((row,base==recorded,trial!=base))

            rows = historical(game,check)
            for turn, checked in replies.items():
                window = [x for x in rows if x[0] == turn]
                if window[-1][2] != 'turnEnded':
                    continue
                for i,row in enumerate(window):
                    if not row[3] or row[6] or any(x[2]=='devCardBought' for x in window[i:]):
                        continue
                    counts['no_later_draw'] += 1
                    if max((x[3] for x in window[i:] if not x[6]),default=0.) >= .25:
                        counts['no_later_draw_25'] += 1
                        print('high odds without later draw',seed,turn,checked)
                    break
            yield seed, rows

    print('transfer',summary(records()))
    print('dry checks', dict(counts, changed_boards=len(changed)))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trade256', action='store_true', help='dry-check only the independent controls')
    if parser.parse_args().trade256:
        transfer()
    else:
        print('ranked', summary(live()))
        print('local', summary(panel()))
        recheck()
