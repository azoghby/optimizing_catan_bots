"""Paired local tournament, isolated decision timings and auditable restart files."""
import argparse
from collections import Counter
import sys
from time import monotonic
from bots import practice
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import os
import subprocess
from random import Random
from time import perf_counter
from unittest.mock import patch

import numpy as np
from .goal_auctionv22 import Candidate as Champion
from .goal_arena import Normal, Mixed
from .hexbridge import local
from .ranked_field import field_for, Selective
from .v2field import Dealer
from .v2report import exact

FIELDS = ('normal', 'mixed', 'resistant', 'novel')


def grid(start, count, fields=FIELDS):
    if {'challenge','pressure'}.intersection(fields) and (len(fields)!=1 or count%96 or start%4):
        raise ValueError('Keep the external challenge separate and balance orders and seats')
    if not fields or len(set(fields)) != len(fields) or set(fields)-set(FIELDS+('challenge','pressure')) or count <= 0 or count % (4*len(fields)):
        raise ValueError('Require complete four-seat field blocks')
    return [(start+i, i%4, fields[(i//4)%len(fields)]) for i in range(count)]


def opponents(seed, seat, field):
    if field == 'pressure':
        from .v3_pressure import field_for as pressure
        return pressure(seed,seat)
    if field == 'challenge':
        from .v3_rivals import field_for as challenge
        return challenge(seed, seat)
    if field == 'novel':
        lineup = [Champion, Selective, Dealer]
        Random(f'v3:{seed}').shuffle(lineup)
        lineup.insert(seat, None)
        return tuple(lineup)
    if field == 'resistant':
        return field_for(seed, seat)
    return dict(normal=Normal, mixed=Mixed)[field]


def game(policy, key, cached=False):
    seed, seat, field = key
    rival = opponents(*key)
    hero = import_module('evaluations.goal_'+policy).Candidate
    timings, seats = [], []
    active = None
    if hasattr(hero,'plan_expired'):
        class Timed(hero):
            def plan_expired(self):
                active.expired = True
        hero = Timed
    moves = sha256()
    trace = []
    board_id = None
    def clock():
        # Expert.decide calls the module-local clock exactly twice per invocation.
        now = monotonic()
        if active is not None:
            if active.started is None:
                active.started = now
            else:
                if now-active.started >= active.policy.budget:
                    active.early += 1
                active.started = None
        return now
    base = local.Seat
    if cached:
        from .v3_memory import CachedSeat, support
        if not support(hero):
            raise ValueError('Unsupported observation hooks')
        base = CachedSeat
    class Meter(base):
        def __init__(self, *args, **kwargs):
            nonlocal board_id
            super().__init__(*args, **kwargs)
            if args and board_id is None:
                board_id = sha256(json.dumps(args[0],sort_keys=True).encode()).hexdigest()
            self.times = []
            self.expirations = 0
            self.early = self.partial = self.requests = self.fallback_calls = 0
            self.started = None
            seats.append(self)
        def decide(self, *args, **kwargs):
            nonlocal active
            active = self
            self.expired = False
            before = self.search_stats.copy()
            start_early = self.early
            t = perf_counter()
            result = super().decide(*args, **kwargs)
            self.times.append(round((perf_counter()-t)*1e6))
            actor = args[1] if len(args)>1 else None
            moves.update(json.dumps([actor,result],sort_keys=True).encode())
            if actor:
                trace.append([args[0]['turnNumber'],actor,result])
            diff = self.search_stats - before
            self.expirations += int(self.expired)
            self.fallback_calls += int(self.expired or self.early>start_early or diff['under_two']>0
                                       or diff['offturn_finish']>0)
            self.requests += int(diff['forks']>0)
            self.partial += int(diff['pairs'] < diff['forks'] * getattr(self.policy, 'worlds', 0))
            active = None
            if self.started is not None:
                raise RuntimeError('Unexpected Expert clock usage')
            return result

    with patch.object(local, 'Seat', Meter), patch.object(practice,'monotonic',clock):
        row = local.run(seed,'expert',seat,hero_policy=hero,rival_policy=rival,
                        matched=True,action_limit=6000)
    for player in seats:
        stats = player.search_stats
        times = player.times
        timings.append(dict(moves=len(times), peak=max(times, default=0),
                             over_budget=sum(t >= 1250000 for t in times),
                             worlds=getattr(player.policy, 'worlds', 0), fallback_calls=player.fallback_calls,
                             missing=stats['forks']*getattr(player.policy,'worlds',0)-stats['pairs'],
                             requests=player.requests, partial_moves=player.partial, early=player.early, forks=stats['forks'],
                             under_two=stats['under_two'], offturn=stats['offturn_finish'],
                             plan_expired=player.expirations,
                             fallback=stats['offturn_finish']+stats['under_two']+player.early+player.expirations))
    row.update(board_id=board_id,trace=trace,
               trace_sha256=sha256(json.dumps(trace,sort_keys=True).encode()).hexdigest(),
               actions_sha256=moves.hexdigest(),policy=policy,field=field,us=seats[seat].times,monitors=timings)
    return row


def paired(job):
    key, policies, *flags = job
    order = policies if (key[0]//16 + key[1])%2 == 0 else policies[::-1]
    return dict(key=key, games={name:game(name,key,*flags) for name in order})


def checked(records, keys, policies):
    if len(keys)!=len({k[0] for k in keys}) or len(set(policies))!=2:
        raise ValueError('Duplicate grid or policy')
    boards = set()
    for pair, key in zip(records, keys, strict=True):
        if tuple(pair['key'])!=key or set(pair['games'])!=set(policies):
            raise ValueError('Unpaired games')
        ids = {r.get('board_id') for r in pair['games'].values()}
        if len(ids)!=1 or boards.intersection(ids):
            raise ValueError('Different or duplicate boards')
        boards.update(ids-{None})
        for name, r in pair['games'].items():
            if (r['seed'], r['seat'], r['field'])!=key or not r['matched'] or r['policy']!=name:
                raise ValueError('Wrong game assignment')
            if (set(r['market']) != {'red','blue','white','orange'} or r['winner'] not in r['market'] or r['hero']!=('red','blue','white','orange')[key[1]]
                    or len(r['monitors'])!=4 or len(r['us'])!=r['monitors'][key[1]]['moves']
                    or sum(m['moves'] for m in r['monitors'])!=r['actions']):
                raise ValueError('Missing winner, incorrect seat or incomplete timing')


def outcome(r):
    return int(r['hero']==r['winner'])


def report(records, keys, policies):
    checked(records, keys, policies)
    stats = {}
    metrics = ('missing','fallback','over_budget','requests','partial_moves','early','forks','under_two','offturn')
    versions = {('worlds' in m,'fallback_calls' in m) for p in records
                for g in p['games'].values() for m in g['monitors']}
    if versions=={(True,True)}:
        metrics += ('fallback_calls',)
    elif versions!={(False,False)}:
        raise ValueError('Incompatible monitoring schemas')
    plans = {'plan_expired' in m for p in records for g in p['games'].values() for m in g['monitors']}
    if plans=={True}:
        metrics += ('plan_expired',)
    elif plans!={False}:
        raise ValueError('Inconsistent plan instrumentation')
    for name in policies:
        games = [p['games'][name] for p in records]
        durations = np.array([v for g in games for v in g['us']])/1000
        stats[name] = dict(wins=sum(map(outcome,games)), moves=len(durations),
            latency_ms=np.percentile(durations,[50,95,99,100]).tolist(),
            offers=sum(g['market'][g['hero']].get('offers',0) for g in games),
            hero={k:sum(g['monitors'][g['seat']].get(k,0) for g in games)
                  for k in metrics},
            all_seats={k:sum(s.get(k,0) for g in games for s in g['monitors'])
                       for k in metrics})
    delta = np.array([outcome(p['games'][policies[1]])-outcome(p['games'][policies[0]]) for p in records])
    plus, minus = int(sum(delta==1)), int(sum(delta==-1))
    rng = np.random.default_rng(442)
    boot = np.zeros(5000)
    for cell in sorted({k[1:] for k in keys}):
        subset = delta[[k[1:]==cell for k in keys]]
        boot += rng.choice(subset, (len(boot),len(subset))).sum(axis=1)/len(delta)
    def splits(axis):
        return {str(v):float(100*delta[[k[axis]==v for k in keys]].mean())
                for v in sorted(set(k[axis] for k in keys))}
    return dict(arms=stats, pairs=len(keys), gains=plus, losses=minus, p=exact(plus,minus),
                delta_pp=float(delta.mean()*100), ci_pp=(100*np.quantile(boot,[.025,.975])).tolist()
                if plus+minus and min(Counter(k[1:] for k in keys).values()) >= 2 else None, seats=splits(1), fields=splits(2),
                flips=[k[0] for k,v in zip(keys,delta) if v])


def save(path, obj):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(obj, sort_keys=True)+'\n')
    temp.replace(path)


def fingerprint():
    digest = sha256()
    digest.update(str((sys.version, np.__version__)).encode())
    for root in ('bots','evaluations','experiments','patches','browser','.local/ladder/engine/catanatron/catanatron',
                 '.local/openhex/ref/firebase/functions/openhex','.local/openhex/ref/bots',
                 '.local/openhex/ref/firebase/functions/services'):
        for path in sorted(Path(root).glob('**/*')):
            if path.suffix not in ('.py','.json','.gz','.patch','.npz','.npy') or ' 2.' in path.name:
                continue
            digest.update(str(path).encode()+b'\0'+sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def run(folder, start, count, challenger, workers, fields=FIELDS, control='auctionv22', cached=False):
    if os.getenv('PYTHONHASHSEED')!='0':
        raise ValueError('Set PYTHONHASHSEED=0')
    keys = grid(start,count,fields)
    names = (control,challenger)
    if len(set(names))!=2 or not all(n.isidentifier() for n in names):
        raise ValueError('Specify distinct policy names')
    folder.mkdir(parents=True,exist_ok=True)
    marker=folder/'SOURCE_DRIFT'
    if marker.exists():
        raise ValueError('Quarantined arena')
    manifest = folder/'manifest.json'
    settings = dict(digest=fingerprint(),cached=cached,start=start,count=count,fields=list(fields),policies=list(names),
                    revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip())
    if manifest.exists() and json.loads(manifest.read_text())!=settings:
        raise ValueError('Changed revision or grid')
    if not manifest.exists() and any(folder.glob('*.json')):
        raise ValueError('Pair files without lineage')
    save(manifest,settings)
    def path(k):
        return folder/f'{k[0]}.json'
    todo = [(k,names,True) if cached else (k,names) for k in keys if not path(k).exists()]
    if todo:
        try:
            with ProcessPoolExecutor(workers) as pool:
                for pair in pool.map(paired,todo):
                    save(path(pair['key']),pair)
        except Exception as error:
            with (folder/'failures.jsonl').open('a') as log:
                print(json.dumps(dict(error=type(error).__name__, first_unsaved=next(
                    (k for k in keys if not path(k).exists()), None))), file=log)
            raise
        finally:
            try:
                stable = fingerprint()==settings['digest']
            except BaseException:
                marker.touch()
                raise
            if not stable:
                marker.touch()
                raise ValueError('Source changed during evaluation. Restart in a new directory.')
    result = report([json.loads(path(k).read_text()) for k in keys],keys,names)
    save(folder/'report.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('challenger')
    p.add_argument('start',type=int)
    p.add_argument('count',type=int)
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--fields',nargs='+',choices=FIELDS+('challenge','pressure'),default=FIELDS)
    p.add_argument('--cached',action='store_true')
    p.add_argument('--control',default='auctionv22')
    print(json.dumps(run(**vars(p.parse_args())),indent=2))
