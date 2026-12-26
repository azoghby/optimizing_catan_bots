"""Historical price tolerance and extra-payment diagnostic. No continuations."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from .goal_v3adapt import COUNTS
from .hexbridge.replay import BUILD_COSTS
from .hexbridge.position import terms
from .goal_v3price import observe, holds, size, replacement


def events(trace):
    """Translate local actions to public transfers without simulating hidden outcomes."""
    proposals = {}
    kinds = {'proposeTrade': 'tradeProposed', 'rejectTrade': 'tradeRejected',
             'acceptTrade': 'tradeAccepted', 'tradeWithBank': 'bankTradeExecuted',
             'buildCity': 'cityBuilt', 'buildSettlement': 'settlementBuilt',
             'buildRoad': 'roadBuilt', 'buyDevCard': 'devCardBought',
             'playYearOfPlenty': 'yearOfPlentyPlayed', 'playMonopoly': 'monopolyPlayed',
             'stealFromPlayer': 'resourceStolen', 'discardResources': 'resourcesDiscarded',
             'endTurn': 'turnEnded'}
    for _, actor, move in trace:
        k = move['type']
        if k == 'confirmTrade':
            quote = proposals[move['tradeId']]
            yield dict(quote, type='tradeExecuted', partner=move.get('partner') or actor)
        elif k in kinds:
            e = dict(move, type=kinds[k], player=actor)
            if k == 'proposeTrade':
                e['tradeId'] = len(proposals) + 1
                proposals[e['tradeId']] = e
            yield e


@dataclass
class Probe:
    turn: int
    supplier: str
    price: tuple
    known: bool
    sweetened: bool
    answered: bool = False
    accepted: bool = False
    closed: bool = False


def scan(stream, seats, hero):
    """Forecast features at proposal time. Attach exact execution labels afterward."""
    floors = {c: Counter() for c in seats}
    orders, probes, losses = {}, {}, []
    attempts, history, turn = 0, set(), 1
    tried, points = set(), Counter({c: 2 for c in seats})
    for index,e in enumerate(stream):
        k, c, tid = e['type'], e.get('player'), e.get('tradeId')
        if k == 'turnEnded':
            turn += 1
            attempts = 0
            tried.clear()
            history.clear()
        elif k == 'tradeProposed':
            orders[tid] = e
            if e.get('counterTo') is not None:
                prior = probes.get((e['counterTo'], c))
                if prior:
                    prior.answered = True
            elif c == hero:
                attempts += 1
                offer = terms(e)
                sweeter = any(o[5:] == offer[5:] and sum(o[:5]) < sum(offer[:5]) and
                              all(x <= y for x,y in zip(o[:5],offer[:5])) for o in history)
                for seat in seats:
                    if seat != hero:
                        probes[tid,seat] = Probe(turn, seat, size(offer),
                                               holds(floors[seat], offer[5:]), sweeter)
                history.add(offer)
                tried.add(offer)
        elif k in ('tradeAccepted', 'tradeRejected'):
            probe = probes.get((tid,c))
            if probe and not probe.answered:
                probe.accepted = k == 'tradeAccepted'
                probe.answered = True
        elif k in ('bankTradeExecuted', 'tradeExecuted'):
            buyer = e.get('partner')
            if (tid,buyer) in probes:
                probes[tid,buyer].closed = True
            if hero in (c, buyer):
                offer = terms(e)
                if c != hero:
                    offer = offer[5:] + offer[:5]
                paid, got = size(offer)
                if paid > got:
                    if k == 'bankTradeExecuted':
                        origin = 'bank'
                    else:
                        origin = ('our_' if c == hero else 'their_') + (
                            'counter' if orders[tid].get('counterTo') is not None else 'original')
                    possible = [s for s in seats if s != hero and holds(floors[s], offer[5:])]
                    prior = {sum(o[:5]) for o in history if o[5:] == offer[5:] and
                             all(x <= y for x,y in zip(o[:5],offer[:5]))}
                    branch = replacement(offer) if origin == 'bank' else None
                    screen = (branch and branch not in tried and attempts < 12
                              and points[hero] < 6 and any(points[c] < 6 for c in possible))
                    losses.append(dict(screen=bool(screen),index=index,turn=turn, origin=origin, paid=paid, got=got,
                                       possible=possible, prior=prior, attempts=attempts,
                                       offer=offer, purchases=[]))
            history.clear()
        elif k in BUILD_COSTS or k in ('resourceStolen','yearOfPlentyPlayed','monopolyPlayed'):
            history.clear()
            if c == hero and k in BUILD_COSTS:
                for loss in reversed(losses):
                    if loss['turn'] != turn:
                        break
                    loss['purchases'].append(k)
        if k in ("settlementBuilt","cityBuilt"):
            points[c] += 1
        observe(floors,e,orders)
    return [p for p in probes.values() if p.answered], losses


def ranked_projects(doc, hero, losses):
    """Check city and draw materials from the hero's filtered prefix only."""
    from .v3_beliefs import visible
    from .goal_inference import _replay
    from .goal_v3price import CITY, DEVELOPMENT, SETTLEMENT
    from .v3_build_report import geography, routes
    from .hexbridge.position import xyz
    from bots.v23 import exchange

    logs = visible(doc, hero)
    edges, _, _ = geography({'tiles': [dict(t, hex=t['location']) for t in doc['board']['tiles']]})
    offsets = {c: 5*i for i,c in enumerate(doc['turnOrder'])}
    start = offsets[hero]
    for loss in losses:
        if not loss['screen']:
            continue
        prefix = logs[:loss['index']]
        weights = _replay(prefix, offsets, hero)
        hands = {w[start:start+5] for w in weights}
        if len(hands) != 1:
            raise ValueError('Unresolved observer hand')
        hand, = hands
        offer = loss['offer']
        after = exchange(hand, offer[:5], offer[5:])
        if min(after) < 0:
            raise ValueError('Impossible bank route')
        buildings = Counter(e['type'] for e in prefix if e.get('player') == hero)
        city = (buildings['setupSettlementPlaced'] + buildings['settlementBuilt']
                > buildings['cityBuilt'] and buildings['cityBuilt'] < 4)
        draws = sum(e['type'] == 'devCardBought' for e in prefix) < 25
        homes = {xyz(e['vertex']): e['player'] for e in prefix
                 if e['type'] in ('setupSettlementPlaced','settlementBuilt')}
        roads = {frozenset(map(xyz, e['edge'])): e['player'] for e in prefix
                 if e['type'] in ('setupRoadPlaced','roadBuilt','freeRoadPlaced')}
        places, _ = routes(hero, edges, homes, roads)
        settlements = buildings['setupSettlementPlaced'] + buildings['settlementBuilt'] - buildings['cityBuilt']
        for kind, cost, possible in (('city', CITY, city), ('draw', DEVELOPMENT, draws),
                                     ('settle', SETTLEMENT, places and settlements < 5)):
            if possible and all(h>=n for h,n in zip(after,cost)) and any(h<n for h,n in zip(hand,cost)):
                loss['materials'] = kind
                break


def collect(folder):
    from .v3_market_report import read, measures
    from .v3_panel import validate
    from .goal_v3reply_audit import groups
    cfg, _, rows = read(folder)
    if cfg['policies'] != ['v3adaptpop','v3adapt'] or len(rows) != 128:
        raise ValueError('Expected learning128')
    cohorts = defaultdict(list)
    for i,pair in enumerate(rows):
        for policy in cfg['policies']:
            game = pair['games'][policy]
            validate(game)
            measures(game)
            cohort = policy + ('_early' if i < 64 else '_late')
            logs = list(events(game['trace']))
            probes, losses = scan(logs, tuple(game['market']), game['hero'])
            if sum(p.closed for p in probes) != sum(
                    e['type'] == 'tradeExecuted' and e['player'] == game['hero']
                    and e.get('counterTo') is None for e in logs):
                raise ValueError('Direct execution mismatch')
            cohorts[cohort].append((probes,losses))
    for doc in groups()['diagnostic']:
        hero, = [p['color'] for p in doc['players'] if p['name'] == 'AuctionV22']
        data = scan(doc['events'], doc['turnOrder'], hero)
        ranked_projects(doc, hero, data[1])
        cohorts['ranked'].append(data)
    return cohorts


def payments(games):
    table, bank, domestic = Counter(), Counter(), Counter()
    for _, losses in games:
        for loss in losses:
            table[loss['origin'],loss['paid'],loss['got']] += 1
            if loss['paid'] - loss['got'] < 2:
                continue
            row = bank if loss['origin'] == 'bank' else domestic
            row['n'] += 1
            if 'materials' in loss:
                row[loss['materials']] += 1
            row['screen'] += int(loss['screen'])
            row['screen_buy'] += int(loss['screen'] and bool(loss['purchases']))
            row['no_buy'] += int(not loss['purchases'])
            row['known'] += int(bool(loss['possible']))
            row['prior_one'] += int(1 in loss['prior'])
            row['prior_two'] += int(2 in loss['prior'])
            row['cap'] += int(loss['attempts'] >= 12)
            row['available'] += int(bool(loss['possible']) and 2 not in loss['prior']
                                    and loss['attempts'] < 12)
    print('prices',table,'expensive bank',bank,'domestic',domestic)


def key(r):
    return r.price,r.known


def evaluate(fit, games):
    totals, wins, tables, scores = Counter(), Counter(), defaultdict(Counter), Counter()
    for rows,_ in fit:
        for r in rows:
            for k in (r.price,key(r)):
                totals[k] += 1
                wins[k] += int(r.closed)
    for rows,_ in games:
        seen, filled, pending = Counter(), Counter(), []
        for r in rows:
            if pending and pending[0].turn != r.turn:
                for prior_row in pending:
                    group = prior_row.supplier,key(prior_row)
                    seen[group] += 1
                    filled[group] += prior_row.closed
                pending = []
            pending.append(r)
            if r.price not in COUNTS:
                continue
            if r.price in ((1,1),(2,1),(1,2)):
                t = tables[r.price,r.known]
                t['n'] += 1
                t['accept'] += r.accepted
                t['closed'] += r.closed
                if r.sweetened:
                    t['sweetened'] += 1
                    t['sweet_closed'] += r.closed
            k = key(r)
            prior = (wins[r.price] + 1)/(totals[r.price]+2)
            conditional = (wins[k] + 16 * prior)/(totals[k]+16)
            seat = r.supplier,k
            adapted = (filled[seat]+16*conditional)/(seen[seat]+16)
            scores['n'] += 1
            for name,pred in [('price',prior),('support',conditional),('personal',adapted)]:
                scores[name] += (pred-r.closed)**2
    print('MSE',scores['n'],{k:scores[k]/scores['n'] for k in ('price','support','personal')})
    for k in sorted(tables):
        print(k, tables[k])


def bank_probes(count=200):
    """Can the incumbent actually confirm a hypothetical cheaper bank replacement?"""
    from catanatron import state_functions as sf
    from catanatron.models.enums import Action, ActionType as T
    from .goal_auctionv22 import Candidate as Frozen
    from .goal_opposition import history
    from .goal_v2margin import best_exchange
    from .goal_v3price import Candidate
    from .hexbridge.agent import Seat
    from .hexbridge.position import Geometry, color
    from .v2stress import BASE, ROOT, read_trace
    total = Counter()
    for i in range(count):
        board, frames, _ = read_trace(ROOT / f'{BASE+i}.jsonl.gz')
        geo, prefix = Geometry(board), []
        for frame in frames:
            prefix.extend(frame['delta'])
            decision = frame['results']['sites']['move']
            if decision['type'] != 'tradeWithBank' or sum(decision['offering'].values()) < 3:
                continue
            who = frame['hero']
            game, hero = geo.project(frame['state'], who, prefix), color(who)
            s = game.state
            seen = history(s, hero)
            total['bank'] += 1
            if len(seen) >= 12 or sf.get_actual_victory_points(s, hero) >= 6:
                continue
            total['cap_and_points'] += 1
            floors, quotes = defaultdict(Counter), {}
            for e in prefix:
                if e['type'] == 'tradeProposed':
                    quotes[e['tradeId']] = e
                observe(floors,e,quotes)
            offered = terms(decision)
            possible = [seat for seat in s.colors if seat != hero
                        and sf.get_visible_victory_points(s, seat) < 6
                        and holds(floors[seat.name.lower()], offered[5:])]
            if not possible:
                continue
            total['visible_supplier'] += 1
            observer = Seat(board, 'expert')
            observer.policy = Frozen
            base = observer.decide(frame['state'], who, prefix)
            observer.policy = Candidate
            trial = observer.decide(frame['state'], who, prefix)
            total['reproduced'] += int(base == decision)
            if trial != base:
                if trial['type'] != 'proposeTrade' or terms(trial) != replacement(offered):
                    raise ValueError('Unexpected proposal change')
                total['changed'] += 1
                total['changed', size(terms(trial))] += 1
            bot = Frozen(hero)
            bot.observe_openhex(game, prefix)
            for amount in (1,2):
                offer = tuple(amount if n else 0 for n in offered[:5])+offered[5:]
                if offer in seen:
                    continue
                total[amount,'untried'] += 1
                actions = [Action(hero,T.CONFIRM_TRADE,offer+(seat,)) for seat in possible]
                actions.append(Action(hero,T.CANCEL_TRADE,None))
                reply = best_exchange(game,hero,actions,bot._hand_memory,True)
                if reply and reply.action_type == T.CONFIRM_TRADE:
                    total[amount,'confirm'] += 1
    print(total)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prompts', action='store_true')
    if parser.parse_args().prompts:
        bank_probes()
        raise SystemExit
    archive = collect(Path('.local/v3/learning128'))
    for name in ('v3adaptpop','v3adapt'):
        print(name)
        payments(archive[name+'_early'] + archive[name+'_late'])
        evaluate(archive['v3adaptpop_early'],archive[name+'_late'])
    print('ranked')
    payments(archive['ranked'])
    evaluate(archive['v3adaptpop_early'],archive['ranked'])
