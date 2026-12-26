"""Fit paired save-minus-buy values with one observation per board."""
import argparse
import json
from pathlib import Path
import numpy as np
from .v3_plan_forks import KEYS
from .v3_branch import estimate
from .v3_loop import digest,freeze

COLUMNS=('bias','would_buy','phase','relative','cards','income','army_gap','hidden_points',
         'deck','city_gain','expansion_gain','quality_gain','discard_risk')


def design(features):
    x=dict(zip(KEYS,features,strict=True))
    z=[1.,2*x['incumbent_draw']-1,(x['points']-4)/2,
       (x['points']-x['rival_visible'])/3,(x['cards']-4.5)/1.5,
       (x['income_pips']-24)/12,(x['army_gap']-2)/2,
       (x['unseen_vp_share']-.2)*5,(x['deck_size']-16)/9,
       2*(x['save_city']-x['draw_city']),2*(x['save_site']-x['draw_site']),
       (x['save_best']-x['draw_best'])/3,
       5*(x['save_discard']-x['draw_discard'])]
    if not np.isfinite(z).all() or x['incumbent_draw'] not in (0,1):
        raise ValueError('Invalid public features')
    return np.clip(z,-2,2)


def fit(rows):
    estimate(rows)
    matrix=np.stack([design(r['x']) for r in rows])
    outcomes=np.asarray([r['results'] for r in rows],float)
    targets=(outcomes[:,:,1]-outcomes[:,:,0]).mean(axis=1)
    weights=np.linalg.solve(matrix.T@matrix+16*np.eye(len(COLUMNS)),matrix.T@targets)
    return dict(keys=list(KEYS),columns=list(COLUMNS),weights=weights.round(10).tolist(),
                threshold=.025,count=len(rows),training=digest(rows),penalty=16)


def choose(x,model):
    if model['keys']!=list(KEYS) or model['columns']!=list(COLUMNS):
        raise ValueError('Feature mismatch')
    gain=float(design(x)@model['weights'])
    return int(gain>model['threshold'] if x[0] else gain>=-model['threshold'])


def challenge(rows,start,count,output):
    if (count<64 or count%32 or not all(start<=r['board']<start+count for r in rows)
            or len({r['board'] for r in rows})!=len(rows)):
        raise ValueError('Incomplete or duplicate board groups')
    estimate(rows)
    rows=sorted(rows,key=lambda r:r['board'])
    choices=[]
    for boundary in range(start+32,start+count,32):
        model=fit([r for r in rows if r['board']<boundary])
        freeze(output/f'before-{boundary}.json',model)
        for r in rows:
            if boundary<=r['board']<boundary+32:
                x=r['x']
                choices.append(dict(board=r['board'],incumbent=int(1-x[0]),
                                    learned=choose(x,model),save=1,buy=0,
                                    heuristic=int(x[14]-x[15]>1.8)))
    freeze(output/'decisions.json',choices)
    freeze(output/'next.json',fit(rows))
    forward=[r for r in rows if r['board']>=start+32]
    results={}
    for version in ('learned','save','buy','heuristic'):
        pairs=[]
        for r,c in zip(forward,choices,strict=True):
            if r['board']!=c['board']:
                raise ValueError('Changed order')
            pairs.append(dict(board=r['board'],results=[[arms[c['incumbent']],arms[c[version]]]
                                                      for arms in r['results']]))
        result=estimate(pairs)
        result['switches']=sum(c[version]!=c['incumbent'] for c in choices)
        result['all_board_pp']=result['delta_pp']*len(choices)/(count-32)
        for label,offset in [('native',0),('pressure',1)]:
            result[label]=estimate([dict(board=r['board'],results=[v for i,v in enumerate(r['results'])
                                    if (i%4)//2==offset]) for r in pairs])
        results[version]=result
    freeze(output/'result.json',results)
    return results


def run(source,output):
    def read(file):
        return json.loads((source/file).read_text())
    cfg=read('manifest.json')
    if (cfg['keys']!=list(KEYS) or cfg['limit'] is not None or cfg['worlds']!=8
            or cfg['base']!=130500000 or cfg['source']['start']!=131003000
            or cfg['source']['count']!=128 or (source/'SOURCE_DRIFT').exists()
            or (source/'failures.jsonl').exists()):
        raise ValueError('Not the registered training split')
    rows=read('labels.json')
    if read('roots.json')!={str(r['board']):r['root'] for r in rows} or read('report.json')!=estimate(rows):
        raise ValueError('Unmatched root group')
    for row in rows:
        seed=row['board']
        root=read(f'roots/{seed}.json')['root']
        if (digest(root)!=row['root'] or root['inputs']!=row['x'] or len(row['results'])!=8
                or root['moves']!=[dict(type='buyDevCard'),dict(type='endTurn')]):
            raise ValueError('Decision changed')
        for i,pair in enumerate(row['results']):
            trial=read(f'{seed}/{i}.json')
            a,b=trial['results']
            if (trial['board']!=seed or trial['seed']!=cfg['base']+(seed-131003000)*100+i
                    or trial['source']!=row['root'] or a['world']!=b['world']
                    or (trial['field']=='pressure')!=(i%4>=2)
                    or [a['move'],b['move']]!=list(map(digest,root['moves']))
                    or pair!=[int(r['winner']==root['hero']) for r in (a,b)]):
                raise ValueError('Incorrect trial binding')
    output.mkdir(exist_ok=True,parents=True)
    freeze(output/'source.json',cfg)
    return challenge(rows,131003000,128,output)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    print(json.dumps(run(**vars(p.parse_args())),indent=2))
