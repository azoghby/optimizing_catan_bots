"""Simulate buying a development card versus keeping the recipe until next turn."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from copy import deepcopy
from dataclasses import asdict
import json
from math import isfinite
import os
from pathlib import Path
import subprocess
from time import perf_counter

from .v3_plan_forks import fork,KEYS,_recipe,bundle
from .goal_v3territory_audit import observed
from .r_actionlearn import Decision
from .v3_branch import future,estimate
from .v3_arena import Champion,fingerprint,save
from .v3_loop import digest,freeze
from .v3_memory import CachedSeat
from .v3_restore import _preflight,_verify_world,filtered

MOVES=({'type':'buyDevCard'},{'type':'endTurn'})
PANELS={131003000:(128,130500000),131006000:(256,130600000),131005000:(128,130700000)}


def locate(record):
    index,game=record
    hero=game['hero']
    evidence=[]
    for step,board,state,events in observed(game,game['turns']):
        _,actor,move=game['trace'][step]
        if (actor==hero and move in MOVES and not state.trades and not state.pending_action
                and state.current_player.value==hero):
            view=filtered(state,hero)
            me=next(p for p in view['players'] if p['color']==hero)
            if _recipe(bundle(me['hand'])):
                proposals=[]
                class Inspector(Champion):
                    def decide(self,position,actions):
                        original=super().decide(position,actions)
                        choice=fork(position,self.color,actions,original,evidence)
                        if choice is not None:
                            proposals.append(choice[1])
                        return original
                seat=CachedSeat(board,'expert')
                seat.policy=Inspector
                start=perf_counter()
                actual=seat.decide(deepcopy(view),hero,deepcopy(evidence))
                ms=(perf_counter()-start)*1000
                if actual!=move:
                    raise ValueError(f'Changed incumbent at {game["seed"]}/{step}')
                if proposals:
                    x=list(map(float,proposals[0]))
                    if len(proposals)!=1 or len(x)!=len(KEYS) or x[0]!=int(actual==MOVES[0]):
                        raise ValueError('Inconsistent draw orientation')
                    _verify_world(board,view,evidence,hero,MOVES)
                    return dict(root=asdict(Decision(index,step,board,view,hero,evidence,MOVES,0.,x)),
                                ms=ms)
        evidence.extend(events)
    return dict(root=None)


def contrast(args):
    folder,key,raw,base,worlds=args
    seed,seat,field=key
    root=Decision(**raw)
    if list(root.moves)!=list(MOVES) or root.hero!=root.view['currentPlayer']:
        raise ValueError('Illegal intervention')
    data=folder/str(seed)
    data.mkdir(exist_ok=True)
    trials=[]
    for i in range(worlds):
        path=data/f'{i}.json'
        rival=field if i%4<2 else 'pressure'
        randomness=base+root.index*100+i
        lineage=dict(seed=randomness,source=digest(raw),field=rival,board=seed,world=i)
        if not path.exists():
            results=future(root,(seed,seat,rival),randomness)
            save(path,dict(lineage,results=results))
        row=json.loads(path.read_text())
        a,b=row['results']
        if (any(row[k]!=v for k,v in lineage.items()) or not a['world'] or a['world']!=b['world']
                or [a['move'],b['move']]!=list(map(digest,MOVES))):
            raise ValueError('Diverged arm assignment or initial state')
        for outcome in (a,b):
            if (set(outcome['monitors'])!=set(root.view['turnOrder'])
                    or outcome['actions']<2 or outcome['turns']<root.view['turnNumber']
                    or not 0<=outcome['hero_peak_ms']<float('inf')
                    or any(m['calls']<0 or not 0<=m['partial']<=m['calls']
                           or m['under_two']<0 or m['peak_ms']<0 or not isfinite(m['peak_ms'])
                           for m in outcome['monitors'].values())):
                raise ValueError('Missing continuation telemetry')
            if (outcome['won']!=int(outcome['winner']==root.hero)
                    or outcome['winner'] not in root.view['turnOrder']
                    or outcome['actions']!=1+sum(m['calls'] for m in outcome['monitors'].values())):
                raise ValueError('Censored or incomplete trial')
        trials.append([a['won'],b['won']])
    return dict(board=seed,x=list(root.inputs),results=trials,root=digest(raw))


def run(source,folder,workers=1,worlds=8,limit=None,collect_only=False):
    cfg=json.loads((source/'manifest.json').read_text())
    n=cfg['start']
    if (os.environ.get('PYTHONHASHSEED')!='0' or n not in PANELS
            or cfg['count']!=PANELS[n][0] or worlds not in (4,8,16)
            or cfg['policies'][0]!='auctionv22' or not cfg['cached']):
        raise ValueError('Unapproved exploration panel')
    if cfg.get('shared_control'):
        master=json.loads((source.parent/'manifest.json').read_text())
        if any(not (source.parent/name/'report.json').is_file() for name in master['policies'][1:]):
            raise ValueError('Incomplete source')
    _,pairs=_preflight(source)
    base=PANELS[n][1]
    if limit is not None:
        if not 1<=limit<=16:
            raise ValueError('Pilot limit')
        pairs=pairs[:limit]
        base+=50000
    folder.mkdir(exist_ok=True,parents=True)
    if (folder/'SOURCE_DRIFT').exists() or (not (folder/'manifest.json').exists() and any(folder.iterdir())):
        raise ValueError('Unattributed work')
    control=digest([[p['key'],p['games']['auctionv22']['board_id'],p['games']['auctionv22']['trace']]
                    for p in pairs])
    config=dict(source=cfg,trace_digest=control,base=base,worlds=worlds,limit=limit,keys=list(KEYS),digest=fingerprint(),
                revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip())
    freeze(folder/'manifest.json',config)
    roots=folder/'roots'
    roots.mkdir(exist_ok=True)
    try:
        with ProcessPoolExecutor(workers) as pool:
            jobs={pool.submit(locate,(i,p['games']['auctionv22'])):roots/f"{p['key'][0]}.json"
                  for i,p in enumerate(pairs) if not (roots/f"{p['key'][0]}.json").exists()}
            for j in as_completed(jobs):
                record=json.loads(json.dumps(j.result()))
                freeze(jobs[j],dict(record,checksum=digest(record)))
            pending=[]
            for i,p in enumerate(pairs):
                key=p['key']
                record=json.loads((roots/f'{key[0]}.json').read_text())
                if record.pop('checksum')!=digest(record):
                    raise ValueError('Damaged prompt')
                raw=record['root']
                if raw:
                    if raw['index']!=i or raw['hero']!=p['games']['auctionv22']['hero']:
                        raise ValueError('Changed root')
                    pending.append((folder,key,raw,base,worlds))
            print('eligible',len(pending),'of',len(pairs),flush=True)
            freeze(folder/'roots.json',{str(key[0]):digest(raw) for _,key,raw,*_ in pending})
            if collect_only or not pending:
                return
            tasks=[pool.submit(contrast,j) for j in pending]
            labels=[]
            for task in as_completed(tasks):
                labels.append(task.result())
                print('completed',len(labels),flush=True)
    except Exception as error:
        with (folder/'failures.jsonl').open('a') as log:
            print(json.dumps(dict(error=type(error).__name__)),file=log)
        raise
    finally:
        if fingerprint()!=config['digest']:
            (folder/'SOURCE_DRIFT').touch()
            raise ValueError('Source drift')
    labels.sort(key=lambda r:r['board'])
    freeze(folder/'labels.json',labels)
    freeze(folder/'report.json',estimate(labels))
    print(estimate(labels))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('folder',type=Path)
    p.add_argument('--worlds',type=int,default=8)
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--limit',type=int)
    p.add_argument('--collect-only',action='store_true')
    run(**vars(p.parse_args()))
