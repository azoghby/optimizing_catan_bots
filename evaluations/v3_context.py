"""Walk-forward choice between whole policies on completed matched panels only."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
from catanatron.models.enums import RESOURCES
from .hexbridge.position import Geometry
from .v3_arena import outcome
from .v3_integrity import initial, ref
from .v3_loop import digest, freeze
from .v3_panel import CONTROL
from .v3_market_report import read


KEYS = ['intercept','city_vs_road','scarcity','concentration','rich_sites']


def features(terrain):
    """No current buildings, robber position, seat IDs or action records."""
    pips = Counter()
    for tile in terrain.land_tiles.values():
        if tile.resource:
            pips[tile.resource] += 6 - abs(7-tile.number)
    wood,brick,sheep,wheat,ore = (pips[r] for r in RESOURCES)
    total = sum(pips.values())
    if len(pips)!=5 or not total:
        raise ValueError('Expected five producing resources')
    rich = sum(sum(income.values())*36 >= 10-1e-8 for income in terrain.node_production.values())
    return [1.,(ore+wheat-wood-brick)/8, (min(pips.values())-7)/2,
            (sum((p-total/5)**2 for p in pips.values())-50)/50,(rich-6)/4]


def collect(parent):
    config = json.loads((parent/'manifest.json').read_text())
    names = config['policies']
    folders = [parent/name for name in names[1:]]
    if (not folders or names[0]!=CONTROL or len(names)!=len(set(names)) or
            not 131000000<=config['start']<132000000 or config['count']!=128
            or (parent/'SOURCE_DRIFT').exists() or list((parent/'games').glob('*.failure'))
            or not all((folder/'report.json').exists() for folder in folders)):
        raise ValueError('Require a clean completed 128-board exploratory panel')
    rows = []
    for folder in folders:
        manifest,_,pairs = read(folder)
        if manifest!=dict(config,policies=[CONTROL,folder.name],shared_control=True):
            raise ValueError('Policy provenance mismatch')
        for i,pair in enumerate(pairs):
            left,right = (pair['games'][n] for n in manifest['policies'])
            if i==len(rows):
                raw = ref.convert_state_field_names(ref.to_json(initial(left['seed'])))['board']
                rows.append(dict(board=digest_raw(raw),x=features(Geometry(raw).map),
                                 control=left['actions_sha256'], wins={CONTROL:outcome(left)}))
            row = rows[i]
            if (row['board']!=left['board_id'] or row['board']!=right['board_id'] or
                    row['control']!=left['actions_sha256'] or row['wins'][CONTROL]!=outcome(left)):
                raise ValueError('Missing common control')
            row['wins'][folder.name] = outcome(right)
    return config,rows


def digest_raw(board):
    from hashlib import sha256
    return sha256(json.dumps(board,sort_keys=True).encode()).hexdigest()


def fit(rows,names):
    if (not rows or len({r['board'] for r in rows})!=len(rows) or names[0]!=CONTROL
            or any(set(r['wins'])!=set(names) for r in rows)):
        raise ValueError('Missing, duplicated or inconsistent boards')
    x = np.asarray([row['x'] for row in rows],float)
    y = np.asarray([[row['wins'][name] for name in names] for row in rows],float)
    if (x.shape!=(len(rows),len(KEYS)) or not np.isfinite(x).all() or
            not (x[:,0]==1).all() or not np.isin(y,[0,1]).all()):
        raise ValueError('Invalid observations')
    weights = np.linalg.solve(x.T@x + np.diag([64]+[256]*(len(KEYS)-1)),x.T@(y-y[:,:1]))
    return dict(names=names,features=KEYS,weights=weights.T.tolist(),threshold=.025,
                train=len(rows),training_digest=digest(rows),fixed=names[int(y.sum(axis=0).argmax())])


def choose(model,x):
    if model['features']!=KEYS or len(x)!=len(KEYS):
        raise ValueError('Feature mismatch')
    predicted = np.array(model['weights'])@x
    return model['names'][int(predicted.argmax())] if predicted.max()>model['threshold'] else CONTROL


def walk(rows,names,target):
    if len(rows)!=128 or len({r['board'] for r in rows})!=128:
        raise ValueError('Require distinct 128 boards')
    results = []
    for i in range(32,129,32):
        model = fit(rows[:i],names)
        freeze(target/f'context-{i}.json',model)
        for row in rows[i:i+32]:
            name = choose(model,row['x'])
            wins = row['wins']
            results.append(dict(board=row['board'],train=i,pick=name,reference=wins[CONTROL],
                                selected=wins[name],fixed=wins[model['fixed']]))
    freeze(target/'predictions.json',results)
    def compare(other):
        delta = np.asarray([r['selected']-r[other] for r in results])
        # Balanced 16-cell layout repeats twice per forward block.
        cells = delta.reshape(3,2,16).transpose(0,2,1).reshape(-1,2)
        rng = np.random.default_rng(301)
        boot = sum(rng.choice(c,(5000,2)).sum(axis=1) for c in cells)/len(delta)
        return dict(gain=int(sum(delta>0)),loss=int(sum(delta<0)),delta_pp=float(100*delta.mean()),
                    interval_pp=(100*np.quantile(boot,[.025,.975])).tolist() if np.any(delta) else None)
    return dict(boards=len(results),chosen=dict(Counter(r['pick'] for r in results)),
                wins={k:sum(r[k] for r in results) for k in ('reference','selected','fixed')},
                versus_incumbent=compare('reference'),versus_rolling_winner=compare('fixed'))


def run(parent,target):
    config,rows = collect(parent)
    target.mkdir(parents=True,exist_ok=True)
    freeze(target/'source.json',dict(panel=config,training_rows=digest(rows)))
    result = walk(rows,config['policies'],target)
    freeze(target/'result.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('parent',type=Path)
    p.add_argument('target',type=Path)
    print(json.dumps(run(**vars(p.parse_args())),indent=2))
