"""Local walk-forward learning on board-disjoint, matched confirmation decisions."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter
import subprocess

import numpy as np
from catanatron.models.enums import ActionType as T

from .goal_auctionv22 import Candidate as Frozen
from .goal_v3trade import margin
from .hexbridge.agent import Seat
from .r_actionlearn import Decision, pair
from .r_dealloop import features
from .v2stress import BASE, ROOT, read_trace
from .v3_arena import save, fingerprint

KEYS = ('bias','race','net','near_road','best','risk','cards')
DATA = Path(__file__).with_name('deal_data')


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def vector(x, risk):
    return [1, x['race']/3, x['net'], x['near_road'],
            max(x[k] for k in ('city','settlement','dev','expand')), risk or 0.,
            min(x['partner_cards'], 10)/5]


def fit(rows):
    if not rows or len({r['board'] for r in rows}) != len(rows):
        raise ValueError('Require distinct training boards')
    x = np.asarray([r['x'] for r in rows], dtype=float)
    y = np.asarray([r['delta'] for r in rows], dtype=float)
    if x.shape != (len(rows),len(KEYS)) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('Bad inputs')
    w = np.linalg.solve(x.T @ x + 16*np.eye(len(KEYS)), x.T @ y)
    return dict(keys=list(KEYS), weights=w.tolist(), threshold=.025, train=len(rows),
                training_sha256=digest(rows))


def archive(panel):
    rows = [json.loads(l) for l in (DATA/(panel+'.jsonl')).read_text().splitlines()]
    if [r['index'] for r in rows] != list(range(200)):
        raise ValueError('Invalid archive')
    for row in rows:
        if 'skip' in row:
            if row != dict(index=row['index'], skip='no qualifying confirmation'):
                raise ValueError('Unknown skip')
        else:
            summarize(row['index'], '', [], row['results'], 2)
    return [r for r in rows if 'skip' not in r]


def restore(row):
    i, j = row['index'], row['prompt']
    board, frames, _ = read_trace(ROOT/f'{BASE+i}.jsonl.gz')
    frame = frames[j]
    view, hero = frame['state'], frame['hero']
    events = [e for f in frames[:j+1] for e in f['delta']]
    probe = {}
    class Trace(Frozen):
        def decide(self, game, actions):
            start = perf_counter()
            move = super().decide(game, actions)
            probe['us'] = round((perf_counter()-start)*1e6)
            if move.action_type != T.CONFIRM_TRADE or not any(a.action_type==T.CANCEL_TRADE for a in actions):
                raise ValueError('Missing trade choice')
            rival = move.value[-1]
            x = features(game, move.color, rival, move.value[:5], move.value[5:10],
                         next(p["handSize"] for p in view["players"] if p["color"] == rival.name.lower()))
            if x != row['x']:
                raise ValueError('Archived features changed')
            risk = margin(game, move, getattr(self,'_hand_memory',None))
            probe.update(x=vector(x,risk), choices=[str(a) for a in actions])
            return move
    seat = Seat(board, 'expert')
    seat.policy = Trace
    move = seat.decide(view,hero,events)
    original = next(t for t in view['trades'] if t['counterTo'] is None)
    if (move.get('partner') not in original['accepting'] or move['tradeId']!=original['tradeId']
            or view['turnNumber']!=row['turn']):
        raise ValueError('Wrong decision')
    cancel = dict(type='cancelTrade',tradeId=move['tradeId'])
    return Decision(i,j,board,view,hero,events,(move,cancel),0.,probe['x']), probe


def validate_trial(trial,root,w,base):
    expected = dict(index=root.index,prompt=root.prompt,world=w,seed=base+root.index*100+w,
                    moves=list(root.moves),inputs=root.inputs,hero=root.hero,
                    field=('Normal','Mixed')[w%2],turn=root.view['turnNumber'],
                    root_sha256=digest([root.board,root.view,root.events]))
    if any(trial.get(k)!=v for k,v in expected.items()):
        raise ValueError('Mismatched continuation')
    if len(trial['result'])!=2 or any(
            a['winner'] not in root.view['turnOrder'] or a['won']!=int(a['winner']==root.hero)
            or a['actions']<1 or a['turns']<expected['turn'] for a in trial['result']):
        raise ValueError('Invalid continuation result')


def collect(job):
    folder, panel, row, worlds = job
    i = row['index']
    folder = folder/str(i)
    folder.mkdir(exist_ok=True)
    root, probe = restore(row)
    meta = dict(index=i, prompt=root.prompt, board=digest(root.board), hero=root.hero,
                observation=root.view, events=root.events, moves=list(root.moves), **probe)
    path = folder/'root.json'
    if path.exists():
        old = json.loads(path.read_text())
        for k in meta.keys()-{'us'}:
            if digest(old[k])!=digest(meta[k]):
                raise ValueError('Changed root')
    else:
        save(path,meta)
    results = []
    for w in range(worlds):
        path = folder/f'{w}.json'
        base = 130000000 + 100000*(panel=='late')
        if not path.exists():
            try:
                trial = pair(root,w,policy=Frozen,seed_base=base)
            except Exception as exc:
                with (folder/'failures.jsonl').open('a') as log:
                    print(json.dumps(dict(world=w, error=type(exc).__name__)),file=log)
                raise
            trial['root_sha256'] = digest([root.board,root.view,root.events])
            save(path,trial)
        trial = json.loads(path.read_text())
        validate_trial(trial,root,w,base)
        results.append([a['won'] for a in trial['result']])
    return summarize(i,meta['board'],meta['x'],results if worlds else row['results'],worlds or 2)


def summarize(i,board,x,results,n):
    y = np.array(results)
    if y.shape!=(n,2) or not np.isin(y,[0,1]).all():
        raise ValueError('Censored or invalid outcomes')
    return dict(index=i, board=board, x=x, delta=float(np.mean(y[:,1]-y[:,0])),
                results=results)


def score(rows, rule):
    diffs = []
    changed = gained = lost = baseline = 0
    for r in rows:
        use = bool(rule(r['x']))
        changed += use
        diffs.append(r['delta']*use)
        for a,b in r['results']:
            gained += int(use and b>a)
            lost += int(use and a>b)
            baseline += a
    boot = np.random.default_rng(321).choice(diffs,(5000,len(diffs))).mean(axis=1)
    return dict(boards=len(rows), switches=changed, gained=gained, lost=lost, baseline=baseline,
                pairs=sum(len(r['results']) for r in rows),delta_pp=float(np.mean(diffs)*100),
                ci_pp=(100*np.quantile(boot,[.025,.975])).tolist() if gained+lost else None)


def freeze(path, obj):
    if path.exists():
        if json.loads(path.read_text())!=obj:
            raise ValueError(f'Incompatible snapshot {path.name}')
    else:
        save(path,obj)


def cycle(folder, rows, stops):
    if len({r['board'] for r in rows})!=len(rows) or [r['index'] for r in rows]!=sorted({r['index'] for r in rows}):
        raise ValueError('Duplicate or unordered roots')
    if len(stops)<2 or sorted(set(stops))!=stops or rows[-1]['index']>=stops[-1]:
        raise ValueError('Invalid batch boundaries')
    tests, rounds = [], []
    for start,stop in zip(stops,stops[1:]):
        model = fit([r for r in rows if r['index']<start])
        freeze(folder/f'model-{start}.json',model)
        block = [r for r in rows if start<=r['index']<stop]
        if not block:
            raise ValueError('Empty challenge')
        for r in block:
            tests.append(dict(r, x=[*r['x'],float(np.dot(r['x'],model['weights']))]))
        rounds.append(dict(start=start,stop=stop,train=model['train'],
                           **score(tests[-len(block):],lambda x:x[-1]>model['threshold'])))
    freeze(folder/'next.json',fit(rows))
    return dict(rounds=rounds,learned=score(tests,lambda x:x[-1]>.025),
                cancel=score(tests,lambda x:True),margin=score(tests,lambda x:x[5]>0))


def run(folder,panel='late',workers=1,worlds=0,smoke=False,dry_run=False):
    if worlds and (worlds%2 or not 2<=worlds<=100):
        raise ValueError('Use even world counts up to 100')
    rows = archive(panel)
    stops = [40,80,120,160,200]
    if smoke:
        rows = rows[:6]
        stops = [rows[2]['index'],rows[4]['index'],rows[-1]['index']+1]
    plan = dict(panel=panel,worlds=worlds,smoke=smoke,archive=digest(rows),keys=list(KEYS),
                roots=len(rows),new_games=len(rows)*worlds*2,stops=stops)
    if dry_run:
        return plan
    if os.environ.get('PYTHONHASHSEED')!='0':
        raise ValueError('Use PYTHONHASHSEED=0')
    folder.mkdir(parents=True,exist_ok=True)
    if not (folder/'manifest.json').exists() and any(folder.iterdir()):
        raise ValueError('Orphan work without a manifest')
    source = fingerprint()
    freeze(folder/'manifest.json',dict(**plan,source=source,
           raw_sha256=sha256((DATA/(panel+'.jsonl')).read_bytes()).hexdigest(),
           revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()))
    jobs = [(folder,panel,row,worlds) for row in rows]
    with ProcessPoolExecutor(workers) as pool:
        data = list(pool.map(collect,jobs))
    if fingerprint()!=source:
        raise ValueError('Source changed during run')
    freeze(folder/'labels.json',data)
    result = cycle(folder,data,stops)
    freeze(folder/'report.json',result)
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--panel',choices=('general','late'),default='late')
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--worlds',type=int,default=0,help='0 reuses archived labels')
    p.add_argument('--smoke',action='store_true')
    p.add_argument('--dry-run',action='store_true')
    print(json.dumps(run(**vars(p.parse_args())),indent=2))
