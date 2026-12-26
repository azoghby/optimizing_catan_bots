"""Read the three completed market experiments sharing panel1's frozen control.

python -m evaluations.v3_market_interaction [.local/v3/panel1]
"""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

from .goal_v3retry import dominated
from .goal_v3temper_audit import effective, quotes
from .hexbridge.position import terms
from .v3_changes import PURCHASES, read

ARMS = ('v3market', 'v3adaptpop', 'v3trade')


def retry_steps(trace, hero, rivals):
    """Require all explicit refusals before a worse follow-up, with no stock news."""
    pending, failed, tid = {}, [], 0
    for i, (_, actor, move) in enumerate(trace):
        kind = move['type']
        if kind == 'proposeTrade':
            tid += 1
            if move.get('counterTo') is None and actor == hero:
                pending[tid] = (terms(move), set())
                if any(dominated(terms(move), earlier) for earlier in failed):
                    yield i
            else:
                failed.clear()
                pending.clear()
        elif kind == 'rejectTrade':
            if move['tradeId'] in pending:
                price, replies = pending[move['tradeId']]
                replies.add(actor)
                if replies == rivals:
                    failed.append(price)
                    del pending[move['tradeId']]
        elif kind == 'cancelTrade':
            pending.pop(move['tradeId'], None)
        else:
            failed.clear()
            pending.clear()


def ledger(game):
    hero, trace = game['hero'], game['trace']
    roots = quotes(trace)
    retries = set(retry_steps(trace, hero, set(game['market']) - {hero}))
    out = Counter()
    for r in roots:
        if r['actor'] == hero:
            out['offers'] += 1
            out['own_deals'] += int(bool(r['close']))
            out['refused'] += int(len(r['answers']) == 3 and
                                  all(a == 'reject' for _,a in r['answers'].values()))
            if r['step'] in retries:
                out['retry'] += 1
                out['retry_fills'] += int(bool(r['close']))
                out['retry_direct'] += int(r['close'] == 'direct')
        elif r['answers'].get(hero, (None,None))[1] == 'reject':
            out['declined'] += 1
            if r['close'] and r['supplier'] != hero:
                out['third_fill'] += 1
                out['third_direct'] += int(r['close'] == 'direct')
    moves = {}
    for turn, c, m in trace:
        k = m['type']
        if k == 'proposeTrade':
            moves[len(moves) + 1] = (c,m)
        elif k == 'confirmTrade':
            sender, quote = moves[m['tradeId']]
            partner = m.get('partner') or sender
            net = sum(quote['requesting'].values()) - sum(quote['offering'].values())
            if sender != c:
                net *= -1
            if hero == c:
                out['active_net'] += net
            elif hero == partner:
                out['passive_net'] -= net
            else:
                out['rival_deals'] += 1
        elif c == hero and k == 'tradeWithBank':
            out['fees'] += sum(m['offering'].values()) - sum(m['requesting'].values())
    m = Counter(game['market'][hero])
    out['net'] = out['active_net'] + out['passive_net']
    if (out['offers'] != m['offers'] or out['net'] != m['net_cards']
            or out['own_deals'] != m['own_turn']):
        raise ValueError('Trace and domestic market ledger disagree')
    out['deals'] = m['own_turn'] + m['other_turn']
    out['wins'] = int(hero == game['winner'])
    out['turns'] = game['turns']
    out['own_turns'] = (game['turns'] + 3 - game['seat']) // 4
    return out


def aftermath(trace, step, hero, active, root_id, winner=None):
    """At the common prompt, trace the active seat's later receipts and purchases."""
    quotes_by_id = {}
    result = Counter(active_won=int(active == winner))
    focal_turn = trace[step][0]
    for i, (turn, c, move) in enumerate(trace):
        if turn > focal_turn:
            break
        kind = move['type']
        if kind == 'proposeTrade':
            quotes_by_id[len(quotes_by_id)+1] = c, move
        if i < step or c != active:
            continue
        if kind == 'confirmTrade':
            sender, deal = quotes_by_id[move['tradeId']]
            partner = move.get('partner') or sender
            root = deal.get('counterTo') or move['tradeId']
            side = 'hero' if hero in (c,partner) else 'outside'
            result[side] = 1
            if root == root_id:
                result[side+'_root'] = 1
                if side == 'outside':
                    result['other_seller_won'] = int(partner == winner)
                result[side+'_original'] = int(deal.get('counterTo') is None)
                net = sum(deal['requesting'].values()) - sum(deal['offering'].values())
                result['active_root_net'] = net if sender == c else -net
        elif kind in PURCHASES:
            result['purchase'] = 1
            result['growth'] |= int(kind in ('buildSettlement','buildCity'))
            result['after_outside'] |= result['outside']
    return result


def classify(base, trial, diff):
    if not diff:
        return dict(kind='same', material=False, active=None)
    step, hero = diff['step'], base['hero']
    if diff['rival_first']:
        raise ValueError('Expected a hero-first intervention')
    left, right = base['trace'], trial['trace']
    label, immediate, third = effective(left,right,step,hero)
    out = dict(kind=diff['control']['type'], material=label != 'identical',
               immediate=immediate, third=third, step=step, active=None)
    if diff['trial']['type'] in ('rejectTrade','cancelTrade'):
        move = diff['control']
        tid = move.get('counterTo') or move['tradeId']
        proposals = [item for item in left[:step] if item[2]['type'] == 'proposeTrade']
        parent = proposals[tid-1][2].get('counterTo') or tid
        active = proposals[parent-1][1]
        out['active'] = 'us' if active == hero else 'rival'
        out['before'], out['after'] = [aftermath(g['trace'],step,hero,active,parent,g['winner'])
                                       for g in (base,trial)]
    else:
        for arm, trace in (('before', left), ('after', right)):
            later = [o for o in quotes(trace) if o['actor'] == hero
                     and o['step'] >= step and o['turn'] == diff['turn']]
            r = later[0] if later and later[0]['step'] == step else None
            out[arm] = Counter(first_filled=int(bool(r and r['close'])),
                               first_direct=int(bool(r and r['close'] == 'direct')),
                               rest_fills=sum(bool(o['close']) for o in later),
                               rest_offers=len(later))
    return out


def load(panel):
    identity, cached, result = None, {}, {}
    for name in ARMS:
        cfg, rows, changes = read(panel / name)
        if cfg['policies'] != ['auctionv22', name]:
            raise ValueError('Unexpected policy pair')
        meta = {k:v for k,v in cfg.items() if k != 'policies'}
        if identity is None:
            identity = meta
        if identity != meta:
            raise ValueError('Mismatched trial lineage or grid')
        records = {}
        for pair in rows:
            seed, seat, field = pair['key']
            base = pair['games']['auctionv22']
            trial = pair['games'][name]
            if name == ARMS[0]:
                cached[seed] = (base['actions_sha256'], base['winner'], base['board_id'], ledger(base))
            digest, winner, board, control = cached[seed]
            if (base['actions_sha256'],base['winner'],base['board_id']) != (digest,winner,board):
                raise ValueError('Different paired control')
            variant = ledger(trial)
            r = classify(base, trial, changes.get(str(seed)))
            r.update(control=control, variant=variant, field=field, seat=seat,
                     delta=variant['wins'] - control['wins'])
            records[seed] = r
        result[name] = records
        del rows
    return result


def pooled(rows, arm):
    totals = Counter()
    for r in rows:
        totals.update(r[arm])
    return totals


def summary(rows):
    return (len(rows), sum(r['kind'] != 'same' for r in rows), sum(r['material'] for r in rows),
            sum(r['delta'] > 0 for r in rows), sum(r['delta'] < 0 for r in rows))


def paired(rows):
    def rates(x):
        return (x['offers']/x['own_turns'], x['own_deals']/x['own_turns'],
                x['net']/x['own_turns'], x['fees']/x['own_turns'],
                x['rival_deals']/x['turns'], x['third_fill']/x['turns'])
    groups = defaultdict(list)
    for r in rows:
        groups[r['field'],r['seat']].append(np.subtract(rates(r['variant']), rates(r['control'])))
    rng = np.random.default_rng(517)
    boot = np.zeros((5000,6))
    for cell in groups.values():
        n = len(cell)
        boot += rng.multinomial(n,[1/n]*n,size=len(boot)) @ cell / len(rows)
    return np.column_stack((np.mean(np.vstack(list(groups.values())),axis=0),
                            np.percentile(boot,[2.5,97.5],axis=0).T)).round(5)


def report(panel):
    data = load(panel)
    for name, by_seed in data.items():
        all_rows = list(by_seed.values())
        print(name, 'totals', summary(all_rows))
        for arm in ('control','variant'):
            print(arm, pooled(all_rows,arm))
        print('paired', paired(all_rows))
        print('wins by arm',[(f, sum(r['control']['wins'] for r in all_rows if r['field']==f),
                             sum(r['variant']['wins'] for r in all_rows if r['field']==f))
                            for f in sorted({r['field'] for r in all_rows})])
        for field in sorted(set(r['field'] for r in all_rows)):
            rows = [r for r in all_rows if r['field'] == field]
            print(field, summary(rows), 'net/deals/fees/retry/third',
                  [tuple(pooled(rows,a)[k] for k in ('net','deals','fees','retry','third_fill'))
                   for a in ('control','variant')])
        for kind in sorted({r['kind'] for r in all_rows} - {'same'}):
            rows = [r for r in all_rows if r['kind']==kind]
            print(kind, summary(rows), pooled(rows,'before'), pooled(rows,'after'))
            if rows[0]['active']:
                filled = [r for r in rows if r['before']['hero_root']]
                print('hero originally selected',summary(filled),pooled(filled,'before'),pooled(filled,'after'))
        decisions = [r for r in all_rows if r['active'] == 'rival']
        if decisions:
            print('all incoming first changes', summary(decisions), pooled(decisions,'before'), pooled(decisions,'after'))
            for k in ('purchase','growth','outside_root','active_won'):
                print(k,Counter((r['before'][k],r['after'][k]) for r in decisions))
    for a,b in combinations(data,2):
        print(a,b)
        for field in ('material','delta'):
            left, right = ({s for s,r in data[arm].items() if r[field]} for arm in (a,b))
            print(field, len(left&right),len(left-right),len(right-left),
                  Counter((data[a][s]['delta'], data[b][s]['delta']) for s in left&right))
        print('raw first change',Counter('same' if x == y else 'left' if x < y else 'right'
            for s in data[a] if (x:=data[a][s].get('step')) is not None
            and (y:=data[b][s].get('step')) is not None))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel', type=Path, nargs='?', default=Path('.local/v3/panel1'))
    report(parser.parse_args().panel)
