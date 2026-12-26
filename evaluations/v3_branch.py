"""Intervene on one recorded disagreement and let all four seats replan."""
import argparse
from time import perf_counter
from math import isfinite
from concurrent.futures import ProcessPoolExecutor, as_completed
from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np

from .hexbridge import local
from .v3_arena import Champion, opponents, save, fingerprint
from .v3_memory import CachedSeat
from .v3_loop import digest, freeze
from .v3_restore import Archive, ordered


@lru_cache(1)
def load(source):
    cfg=json.loads((source/'manifest.json').read_text())
    if (cfg['start']<131000000 or cfg['count']<=0 or cfg['start']+cfg['count']>132000000
            or cfg['policies'][0]!='auctionv22'):
        raise ValueError('Require a development grid')
    if cfg.get('shared_control'):
        panel=json.loads((source.parent/'manifest.json').read_text())
        if not all((source.parent/name/'report.json').is_file() for name in panel['policies'][1:]):
            raise ValueError('Unfinished panel')
    return Archive(source)


def future(root,key,seed):
    from .v3_restore import restore_observer
    _,seat,_ = key
    state,history = restore_observer(root.board,root.view,root.events,seed,hero=root.hero,
                                     simulator_history=True)
    if state.turn_order[seat].value!=root.hero or state.current_player.value!=root.view['currentPlayer']:
        raise ValueError('Changed seat or active turn')
    rivals = opponents(*key)
    initial_logs = {c.value:[local.filter_event_for_player(e,c.value) for e in history]
                    for c in state.turn_order}
    if initial_logs[root.hero]!=root.events:
        raise ValueError('Observer history changed')

    world=digest([local.to_json(state),history])
    def play(move):
        monitors={c:dict(calls=0,peak_ms=0.,partial=0,under_two=0) for c in initial_logs}
        logs = deepcopy(initial_logs)
        first = True
        class Replay(CachedSeat):
            def decide(self,d,hero,events,**kwargs):
                nonlocal first
                if hero in logs:
                    events[:0]=logs.pop(hero)
                if first:
                    if d!=root.view or hero!=root.hero:
                        raise ValueError('Mismatched root')
                    first=False
                    return deepcopy(ordered(move))
                before=self.search_stats.copy()
                start=perf_counter()
                result=super().decide(d,hero,events,**kwargs)
                elapsed=(perf_counter()-start)*1000
                diff=self.search_stats-before
                stats=monitors[hero]
                stats['calls']+=1
                stats['peak_ms']=max(stats['peak_ms'],elapsed)
                stats['partial']+=int(diff['pairs']<diff['forks']*getattr(self.policy,'worlds',0))
                stats['under_two']+=diff['under_two']
                return result
        with patch.object(local,'Seat',Replay):
            row=local.run(seed,'expert',seat,hero_policy=Champion,rival_policy=rivals,
                          matched=True,initial=deepcopy(state),action_limit=6000)
        if first or row['hero']!=root.hero or row['winner'] not in initial_logs:
            raise ValueError('Censored trial')
        return dict(winner=row['winner'],won=int(row['winner']==root.hero),actions=row['actions'],
                    turns=row['turns'],world=world,move=digest(move),monitors=monitors,
                    hero_peak_ms=row['hero_max_ms'],search=dict(row['search']))
    order=(seed%2,1-seed%2)
    played={i:play(root.moves[i]) for i in order}
    return [played[0],played[1]]


def collect(args):
    source,folder,board,step,worlds,base=args
    archive=load(source)
    key=archive._pairs[board]['key']
    root=archive.decision(board,step)
    if (root.moves[0]['type'],root.moves[1]['type']) not in (
            ('confirmTrade','cancelTrade'),('acceptTrade','rejectTrade'),('proposeTrade','rejectTrade')):
        raise ValueError('Only recorded trade vetoes are supported')
    lineage=dict(board=board,step=step,hero=root.hero,key=key,turn=root.view['turnNumber'],
                 source=digest([root.board,root.view,root.events,root.moves]),
                 original=root.moves[0]['type'],alternative=root.moves[1]['type'])
    folder=folder/str(board)
    folder.mkdir(exist_ok=True)
    freeze(folder/'root.json',lineage)
    results=[]
    for i in range(worlds):
        path=folder/f'{i}.json'
        seed=base+root.index*100+i
        info=dict(seed=seed,root=digest(lineage),world=i)
        if not path.exists():
            try:
                outcomes=future(root,key,seed)
            except Exception as exc:
                with (folder/'failures.jsonl').open('a') as f:
                    print(json.dumps(dict(info,error=type(exc).__name__)),file=f)
                raise
            save(path,dict(info,results=outcomes))
        trial=json.loads(path.read_text())
        if any(trial[k]!=v for k,v in info.items()) or len(trial['results'])!=2:
            raise ValueError('Unpaired future')
        if len({a['world'] for a in trial['results']})!=1:
            raise ValueError('World mismatch')
        for move,a in zip(root.moves,trial['results'],strict=True):
            if (a['move']!=digest(move) or not isinstance(a['search'],dict)
                    or not isfinite(a['hero_peak_ms']) or a['hero_peak_ms']<0
                    or set(a['monitors'])!=set(root.view['turnOrder'])
                    or sum(m['calls'] for m in a['monitors'].values())!=a['actions']-1
                    or any(not isfinite(m['peak_ms']) or m['peak_ms']<0 or
                           not 0<=m['partial']<=m['calls'] or m['under_two']<0
                           for m in a['monitors'].values())):
                raise ValueError('Wrong move or missing telemetry')
            if (a['winner'] not in root.view['turnOrder'] or a['won']!=int(a['winner']==root.hero)
                    or a['actions']<1 or a['turns']<lineage['turn']):
                raise ValueError('Invalid outcomes')
        results.append([a['won'] for a in trial['results']])
    return dict(lineage,results=results)


def estimate(rows):
    if not rows or len({r['board'] for r in rows})!=len(rows):
        raise ValueError('Duplicate or missing roots')
    y=np.array([r['results'] for r in rows])
    if y.ndim!=3 or y.shape[2]!=2 or not y.shape[1] or not np.isin(y,[0,1]).all():
        raise ValueError('Bad labels')
    delta=y[:,:,1]-y[:,:,0]
    boot=np.random.default_rng(812).choice(delta.mean(axis=1),(5000,len(rows))).mean(axis=1)
    return dict(boards=len(rows),pairs=int(delta.size),wins=y.sum(axis=(0,1)).tolist(),
                gained=int((delta>0).sum()),lost=int((delta<0).sum()),ties=int((delta==0).sum()),
                delta_pp=float(delta.mean()*100),
                interval_pp=(100*np.quantile(boot,[.025,.975])).tolist() if np.any(delta) else None)


def run(source,folder,worlds=8,workers=1,base=130200000,dry_run=False):
    archive=load(source)
    if (not 1<=worlds<=100 or not 130200000<=base or base+archive.lineage['count']*100>131000000
            or archive.lineage['policies'][0]!='auctionv22' or archive.lineage['start']>=132000000):
        raise ValueError('Unexpected panel or future range')
    config=dict(lineage=dict(archive.lineage,policies=list(archive.lineage['policies'])),
                worlds=worlds,seed_base=base,roots=len(archive.steps),continuation='auctionv22')
    if dry_run:
        return config
    folder.mkdir(exist_ok=True,parents=True)
    if (not (folder/'manifest.json').exists() and any(folder.iterdir())) or (folder/'SOURCE_DRIFT').exists():
        raise ValueError('Unknown lineage')
    freeze(folder/'manifest.json',config)
    jobs=[(source,folder,b,i,worlds,base) for b,i in archive.steps.items()]
    results=[]
    try:
        with ProcessPoolExecutor(workers) as pool:
            tasks=[pool.submit(collect,j) for j in jobs]
            for task in as_completed(tasks):
                results.append(task.result())
                print('roots',len(results),flush=True)
    finally:
        if fingerprint()!=archive.lineage['runtime']:
            (folder/'SOURCE_DRIFT').touch()
            raise ValueError('Source drift')
    results.sort(key=lambda r:r['board'])
    freeze(folder/'labels.json',results)
    summary={name:estimate([r for r in results if r['original']==name])
             for name in sorted({r['original'] for r in results})}
    summary['all']=estimate(results)
    freeze(folder/'report.json',summary)
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--workers',type=int,default=1)
    parser.add_argument('--worlds',type=int,default=8)
    parser.add_argument('--base',type=int,default=130200000)
    parser.add_argument('--dry-run',action='store_true')
    print(json.dumps(run(**vars(parser.parse_args())),indent=2))
