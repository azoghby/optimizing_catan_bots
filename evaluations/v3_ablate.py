"""Score fixed public choices on completed action8 or ordered8. No new continuations.

    PYTHONHASHSEED=0 python -m evaluations.v3_ablate

Apply every rule before loading labels. A root contributes one paired mean.
Only observer-filtered data enters the chooser. See docs/V3_ABLATE.md.
"""
import json
from pathlib import Path

import numpy as np

from .v3_branch import estimate
from .v3_loop import digest
from .v3_restore import Archive, _choose
from .v3_trade_cases import PANEL, terms

CACHE = Path('.local/v3/action8')
BASE, TRADE = 'auctionv22', 'v3trade'
RULES = (BASE, TRADE, 'v3accept', 'v3access')


def decide(root):
    channel, _, _, give, take = terms(root)
    choices = {BASE:0, TRADE:1}
    for name in RULES[2:]:
        chosen = _choose(name, True, root.board, root.view, root.hero, root.events)
        if chosen not in root.moves:
            raise ValueError('No cached continuation for action')
        choices[name] = root.moves.index(chosen)
    if choices['v3accept'] != int(channel == 'off accept'):
        raise ValueError('Incoming-only check did not reproduce')
    return dict(channel=channel.split()[-1] if channel.startswith('off ') else 'confirm',
                premium=sum(take)>sum(give), choices=choices)


def read(path):
    return json.loads(path.read_text())


def labels(folder, lineage, seed0, moves=None):
    """Verify archived outcomes directly without importing a game runner."""
    if read(folder/'root.json') != lineage:
        raise ValueError('Wrong public root')
    pairs = []
    for i in range(8):
        row = read(folder/f'{i}.json')
        x, y = row['results']
        # action8 stores seed and world index per pair, in root.moves order.
        # The older runner did not store per-arm move or history hashes.
        if (row['root'] != digest(lineage) or row['seed'] != seed0+i or row['world'] != i
                or set(x) != set(y) or (moves is None and ('world' in x or 'move' in x))
                or (moves is not None and (x.get('world')!=y.get('world') or not x.get('world')
                    or [x.get('move'),y.get('move')]!=moves))):
            raise ValueError('Unmatched future')
        for r in (x,y):
            if (r['winner'] not in ('red','blue','white','orange')
                    or r['won'] != int(r['winner'] == lineage['hero'])
                    or r['turns'] < lineage['turn'] or r['actions'] < 1):
                raise ValueError('Incorrect continuation label')
        pairs.append([x['won'],y['won']])
    return dict(lineage, results=pairs)


def verified(ordered=False):
    cache=CACHE.with_name('ordered8') if ordered else CACHE
    runtime=('f63363a51dc47424d4f203893fde75ef2292ea75764e36ec14d111b48963f1c3' if ordered else
             'c7058fd0fa8424507ffab9310f62135b7aa709406d1874c330a96ba557d6aa88')
    base=130300000 if ordered else 130200000
    if (cache/'SOURCE_DRIFT').exists() or not all(
            (cache/f).is_file() for f in ('manifest.json','report.json','labels.json')):
        raise ValueError('Require completed branch')
    manifest = read(cache/'manifest.json')
    archive = Archive(PANEL)
    # The archived runtime predates the new ablations. Require original root
    # hashes, reconstructed choices and frozen panel identity instead.
    lineage = dict(archive.lineage, policies=[BASE,TRADE], runtime=runtime)
    if (tuple(archive.lineage['policies']) != (BASE,TRADE) or not lineage['cached']
            or len(archive.steps) != 65 or manifest != dict(lineage=lineage, roots=65,
            worlds=8, seed_base=base, continuation=BASE)):
        raise ValueError('Unexpected branch source')
    frozen = []
    for seed, step in sorted(archive.steps.items()):
        root = archive.decision(seed,step)
        key = archive._pairs[seed]['key']
        identity = dict(board=seed, step=step, key=key, hero=root.hero, turn=root.view['turnNumber'],
                        source=digest([root.board,root.view,root.events,root.moves]),
                        original=root.moves[0]['type'], alternative=root.moves[1]['type'])
        frozen.append((decide(root), identity, manifest['seed_base'] + root.index*100,
                       [digest(move) for move in root.moves] if ordered else None))
    rows = [labels(cache/str(r['board']),r,seed,moves) for _,r,seed,moves in frozen]
    report = {k:estimate([r for r in rows if r['original']==k]) for k in {r['original'] for r in rows}}
    if (read(cache/'labels.json') != rows or read(cache/'report.json') != dict(report,all=estimate(rows))
            or (cache/'SOURCE_DRIFT').exists()):
        raise ValueError('Cannot reproduce branch labels')
    return [dict(f, results=r['results']) for (f,*_), r in zip(frozen,rows,strict=True)]


def effect(rows, rule):
    if not rows:
        return None
    y = np.array([r['results'] for r in rows])
    if y.shape != (len(rows),8,2) or not np.isin(y,[0,1]).all():
        raise ValueError('Expected eight paired futures per root')
    pick = np.array([r['choices'][rule] for r in rows])
    result = y[np.arange(len(rows)),:,pick]
    delta = (result - y[:,:,1]).mean(axis=1)
    positive = sorted((x for x in delta if x>0), reverse=True)
    gross = sum(positive)
    boot = np.random.default_rng(811).choice(delta,(10000,len(delta))).mean(axis=1)
    loo = 100*(delta.sum()-delta)/(len(rows)-1) if len(rows)>1 else None
    return dict(roots=len(rows), restored=int((pick==0).sum()), wins=int(result.sum()),
                vs_trade_pp=float(100*delta.mean()),
                vs_baseline_pp=float(100*(result-y[:,:,0]).mean()),
                interval_pp=(100*np.quantile(boot,[.025,.975])).tolist(),
                positive=len(positive), negative=int((delta<0).sum()), tied=int((delta==0).sum()),
                gross_wins=int(gross*y.shape[1]), gross_losses=int(-delta[delta<0].sum()*y.shape[1]),
                share_top1=float(positive[0]/gross) if gross else None,
                share_top3=float(sum(positive[:3])/gross) if gross else None,
                loo_pp=[float(loo.min()),float(loo.max())] if loo is not None else None)


def report(rows):
    groups = dict(all=rows, premium=[r for r in rows if r['premium']],
                  other=[r for r in rows if not r['premium']])
    for label in ('accept','counter','confirm'):
        groups[label] = [r for r in rows if r['channel']==label]
        groups[label+'_premium'] = [r for r in groups[label] if r['premium']]
    return {k:{n:effect(group,n) for n in RULES} for k,group in groups.items()}


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ordered',action='store_true')
    print(json.dumps(report(verified(parser.parse_args().ordered)),indent=2))
