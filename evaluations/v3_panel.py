"""Exploratory multi-arm games with a shared control, all seats and all fields."""
import argparse
from hashlib import sha256
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import os
import subprocess
from random import Random

from .v3_arena import game, grid, report, save, fingerprint, FIELDS
from .v3_loop import freeze

CONTROL = 'auctionv22'


def assignments(keys, policies):
    """Rotate order within each seat/field cell independently."""
    visits = Counter()
    for key in keys:
        cell = key[1:]
        order = list(policies)
        Random(f'v3-panel-{cell}').shuffle(order)
        offset = visits[cell] % len(order)
        visits[cell] += 1
        yield key, order[offset:]+order[:offset]


def first_difference(pair, names):
    left,right = [pair['games'][name] for name in names]
    for i,(a,b) in enumerate(zip(left['trace'],right['trace'])):
        if a==b:
            continue
        if a[:2]!=b[:2]:
            raise ValueError('Turn order diverged before a choice')
        return dict(step=i,turn=a[0],player=a[1],hero=left['hero'],control=a[2],trial=b[2])
    if left['actions_sha256']!=right['actions_sha256'] or left['winner']!=right['winner']:
        raise ValueError('Unexplained divergence')
    return None


def validate(row):
    if (not re.fullmatch(r'[0-9a-f]{64}',row.get('board_id') or '')
            or len(row['trace'])!=row['actions'] or not row['trace']):
        raise ValueError('Missing actions or board')
    digest = sha256()
    for _,actor,move in row['trace']:
        digest.update(json.dumps([actor,move],sort_keys=True).encode())
    if digest.hexdigest()!=row['actions_sha256']:
        raise ValueError('Corrupt action trace')


def table(job):
    folder,key,order = job
    for name in order:
        path = folder/'games'/f'{key[0]}-{name}.json'
        if path.exists():
            validate(json.loads(path.read_text()))
            continue
        try:
            row = game(name,key,cached=True)
            validate(row)
            save(path,row)
        except Exception as exc:
            save(path.with_suffix('.failure'),dict(key=key,policy=name,error=type(exc).__name__))
            raise
    return key


def run(folder,start,count,policies,workers):
    if (os.getenv('PYTHONHASHSEED')!='0' or os.getenv('OPENBLAS_NUM_THREADS')!='1'
            or start<131000000 or start+count>132000000):
        raise ValueError('Only screening seeds with deterministic environment')
    names = [CONTROL,*policies]
    if len(set(names))!=len(names) or not policies or not all(n.isidentifier() for n in names):
        raise ValueError('Specify unique challengers')
    keys = grid(start,count)
    folder.mkdir(parents=True,exist_ok=True)
    if (folder/'SOURCE_DRIFT').exists():
        raise ValueError('Quarantined panel')
    if not (folder/'manifest.json').exists() and any(folder.iterdir()):
        raise ValueError('Missing manifest')
    config = dict(revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                  digest=fingerprint(),start=start,count=count,policies=names,fields=list(FIELDS),cached=True)
    freeze(folder/'manifest.json',config)
    (folder/'games').mkdir(exist_ok=True)
    try:
        with ProcessPoolExecutor(workers) as pool:
            pending = [pool.submit(table,(folder,k,order)) for k,order in assignments(keys,names)]
            for i,job in enumerate(as_completed(pending),1):
                print(i,job.result(),flush=True)
    finally:
        if fingerprint()!=config['digest']:
            (folder/'SOURCE_DRIFT').touch()
    if (folder/'SOURCE_DRIFT').exists():
        raise ValueError('Source drift')
    for name in policies:
        out = folder/name
        out.mkdir(exist_ok=True)
        arms = [CONTROL,name]
        freeze(out/'manifest.json',dict(config,policies=arms,shared_control=True))
        rows,changes = [],{}
        for k in keys:
            games = {n:json.loads((folder/'games'/f'{k[0]}-{n}.json').read_text()) for n in arms}
            pair = dict(key=list(k),games=games)
            diff = first_difference(pair,arms)
            if diff:
                changes[str(k[0])] = dict(diff,rival_first=diff['player']!=diff['hero'])
            freeze(out/f'{k[0]}.json',pair)
            rows.append(pair)
        result = report(rows,keys,arms)
        freeze(out/'changes.json',changes)
        freeze(out/'report.json',result)
        print(name,len(changes),result['gains'],result['losses'],result['delta_pp'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('start',type=int)
    p.add_argument('count',type=int)
    p.add_argument('policies',nargs='+')
    p.add_argument('--workers',type=int,default=1)
    run(**vars(p.parse_args()))
