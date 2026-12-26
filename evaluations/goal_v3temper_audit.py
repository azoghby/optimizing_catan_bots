"""Validate a completed population vs adaptive comparison and analyze its public bids."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from .goal_v3adapt import COUNTS, OUTCOMES, probabilities
from .goal_v3temper import discount
from .v3_market_report import read, measures
from .v3_panel import validate, first_difference


def price(move):
    return sum(move['offering'].values()), sum(move['requesting'].values())


def quotes(trace):
    """Map the local proposal order to exact confirmations, including counters."""
    orders = {}
    for step, (turn, who, move) in enumerate(trace):
        k = move['type']
        if k == 'proposeTrade':
            parent = move.get('counterTo')
            tid = len(orders) + 1
            orders[tid] = dict(tid=tid, turn=turn, step=step, actor=who, parent=parent,
                               price=price(move), move=move, answers={}, close=None)
            if parent is not None:
                orders[parent]['answers'].setdefault(who, (step, 'counter'))
        elif k in ('acceptTrade', 'rejectTrade'):
            order = orders[move['tradeId']]
            if order['parent'] is None:
                order['answers'].setdefault(who, (step, 'accept' if k == 'acceptTrade' else 'reject'))
        elif k == 'confirmTrade':
            order = orders[move['tradeId']]
            root = orders[order['parent']] if order['parent'] is not None else order
            if root['close'] or root['actor'] != who or root['turn'] != turn:
                raise ValueError('Unmatched confirmation')
            root['close'] = 'direct' if root is order else 'counter'
            root['supplier'] = move.get('partner') if root is order else order['actor']
    return [o for o in orders.values() if o['parent'] is None]


def material(trace):
    """Remove unexecuted negotiation. Normalize confirmations to payer and goods."""
    offers = {}
    for turn, who, m in trace:
        k = m['type']
        if k == 'proposeTrade':
            offers[len(offers) + 1] = who, m
        elif k == 'confirmTrade':
            sender, quote = offers[m['tradeId']]
            give, get = quote['offering'], quote['requesting']
            if sender != who:
                give, get = get, give
            yield turn, who, k, (m.get('partner') or sender, give, get)
        elif k not in ('cancelTrade', 'acceptTrade', 'rejectTrade'):
            yield turn, who, k, m


def effective(left, right, step, hero):
    for a, b in zip(material(left), material(right)):
        if a == b:
            continue
        if a[0] < left[step][0] or b[0] < right[step][0]:
            raise ValueError('Early material divergence')
        if a[2] == b[2] == 'confirmTrade':
            label = 'different_deal'
        elif 'confirmTrade' in (a[2], b[2]):
            label = 'one_deal'
        else:
            label = 'other_action'
        third_party = (a[1] != hero and b[1] != hero and
                       all(x[2] != 'confirmTrade' or x[3][0] != hero for x in (a, b)))
        return label, a[0] == b[0] == left[step][0], third_party
    if len(list(material(left))) != len(list(material(right))):
        return 'length', False, False
    return 'identical', False, False


def report_arm(game, step):
    hero = game['hero']
    rivals = sorted(set(game['market']) - {hero})
    orders = quotes(game['trace'])
    root, = [o for o in orders if o['step'] == step]
    if root['actor'] != hero:
        raise ValueError('First divergence is not a hero original')
    out = Counter()
    own = [o for o in orders if o['actor'] == hero]
    if (sum(bool(o['close']) for o in own) != game['market'][hero].get('own_turn', 0)
            or len(own) != game['market'][hero].get('offers', 0)):
        raise ValueError('Mismatch in own offers or executions')
    for prefix, selected in [('first', [root]), ('all', own),
                             ('premium', [o for o in own if o['price'] == (1, 2)]),
                             ('parity', [o for o in own if o['price'] == (1, 1)]),
                             ('rest_turn', [o for o in own if o['turn'] == root['turn']
                                             and o['step'] >= step])]:
        for o in selected:
            replies = {result for _, result in o['answers'].values()}
            out[prefix, 'n'] += 1
            out[prefix, 'accept'] += int('accept' in replies)
            out[prefix, 'counter'] += int('counter' in replies)
            out[prefix, 'direct'] += int(o['close'] == 'direct')
            out[prefix, 'indirect'] += int(o['close'] == 'counter')
    out['pre', 'turn'] = root['turn']
    out['pre', 'rival_bids'] = sum(o['actor'] != hero and o['step'] < step for o in orders)
    out['pre', 'rival_rate'] = out['pre', 'rival_bids'] / root['turn']
    out['pre', 'own_bids'] = sum(o['step'] < step for o in own)
    out['pre', 'earlier_same_turn'] = int(any(o['step'] < step and o['turn'] == root['turn'] for o in own))
    later = [o for o in own if o['turn'] == root['turn'] and o['step'] >= step]
    terms = lambda o: (tuple(sorted(o['move']['offering'].items())),
                       tuple(sorted(o['move']['requesting'].items())))
    seen = Counter()
    direct, tempered, earlier = Counter(), Counter(), Counter()
    pending = []
    for o in orders:
        t = o['price']
        if t not in COUNTS:
            continue
        for c, (answer_step, result) in o['answers'].items():
            pending.append((answer_step, c, t, result, o['actor'], o['turn']))
    pending.sort(reverse=True)
    attempts, closed, current = Counter(), Counter(), []
    for o in own:
        if current and current[0]['turn'] != o['turn']:
            for prior in current:
                for c, (_, result) in prior['answers'].items():
                    if result == 'counter':
                        attempts[c, prior['price']] += 1
                        closed[c, prior['price']] += int(prior.get('supplier') == c)
            current = []
        current.append(o)
        while pending and pending[-1][0] < o['step']:
            _, c, t, result, proposer, turn = pending.pop()
            key = c, t, result
            seen[key] += 1
            if proposer == hero:
                direct[key] += 1
                tempered[key] += 1
            else:
                group = (c, t, turn)
                earlier[group] += 1
                tempered[key] += 1 / earlier[group]
        if o == root:
            out['pre', 'no_positive'] = int(not any(seen[c, t, r] for c in rivals
                                                    for t in ((1, 2), (1, 1)) for r in ('accept', 'counter')))
            out['pre', 'premium_signals'] = sum(seen[c, (1, 2), r] for c in rivals
                                              for r in ('accept', 'counter'))
            out['pre', 'has_counter'] = int(any(seen[c, (1, 2), 'counter'] for c in rivals))
        t = o['price']
        if t not in COUNTS:
            continue
        discounted = discount(seen, attempts, closed)
        for c, (_, result) in o['answers'].items():
            for mode, weights in [('baseline',seen), ('discount',discounted)]:
                accept, counter, _ = probabilities(c, t, weights)
                score = accept + .25 * counter
                label = int(o.get('supplier') == c)
                out['close',mode] += (score - label)**2
                if mode == 'baseline':
                    out['close','fixed'] += (accept + .10*counter - label)**2
                    out['close','none'] += (accept - label)**2
            out['forecast', 'n'] += 1
            for name, counts in [('pool', Counter()), ('adaptive', seen), ('tempered', tempered), ('direct', direct)]:
                pred = probabilities(c, t, counts)
                out['forecast', name] += sum((p - int(a == result))**2 for p, a in zip(pred, OUTCOMES))
                out['accept', name] += (pred[0] - (result == 'accept'))**2
            out['forecast', result] += 1
    return root['price'], terms(root), set(map(terms, later)), out


def study(folder):
    cfg, report, rows = read(folder)
    names = cfg['policies']
    if names != ['v3adaptpop', 'v3adapt']:
        raise ValueError('Expected population versus adaptive')
    print('pairs, gains, losses', report['pairs'], report['gains'], report['losses'])
    observations = []
    for pair in rows:
        left, right = [pair['games'][n] for n in names]
        for g in (left, right):
            validate(g)
            measures(g)
        diff = first_difference(pair, names)
        if not diff:
            raise ValueError('No first change in this comparison')
        a, b = [report_arm(g, diff['step']) for g in (left, right)]
        old, new = a[-1], b[-1]
        if any(old[k] != new[k] for k in old if k[0] == 'pre'):
            raise ValueError('Different pre-bid history')
        out = Counter()
        out['n'] = 1
        out['control_wins'] = int(left['winner'] == left['hero'])
        out['adaptive_wins'] = int(right['winner'] == right['hero'])
        out['gain'] = int(left['winner'] != left['hero'] and right['winner'] == right['hero'])
        out['loss'] = int(right['winner'] != right['hero'] and left['winner'] == left['hero'])
        label, immediate, third = effective(left['trace'], right['trace'], diff['step'], left['hero'])
        out['third_party'] = int(third)
        out[label] += 1
        out['immediate'] = int(immediate)
        out['same_price'] = int(a[0] == b[0])
        out['both_premium'] = int(a[0] == b[0] == (1, 2))
        out['same_give'] = int(a[1][0] == b[1][0])
        out['same_ask'] = int(a[1][1] == b[1][1])
        out['both_tried'] = int(a[1] in b[2] and b[1] in a[2])
        out['same_menu'] = int(a[2] == b[2])
        out['busy_rivals'] = int(old['pre','rival_rate'] >= 2.)
        out['rival_majority'] = int(old['pre','rival_bids'] > old['pre','own_bids'])
        out['first_closure_same'] = int(sum(old['first', k] for k in ('direct','indirect')) ==
                                        sum(new['first', k] for k in ('direct','indirect')))
        out.update({k[1]: n for k,n in old.items() if k[0] == 'pre'})
        observations.append((pair['key'][2], out, old, new))
    for f in cfg['fields']:
        rows = [(s,a,b) for field,s,a,b in observations if field == f]
        print(f, sum((r[0] for r in rows), Counter()))
        for key in ('busy_rivals', 'same_menu', 'first_closure_same','immediate','different_deal','one_deal','third_party'):
            print('subgroup', key, [(sum(s['n'] for s,a,b in rows if s[key]==v),
                  sum(s['gain'] for s,a,b in rows if s[key]==v),
                  sum(s['loss'] for s,a,b in rows if s[key]==v)) for v in (0,1)])
        for idx in (1, 2):
            arm = sum((r[idx] for r in rows), Counter())
            print('totals', {prefix: tuple(arm[prefix,k] for k in ('n','accept','counter','direct','indirect'))
                             for prefix in ('first','rest_turn','all','parity','premium')})
            print('forecast', {k: round(arm['forecast',k]/arm['forecast','n'],6)
                                for k in ('accept','counter','reject','pool','adaptive','tempered','direct')})
            print('close proxy', {k: round(arm['close',k]/arm['forecast','n'],6)
                                   for k in ('baseline','discount','fixed','none')})
            print('accept Brier', {k: round(arm['accept',k]/arm['forecast','n'],6)
                                   for k in ('pool','adaptive','tempered','direct')})
    for key in ('no_positive','earlier_same_turn','has_counter','both_premium','same_menu','busy_rivals','rival_majority','first_closure_same'):
        for value in (0, 1):
            group = sum((s for field,s,_,_ in observations if s[key] == value), Counter())
            print(key,value,group['n'],group['gain'],group['loss'])


def prompts():
    from unittest.mock import patch
    from .goal_v3adapt import Candidate as Adaptive
    from .goal_v3temper import Candidate, Learned
    from . import goal_v3uniform_audit as frozen
    arms = dict(adaptive=Adaptive, fixed=Candidate, learned=Learned)
    with patch.object(frozen, 'ARMS', arms):
        rows = list(frozen.archived())
    baseline = [r['outputs']['adaptive'] for r in rows]
    for name in arms:
        xs = [r['outputs'][name] for r in rows]
        print(name, len(rows), 'changed terms', sum(x != y for x,y in zip(xs, baseline)),
              'price changes', sum(frozen.price(x) != frozen.price(y) for x,y in zip(xs, baseline)),
              'prices', Counter(map(frozen.price, xs)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', nargs='?', type=Path, default=Path('.local/v3/learning128'))
    parser.add_argument('--prompts', action='store_true')
    args = parser.parse_args()
    if args.prompts:
        prompts()
    else:
        study(args.folder)
