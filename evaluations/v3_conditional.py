"""Learn a veto on earlier paired interventions. Never read the actual game winner as a label."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from .v3_branch import estimate
from .v3_loop import digest, freeze
from .v3_restore import Archive
from .v3_trade_cases import assess

KEYS = ('channel', 'visible', 'rival_access', 'own_access')


def features(info):
    return [info['channel'], 'six' if info['vp'] == 6 else 'higher',
            str(info['rival_any'] > 0), str(info['own_build'] or info['own_draw'])]


def fit(training):
    if not training or len({r['board'] for r in training}) != len(training):
        raise ValueError('Require distinct training boards')
    groups = [defaultdict(list) for _ in KEYS]
    total = 0.
    for row in training:
        delta = sum(b-a for a,b in row['results']) / len(row['results'])
        total += delta
        for group, key in zip(groups, row['x'], strict=True):
            group[key].append(delta)
    prior = total / (len(training)+16)
    return dict(schema=list(KEYS), boards=len(training), training=digest(training),
                global_mean=prior, threshold=.025,
                means=[{key:(sum(vals)+12*prior)/(len(vals)+12)
                        for key,vals in g.items()} for g in groups])


def score(model, x):
    return sum(g.get(k,model['global_mean']) for g,k in zip(model['means'],x,strict=True))/len(KEYS)


def cycle(rows, start, count, output):
    if count%32 or count<64 or len({r['board'] for r in rows}) != len(rows):
        raise ValueError('Require unique boards and complete blocks')
    if any(not start<=r['board']<start+count or len(r['results'])!=8 for r in rows):
        raise ValueError('Invalid board or world count')
    estimate(rows)
    rows=sorted(rows,key=lambda r:r['board'])
    learned, fixed, predictions = [], [], []
    for cutoff in range(start+32,start+count,32):
        model=fit([r for r in rows if r['board']<cutoff])
        freeze(output/f'fit-{cutoff}.json',model)
        for r in rows:
            if not cutoff<=r['board']<cutoff+32:
                continue
            p=score(model,r['x'])
            switch=p>model['threshold']
            predictions.append(dict(board=r['board'],prediction=p,switch=switch))
            fixed.append(r)
            learned.append(r if switch else dict(r,results=[[a,a] for a,_ in r['results']]))
    freeze(output/'predictions.json',predictions)
    freeze(output/'next.json',fit(rows))
    report=dict(switches=sum(p['switch'] for p in predictions),
                eligible=len(fixed), evaluated=count-32)
    for name, sample in [('always',fixed),('learned',learned)]:
        if sample:
            result=estimate(sample)
            result['all_board_delta_pp']=result['delta_pp']*len(sample)/(count-32)
            report[name]=result
    freeze(output/'summary.json',report)
    return report


def run(source, futures, output):
    def read(path):
        return json.loads(path.read_text())
    config=read(futures/'manifest.json')
    info=config['lineage']
    if (info['policies']!=['auctionv22','v3trade'] or config['worlds']!=8
            or info['start']<131000000 or info['start']+info['count']>132000000
            or (futures/'SOURCE_DRIFT').exists()
            or read(source/'manifest.json')['digest']!=info['digest']):
        raise ValueError('Invalid development panel')
    archive=Archive(source)
    if any(archive.lineage[k]!=info[k] for k in ('start','count','revision','digest')):
        raise ValueError('Wrong panel')
    labels=read(futures/'labels.json')
    if ([r['board'] for r in labels]!=sorted(archive.steps)
            or estimate(labels)!=read(futures/'report.json')['all']):
        raise ValueError('Missing or inconsistent outcomes')
    rows=[]
    for record in labels:
        board=record['board']
        root=archive.decision(board,record['step'])
        if digest([root.board,root.view,root.events,root.moves])!=record['source']:
            raise ValueError('Root changed')
        data=assess(root)
        for i,pair in enumerate(record['results']):
            raw=read(futures/str(board)/f'{i}.json')
            if (raw['seed']!=config['seed_base']+100*root.index+i
                    or pair!=[int(r['winner']==root.hero) for r in raw['results']]):
                raise ValueError('Inconsistent label')
        rows.append(dict(board=board,x=features(data),results=record['results']))
    output.mkdir(exist_ok=True,parents=True)
    freeze(output/'source.json',config)
    freeze(output/'examples.json',rows)
    return cycle(rows,info['start'],info['count'],output)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('source','futures','output'):
        parser.add_argument(name,type=Path)
    print(json.dumps(run(**vars(parser.parse_args())),indent=2))
