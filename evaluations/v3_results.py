"""Compact public research records. Recompute paired results without local game logs."""
import argparse
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import numpy as np


def read(path):
    return json.loads(path.read_text())


def compare(panel,first,second):
    cfg=panel['source']
    fields=cfg['fields']
    count=cfg['count']
    if (type(count)!=int or count<=0 or not fields or len(fields)!=len(set(fields))
            or len(cfg['policies'])<2 or len(cfg['policies'])!=len(set(cfg['policies']))
            or set(cfg['policies'])!=set(panel['arms'])):
        raise ValueError('Invalid grid or participants')
    def values(name):
        s=panel['arms'][name]['outcomes']
        if len(s)!=count or set(s)-set('01') or name not in cfg['policies']:
            raise ValueError('Bad win vector')
        return np.array(list(map(int,s)))
    a,b=values(first),values(second)
    if count%(4*len(fields)) or first==second:
        raise ValueError('Incomplete comparison')
    delta=b-a
    gained,lost=int((delta>0).sum()),int((delta<0).sum())
    n=gained+lost
    p=min(1.,2*sum(comb(n,i) for i in range(min(gained,lost)+1))/2**n)
    cells=delta.reshape(-1,len(fields),4)
    boot=np.zeros(5000)
    rng=np.random.default_rng(442)
    for i in range(4):
        for f in sorted(fields):
            group=cells[:,fields.index(f),i]
            boot+=rng.choice(group,(5000,len(group))).sum(axis=1)/count
    return dict(wins=[int(a.sum()),int(b.sum())],gains=gained,losses=lost,p=p,
                delta_pp=float(delta.mean()*100),
                ci_pp=(100*np.quantile(boot,[.025,.975])).tolist() if n and len(cells)>1 else None,
                fields={f:float(cells[:,i,:].mean()*100) for i,f in enumerate(fields)},
                seats={str(i):float(cells[:,:,i].mean()*100) for i in range(4)})


def extract(folder):
    cfg=read(folder/'manifest.json')
    names=cfg['policies']
    panel=dict(source=cfg,arms={})
    shared=(folder/'games').is_dir()
    if ((folder/'SOURCE_DRIFT').exists() or (folder/'failures.jsonl').exists()
            or any((folder/'games').glob('*.failure'))):
        raise ValueError('Check run journal before export')
    folders=[folder/name if shared else folder for name in names[1:]]
    if any(not (p/'report.json').is_file() for p in folders):
        raise ValueError('Do not export a partial comparison')
    from .v3_arena import grid,report
    keys=grid(cfg['start'],cfg['count'],cfg['fields'])
    for trial,p in zip(names[1:],folders,strict=True):
        result=read(p/'report.json')
        arms=[names[0],trial]
        if read(p/'manifest.json')!=(dict(cfg,policies=arms,shared_control=True) if shared else cfg):
            raise ValueError('Inconsistent manifest')
        ledger=[read(p/f'{k[0]}.json') for k in keys]
        if report(ledger,keys,arms)!=result:
            raise ValueError('Summary does not match underlying records')
        for name in arms:
            games=[r['games'][name] for r in ledger]
            summary=result['arms'][name]
            vector=''.join(str(int(g['winner']==g['hero'])) for g in games)
            signature=sha256(''.join(g['actions_sha256'] for g in games).encode()).hexdigest()
            if vector.count('1')!=summary['wins']:
                raise ValueError('Winner mismatch')
            row=dict(outcomes=vector,actions=signature,moves=summary['moves'],offers=summary['offers'],
                     latency_ms=[round(x,4) for x in summary['latency_ms']],hero=summary['hero'],
                     all_seats=summary['all_seats'])
            if row!=panel['arms'].setdefault(name,row):
                raise ValueError('Shared control changed')
    for trial,p in zip(names[1:],folders,strict=True):
        result=read(p/'report.json')
        for k,v in compare(panel,names[0],trial).items():
            if k=='wins':
                continue
            if k in result and result[k]!=v and not (k=='p' and abs(result[k]-v)<1e-10):
                raise ValueError(f'Changed {k}')
    return panel


def show(panels):
    count=0
    seeds=set()
    for label,panel in panels.items():
        cfg=panel['source']
        boards=set(range(cfg['start'],cfg['start']+cfg['count']))
        if seeds.intersection(boards):
            raise ValueError('Overlapping grids')
        seeds.update(boards)
        count+=len(boards)*len(cfg['policies'])
        for name in cfg['policies'][1:]:
            result=compare(panel,cfg['policies'][0],name)
            print(label,cfg['policies'][0],name,*result['wins'],result['gains'],result['losses'],
                  round(result['delta_pp'],2),round(result['p'],5))
    print('full games',count,'boards',len(seeds))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=Path)
    parser.add_argument('--add',type=Path,nargs='+')
    args=parser.parse_args()
    panels=read(args.file) if args.file.exists() else {}
    for folder in args.add or []:
        report=extract(folder)
        if panels.setdefault(folder.name,report)!=report:
            raise ValueError('Immutable result changed')
    show(panels)
    if args.add:
        args.file.write_text('{\n'+',\n'.join(json.dumps(k)+': '+json.dumps(v,sort_keys=True)
                                               for k,v in panels.items())+'\n}\n')
