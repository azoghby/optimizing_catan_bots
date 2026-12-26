"""Read only the completed V2.2 replay ledger. No simulations or network calls.

    python -m evaluations.v3_ranked_supply
    python -m evaluations.v3_ranked_supply --rows

Late means the partner shows at least six points at the response or execution.
Only public event types, actors, offers and execution terms are used. No resource
or dev identities from private events are required. Units and censoring are
documented in docs/V3_RANKED_SUPPLY.md.
"""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

BUYS = ('settlementBuilt', 'cityBuilt', 'roadBuilt', 'devCardBought')
COSTS = dict(settlementBuilt={'wood','brick','wheat','sheep'}, cityBuilt={'wheat','ore'},
             roadBuilt={'wood','brick'}, devCardBought={'sheep','ore','wheat'})
AWARDS = ('largestArmyAwarded', 'longestRoadAwarded')
WATCH = {(3, 217), (6, 664), (8, 156)}


def received(event, rival):
    """Executed counters are oriented from the maker, who may be off turn."""
    if event['player'] == rival:
        return event['partner'], event['requesting']
    if event['partner'] == rival:
        return event['player'], event['offering']
    return None, {}


def follow(events, rival, hero, wanted, root, quotes, winner):
    """Imports after the index and before the rival's first paid project."""
    buys, bank, supply, deals = [], [], Counter(), set()
    for e in events:
        k = e['type']
        if k in BUYS and e['player'] == rival:
            buys.append(k)
        if buys:
            continue
        if k == 'tradeExecuted':
            seller, cards = received(e, rival)
            if seller is None:
                continue
            q = quotes[e['tradeId']]
            source = 'hero' if seller == hero else 'other'
            if q.get('counterTo', q['tradeId']) == root:
                deals.add(source + '_root')
            if any(cards.get(r, 0) for r in wanted):
                deals.add(source)
                if seller != hero:
                    supply.update(cards)
        elif k == 'bankTradeExecuted' and e['player'] == rival:
            rate = sum(e['offering'].values())
            if rate not in (2, 3, 4) or sum(e['requesting'].values()) != 1:
                raise ValueError('Unrecognized maritime rate')
            card = next(iter(e['requesting']))
            bank.append([rate, card])
            if card in wanted:
                supply.update(e['requesting'])
                deals.add('port' if rate < 4 else 'bank')
    return dict(first=buys[0] if buys else None, purchases=buys, imports=bank,
                matching=bool(buys and COSTS[buys[0]].intersection(wanted)),
                any_port=any(rate < 4 for rate, card in bank),
                other='other' in deals, hero='hero' in deals,
                other_root='other_root' in deals, hero_root='hero_root' in deals,
                port='port' in deals, bank='bank' in deals,
                full=all(supply[r] >= n for r, n in wanted.items()), winner=winner == rival,
                building=any(k in buys for k in BUYS[:2]), draw=BUYS[3] in buys)


def analyze(events, order, hero, index):
    if len(set(order)) != 4 or hero not in order or events[-1]['type'] != 'gameWon':
        raise ValueError('Expected a completed four-player game')
    winner = events[-1]['player']
    if winner not in order:
        raise ValueError('Unknown winner')
    ends = [j for j,e in enumerate(events) if e['type'] in ('turnEnded','gameWon')]
    quotes = {e['tradeId']: e for e in events if e['type'] == 'tradeProposed'}
    executed = {e['tradeId']: e for e in events if e['type'] == 'tradeExecuted'}
    points, holders, seen, replied = Counter(), {}, set(), set()
    rows = []
    turn = 0
    for j, e in enumerate(events):
        k, actor = e['type'], e.get('player')
        active = order[turn % 4]
        if k == 'turnEnded':
            if actor != active or e['turnNumber'] != turn + 1:
                raise ValueError('Broken turn sequence')
            turn += 1
            continue
        elif k in ('setupSettlementPlaced','settlementBuilt','cityBuilt'):
            points[actor] += 1
            continue
        elif k in AWARDS:
            holders[k] = actor
            continue
        elif k == 'tradeExecuted' and hero in (actor, e['partner']):
            rival = e['partner'] if actor == hero else actor
            _, wanted = received(e, rival)
            side = 'outgoing' if active == hero else 'incoming_fill'
            if active not in (hero, rival):
                raise ValueError('Trade between inactive seats')
            tid = e['tradeId']
            root = quotes[tid].get('counterTo', tid)
            reply = 'executed'
        elif actor == hero and active != hero and (k in ('tradeRejected','tradeAccepted')
                                                  or (k == 'tradeProposed' and 'counterTo' in e)):
            tid = e.get('counterTo', e['tradeId'])
            q = quotes[tid]
            if 'counterTo' in q or tid in replied:
                continue
            replied.add(tid)
            if q['player'] != active:
                raise ValueError('Unrecognized active bidder')
            rival, wanted, root, side = active, q['requesting'], tid, 'reply'
            reply = dict(tradeRejected='reject', tradeAccepted='accept', tradeProposed='counter')[k]
        else:
            continue
        visible = points[rival] + 2 * list(holders.values()).count(rival)
        if visible < 6 and side == 'reply':
            continue
        horizon = turn + (order.index(rival) - turn) % 4
        observed = horizon < len(ends)
        key = (side, turn, rival)
        row = dict(game=index, turn=turn+1, rival=rival, points=visible, tid=tid,
                   wanted=wanted, side=side, reply=reply, observed=observed,
                   primary=key not in seen, direct=tid in executed and hero in
                   (executed[tid]['player'], executed[tid]['partner']))
        if visible >= 6:
            seen.add(key)
        if observed:
            row.update(follow(events[j+1:ends[horizon]+1], rival, hero, wanted, root, quotes, winner))
        rows.append(row)
    return rows


def load(cache):
    rows = []
    with Path('docs/auction_v22_ranked.csv').open() as f:
        ledger = list(csv.DictReader(f))
    if len(ledger) != 20 or len({r['game'] for r in ledger}) != 20:
        raise ValueError('Expected the first 20 distinct games')
    for i, row in enumerate(ledger, 1):
        doc = json.loads((cache/(row['game']+'.json')).read_text())
        if doc['gameId'] != row['game'] or doc['status'] != 'completed':
            raise ValueError('Mismatched replay')
        seats = {p['color']:p['name'] for p in doc['players']}
        hero, = [c for c, name in seats.items() if name == 'AuctionV22']
        game = analyze(doc['events'], doc['turnOrder'], hero, i)
        if (sum(r['side'] != 'reply' for r in game) != int(row['trades'])
                or seats[doc['events'][-1]['player']] != row['winner']):
            raise ValueError('Replayed ledger mismatch')
        rows.extend(game)
    return rows


def summarize(rows):
    out = {}
    for group in ('reject','accept','counter','outgoing','incoming_fill'):
        candidates = [r for r in rows if r['points'] >= 6 and
                      (r['reply'] if r['side']=='reply' else r['side']) == group]
        subset = [r for r in candidates if r['primary'] and r['observed']]
        keys = ('direct','hero','other','hero_root','other_root','port','bank','full',
                'building','draw','winner','matching','any_port')
        out[group] = dict(all_late=len(candidates), n=len(subset),
                          censored=sum(r['primary'] and not r['observed'] for r in candidates),
                          games=len({r['game'] for r in subset}),
                          first=dict(Counter(r['first'] or 'none' for r in subset)),
                          **{k:sum(r[k] for r in subset) for k in keys})
    rejected = [r for r in rows if r['primary'] and r['reply'] == 'reject']
    out['after_rejection'] = {}
    for full in (True, False):
        sample = [r for r in rejected if r['full'] == full]
        out['after_rejection']['full' if full else 'incomplete'] = dict(
            n=len(sample), purchase=sum(bool(r['first']) for r in sample),
            **{k: sum(r[k] for r in sample)
               for k in ('matching','other','port','bank','building','draw','winner')})
    out['diagnostics'] = [r for r in rows if r['side'] == 'outgoing'
                          and (r['game'], r['tid']) in WATCH]
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=Path('.local/ladder/live22/replays'))
    parser.add_argument('--rows', action='store_true')
    args = parser.parse_args()
    data = load(args.cache)
    print(json.dumps(data if args.rows else summarize(data), indent=2))
