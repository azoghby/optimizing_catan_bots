"""First differing decisions on the completed screen and V3trade replication.

python -m evaluations.v3_trade_replication [--cases]
Read only finished ledgers. Each seed contributes one board to its own panel.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from . import v3_integrity as audit
from .goal_v3temper_audit import material
from .v3_build_report import COSTS
from .v3_market_interaction import classify

ARMS = ['auctionv22', 'v3trade']
KINDS = {'acceptTrade': 'accept', 'proposeTrade': 'counter', 'confirmTrade': 'confirm'}


def order(trace, step):
    """Identify the threatened partner and terms from our perspective."""
    _, hero, m = trace[step]
    previous = [row for row in trace[:step] if row[2]['type'] == 'proposeTrade']
    if m['type'] == 'proposeTrade':
        rival = previous[m['counterTo'] - 1][1]
        quote = m
    else:
        _, maker, quote = previous[m['tradeId'] - 1]
        rival = m.get('partner') or maker
        if maker != hero:
            return rival, quote['requesting'], quote['offering']
    return rival, quote['offering'], quote['requesting']


def window(game, step, actor, partner, wanted):
    """Through the actor's first turn end or game termination, after the prompt."""
    trace = game['trace']
    now = trace[step][0]
    end = now + (audit.COLORS.index(actor) - (now - 1)) % 4
    start = sum(1 for _ in material(trace[:step]))
    supply, buys, fees, domestic = Counter(), [], 0, False
    for turn, c, kind, move in list(material(trace))[start:]:
        if turn > end:
            break
        if kind == 'confirmTrade':
            seller, give, take = move
            if actor not in (c, seller):
                continue
            other, got = (seller, take) if actor == c else (c, give)
            if other == partner:
                domestic = True
            elif not buys:
                supply.update(got)
        elif c == actor and kind == 'tradeWithBank':
            fees += sum(move['offering'].values()) - sum(move['requesting'].values())
            if not buys:
                supply.update(move['requesting'])
        elif c == actor and kind in COSTS:
            buys.append(kind)
    return dict(observed=game['turns'] >= end, buys=buys, growth=bool(set(buys) & {'buildCity','buildSettlement'}),
                spent=bool(buys), matched=any(set(COSTS[k]) & wanted.keys() for k in buys),
                alternate=all(supply[k] >= n for k,n in wanted.items()), fees=fees, deal=domestic,
                won=actor == game['winner'], remaining=game['turns'] - now)


def case(pair):
    base, trial = [pair['games'][n] for n in ARMS]
    diff = audit.divergence(base, trial)
    seed, seat, field = pair['key']
    hero = base['hero']
    out = dict(seed=seed, seat=seat, field=field, kind='same', material=False,
               delta=int(trial['winner']==hero)-int(base['winner']==hero))
    if not diff:
        return out
    c = classify(base, trial, diff)
    step = diff['step']
    rival, give, take = order(base['trace'], step)
    kind = KINDS[c['kind']]
    if rival == hero or diff['trial']['type'] != ('cancelTrade' if kind=='confirm' else 'rejectTrade'):
        raise ValueError('Unrecognized trade intervention')
    out.update(kind=kind, turn=diff['turn'], material=c['material'], immediate=c['immediate'],
               give=give, take=take, premium=sum(take.values())>sum(give.values()))
    out['repeated'] = max(take.values()) >= 2
    out['road_pair'] = max(take.get('wood', 0), take.get('brick', 0)) >= 2
    for label, game in [('before',base), ('after',trial)]:
        out[label] = dict(hero=window(game, step, hero, rival, take),
                          rival=window(game, step, rival, hero, give),
                          fill=bool(c[label]['hero_root']), other=bool(c[label]['outside_root']))
    return out


def summarize(rows):
    changed = [r for r in rows if r['kind'] != 'same']
    out = dict(n=len(rows), changed=len(changed), material=sum(r['material'] for r in rows),
               gains=sum(r['delta']==1 for r in rows), losses=sum(r['delta']==-1 for r in rows),
               premium=sum(r['premium'] for r in changed),
               repeated=sum(r['repeated'] for r in changed),
               road_pair=sum(r['road_pair'] for r in changed))
    for arm in ('before','after'):
        out[arm] = dict(fill=sum(r[arm]['fill'] for r in changed),other=sum(r[arm]['other'] for r in changed))
        for who in ('hero','rival'):
            out[arm][who] = {k:sum(r[arm][who][k] for r in changed)
                             for k in ('observed','spent','growth','matched','alternate','fees','deal','won')}
    for who in ('hero','rival'):
        out[who+'_same_buys'] = sum(r['before'][who]['buys'] == r['after'][who]['buys']
                                    for r in changed)
        for k in ('spent','growth'):
            out[who+'_'+k] = dict(Counter('both' if a and b else 'before' if a else 'after' if b else 'neither'
                for a,b in [(r['before'][who][k], r['after'][who][k]) for r in changed]))
    return out


def analyze(folder, cases=False):
    folder = Path(folder)
    audit.audit(folder)
    cfg, report, pairs = audit.read(folder)
    if cfg['policies'] != ARMS or cfg.get('cached') is not True:
        raise ValueError('Expected cached Trade versus V2.2')
    rows = [case(p) for p in pairs]
    out = dict(manifest=cfg, all=summarize(rows))
    for k in ('gains','losses'):
        if out['all'][k] != report[k]:
            raise ValueError('Flips do not reproduce')
    for k in ('kind','field','delta'):
        out[k] = {v:summarize([r for r in rows if r[k]==v]) for v in sorted({r[k] for r in rows})}
    for k in ('premium','repeated','road_pair'):
        out[k] = summarize([r for r in rows if r.get(k)])
    if cases:
        out['cases'] = rows
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', action='store_true')
    args = parser.parse_args()
    print(json.dumps({folder:analyze(folder,args.cases)
                      for folder in ('.local/v3/panel1/v3trade', '.local/v3/trade256')}))
