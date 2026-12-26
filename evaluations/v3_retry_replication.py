"""Read two finished shared controls and compare the selective retry hook.

PYTHONHASHSEED=0 python -m evaluations.v3_retry_replication

Orders and purchases are evaluated per hero. Opening is table turns 1..24.
First-change windows include the action and the rest of the same turn.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

from .goal_v3temper_audit import material, quotes, price
from .v3_changes import PURCHASES
from .v3_contrast import compare, audit, panel
from .v3_market_interaction import retry_steps

TRIALS = (('panel1','auctionv22','v3market'), ('panel2','v3builder','v3select'))


def flow(trace, hero, start=0, through=None):
    """Count signed domestic transfers. Include counters with the correct payer."""
    out = Counter()
    orders, offers, spent = {}, set(), set()
    for i,(turn,actor,m) in enumerate(trace):
        if through is not None and turn > through:
            break
        k = m['type']
        if k == 'proposeTrade':
            orders[len(orders)+1] = actor,m
        if i < start:
            continue
        if k == 'confirmTrade':
            maker,quote = orders[m['tradeId']]
            partner = m.get('partner') or maker
            if hero not in (actor,partner):
                continue
            paid,got = price(quote)
            net = (got-paid) if hero == maker else (paid-got)
            out['net'] += net
            out['deals'] += 1
            if hero == actor:
                out['active'] += 1
                out['favorable'] += net > 0
                out['costly'] += net < 0
                out['active_net'] += net
        if actor != hero:
            continue
        if k in PURCHASES:
            spent.add(turn)
            out['purchases'] += 1
            out['growth'] += k in ('buildSettlement','buildCity')
        elif k == 'proposeTrade' and m.get('counterTo') is None:
            offers.add(turn)
            out['offers'] += 1
        elif k == 'tradeWithBank':
            paid,got = price(m)
            out['fees'] += paid-got
    out['stalled'] = len(offers-spent)
    out['spent_turns'] = len(spent)
    return out


def describe(game, diff):
    hero,trace = game['hero'],game['trace']
    all_moves = flow(trace, hero)
    if all_moves['net'] != game['market'][hero].get('net_cards',0):
        raise ValueError('Net card mismatch')
    bad = set(retry_steps(trace,hero,set(game['market'])-{hero}))
    for q in quotes(trace):
        if q['step'] in bad:
            all_moves['retry'] += 1
            all_moves['retry_direct'] += q['close']=='direct'
            all_moves['retry_counter'] += q['close']=='counter'
    all_moves['turns'] = (game['turns']+3-game['seat'])//4
    opening = flow(trace,hero,through=24)
    opening['censored'] = game['turns'] < 24
    out = dict(all=all_moves, opening=opening)
    if diff:
        step = diff['step']
        tail = flow(trace,hero,step,diff['turn'])
        tail['first_fill'] = any(q['step']==step and q['close'] for q in quotes(trace))
        out['tail'] = tail
    return out


def summarize(rows, window):
    rows = [r for r in rows if window in r['old']]
    if not rows:
        return {}
    totals = {}
    keys = ('offers','active','favorable','active_net','net','fees','growth','spent_turns','stalled')
    cells = defaultdict(list)
    for arm in ('old','new'):
        totals[arm] = dict(sum_counts(r[arm][window] for r in rows))
    for r in rows:
        a,b = r['old'][window],r['new'][window]
        def v(x):
            return np.array([x[k] for k in keys]) / (x['turns'] if window=='all' else 1)
        cells[r['key'][1:]].append(v(b)-v(a))
    rng = np.random.default_rng(517)
    boot = np.zeros((5000,len(keys)))
    for cell in cells.values():
        n = len(cell)
        boot += rng.multinomial(n,[1/n]*n,size=len(boot)) @ cell / len(rows)
    est = np.vstack([np.mean(np.vstack(list(cells.values())),axis=0),
                     np.percentile(boot,[2.5,97.5],axis=0)]).T.round(5)
    return dict(n=len(rows), totals=totals, change=dict(zip(keys,est.tolist())))


def sum_counts(data):
    result = Counter()
    for x in data:
        result.update(x)
    return result


def first_effect(a,b,turn):
    """Identify the first executed divergence after normalizing negotiation IDs."""
    left, right = list(material(a)), list(material(b))
    for x,y in zip(left,right):
        if x != y:
            return 'same_turn' if x[0] == y[0] == turn else 'later'
    if len(left) != len(right):
        raise ValueError('Unexplained extra material actions')
    return 'none'


def analyze(folder, first, second):
    root = Path('.local/v3')/folder
    result = compare(root, first, second)
    cfg = result['manifest']
    keys = panel.grid(cfg['start'],cfg['count'],cfg['fields'])
    rows = []
    for key in keys:
        a,b = [json.loads((root/'games'/f'{key[0]}-{name}.json').read_text())
               for name in (first,second)]
        diff = audit.divergence(a,b)
        kind = 'same'
        if diff:
            move = diff['trial']
            if diff['rival_first'] or diff['control']['type'] != 'proposeTrade' or price(diff['control']) != (1,2):
                raise ValueError('Unexpected original')
            kind = str(price(move)) if move['type']=='proposeTrade' else move['type']
        when = first_effect(a['trace'],b['trace'],diff['turn']) if diff else 'none'
        rows.append(dict(key=key, when=when, kind=kind, old=describe(a,diff), new=describe(b,diff),
                         delta=int(b['hero']==b['winner'])-int(a['hero']==a['winner']),
                         early=bool(diff and diff['turn']<=24),
                         material=when!='none'))
    if (sum(r['material'] for r in rows)!=result['material_changes']
            or sum(r['delta']>0 for r in rows)!=result['gains']
            or sum(r['delta']<0 for r in rows)!=result['losses']):
        raise ValueError('Pair summary changed')
    changes = {}
    for label in sorted({r['kind'] for r in rows}):
        group = [r for r in rows if r['kind']==label]
        changes[label] = dict(n=len(group), early=sum(r['early'] for r in group),
            gains=sum(r['delta']>0 for r in group), losses=sum(r['delta']<0 for r in group),
            material=sum(r['material'] for r in group), tail=summarize(group,'tail').get('totals'))
    timing = {}
    for when in ('same_turn','later','none'):
        group = [r for r in rows if r['when']==when and r['kind']!='same']
        timing[when] = dict(n=len(group),gains=sum(r['delta']>0 for r in group),
                            losses=sum(r['delta']<0 for r in group))
    return dict(outcome=result, changes=changes, timing=timing, **{w:summarize(rows,w) for w in ('all','opening','tail')})


if __name__ == '__main__':
    print(json.dumps({p:analyze(p,a,b) for p,a,b in TRIALS},indent=2))
