"""Challenge a fixed veto and its updating counterpart on later board groups."""
from pathlib import Path
import argparse
import json

from .v3_branch import estimate
from .v3_conditional import fit,score
from .v3_loop import freeze,digest


def read(folder,file):
    return json.loads((folder/file).read_text())


def verify(folder,expected,base,count):
    source=read(folder,'source.json')
    info=source['lineage']
    rows=read(folder,'examples.json')
    pinned={
        131003000:(65,'a0bd88fd43228ea8f28d727c71d00b53e971df144e4ebd06d3a4d7057c4c4b92',
                   'f63363a51dc47424d4f203893fde75ef2292ea75764e36ec14d111b48963f1c3'),
        131006000:(121,'1be9efb45ba0963d82e5d14e45f0218dd146b67480e93fff23624970dbddf829',
                   'b74169b8cf9ac6810e5e427fd13eb73d31146ac2d860a2e98813dfd3b86a670d')}
    if (len(rows),info.get('digest'),info.get('runtime'))!=pinned.get(expected):
        raise ValueError('Unrecognized transfer dataset')
    if ((info['start'],info['count'],source['seed_base'])!=(expected,count,base)
            or source['worlds']!=8 or source['roots']!=len(rows) or source['continuation']!='auctionv22'
            or info['policies']!=['auctionv22','v3trade']
            or not all(expected<=r['board']<expected+count and len(r['results'])==8 for r in rows)
            or [r['board'] for r in rows]!=sorted({r['board'] for r in rows})
            or fit(rows)!=read(folder,'next.json')):
        raise ValueError('Wrong split or changed observations')
    estimate(rows)
    return rows


def challenge(prior, later, output, start=131006000, count=256):
    if (not prior or not later or max(r['board'] for r in prior)>=start or count%32
            or any(not start<=r['board']<start+count for r in later)):
        raise ValueError('Unordered training and challenge boards')
    estimate(prior)
    estimate(later)
    frozen=fit(prior)
    samples={name:[] for name in ('always','incoming','frozen','updating')}
    choices=[]
    for i in range(start,start+count,32):
        model=fit(prior+[r for r in later if r['board']<i])
        freeze(output/f'before-{i}.json',model)
        for r in later:
            if not i<=r['board']<i+32:
                continue
            x=r['x']
            decisions=dict(always=True,incoming=x[0]=='off accept',
                           frozen=score(frozen,x)>frozen['threshold'],
                           updating=score(model,x)>model['threshold'])
            choices.append(dict(board=r['board'],choices=decisions))
            for name,switch in decisions.items():
                samples[name].append(dict(board=r['board'],results=[
                    [a,b if switch else a] for a,b in r['results']]))
    freeze(output/'choices.json',choices)
    freeze(output/'final.json',fit(prior+later))
    stats={}
    for name,rows in samples.items():
        data=estimate(rows)
        stats[name]=dict(data,switches=sum(c['choices'][name] for c in choices),
                         opportunity_delta_pp=data['delta_pp']*len(rows)/count)
    report=dict(training=digest(prior),challenge=digest(later),boards=count,by_policy=stats)
    freeze(output/'results.json',report)
    return report


def run(first,second,output):
    prior=verify(first,131003000,130300000,128)
    later=verify(second,131006000,130400000,256)
    output.mkdir(parents=True,exist_ok=True)
    return challenge(prior,later,output)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('first','second','output'):
        parser.add_argument(key,type=Path)
    print(json.dumps(run(**vars(parser.parse_args())),indent=2))
