"""Economic transfer diagnostics on completed V2.2 controls and public seats.

    OPENBLAS_NUM_THREADS=1 python -m evaluations.v3_shift

Public game bootstrap conditional on fixed nearest local controls. No execution
or continuations. Only starting placements and public actions enter this report.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .goal_v3temper_audit import material
from .hexbridge.position import xyz, TERRAIN, OFFSETS
from .v3_build_report import layout
from .v3_market_report import read, measures
from .v3_panel import validate
from .v3_style import HERO, LEADERS

IDS = {'elite':'3528a2d3fe37ac6b71bf81e28593ad02a13b54bf3561f68ca5e656b57882fa7d',
       'live':'14975df711e60baa2a7a770a10f4125417b8191d6d54bbe52a3eee5a9776338e'}
LOCAL = (('panel1/v3trade',131003000,128),('panel2/v3builder',131005000,128),
         ('trade256',131006000,256))
METRICS = ('settle','city','road','draw','knight','other_dev','bank','fees','deals','net',
           'premium','costly','growth','spend','idle','pre_settle','new_settle','first_growth')
LOCAL_ACTION = dict(buildSettlement='settle',buildCity='city',buildRoad='road',buyDevCard='draw',
                    playKnight='knight',playRoadBuilding='other_dev',playYearOfPlenty='other_dev',
                    playMonopoly='other_dev')
PUBLIC_ACTION = dict(settlementBuilt='settle',cityBuilt='city',roadBuilt='road',devCardBought='draw',
                     knightPlayed='knight',roadBuildingPlayed='other_dev',yearOfPlentyPlayed='other_dev',
                     monopolyPlayed='other_dev')


@dataclass
class Seat:
    game: str
    seat: int
    features: tuple
    turns: np.ndarray


def public_moves(doc):
    order = doc['turnOrder']
    turn = 1
    for e in doc['events']:
        kind,actor = e['type'],e.get('player')
        active = order[(turn-1)%4]
        if kind in ('turnEnded','gameWon'):
            if actor != active or e.get('turnNumber',turn) != turn:
                raise ValueError('Unexpected public turn')
            if kind == 'turnEnded':
                turn += 1
            else:
                yield turn,actor,'end',0
        elif kind == 'tradeExecuted':
            if active not in (actor,e['partner']):
                raise ValueError('Two inactive parties')
            net = sum(e['requesting'].values()) - sum(e['offering'].values())
            yield turn,active,'deal',net if actor==active else -net
        elif kind == 'bankTradeExecuted':
            yield turn,actor,'bank',sum(e['offering'].values())-sum(e['requesting'].values())
        elif kind in PUBLIC_ACTION:
            yield turn,actor,PUBLIC_ACTION[kind],0


def local_moves(game):
    for turn,actor,kind,move in material(game['trace']):
        if kind in LOCAL_ACTION:
            yield turn,actor,LOCAL_ACTION[kind],0
        elif kind == 'confirmTrade':
            _,give,take = move
            yield turn,actor,'deal',sum(take.values())-sum(give.values())
        elif kind == 'tradeWithBank':
            yield turn,actor,'bank',sum(move['offering'].values())-sum(move['requesting'].values())
    yield game['turns'],game['winner'],'end',0


def seats(game, board, order, setup, events):
    if len(order)!=4 or len(set(order))!=4 or [c for c,_ in setup] != list(order)+list(reversed(order)):
        raise ValueError('Unmatched initial settlements')
    starts, pips = defaultdict(Counter), defaultdict(Counter)
    for tile in board['tiles']:
        resource = TERRAIN[tile['terrain']]
        if not resource:
            continue
        for offset in OFFSETS.values():
            n = tuple(a+b for a,b in zip(xyz(tile['hex']),offset))
            starts[n][resource.lower()] += 1
            pips[n][resource.lower()] += 6-abs(7-tile['number'])
    counts = defaultdict(Counter)
    turn = 0
    for turn,c,k,amount in events:
        if c != order[(turn-1)%4]:
            raise ValueError('Wrong active player')
        x = counts[turn]
        if k == 'deal':
            x['deals'] += 1
            x['net'] += amount
            x['premium'] += amount>0
            x['costly'] += amount<0
        elif k == 'bank':
            x['bank'] += 1
            x['fees'] += amount
        else:
            x[k] += 1
    if not counts[turn]['end'] or turn<24:
        raise ValueError('Missing terminal turn or incomplete opening')
    result = {}
    for i,who in enumerate(order):
        a,b = [xyz(v) for c,v in setup if c==who]
        resources = ('wood','brick','sheep','wheat','ore')
        # A unit of distance is one production pip, two per starting-card
        # mismatch and one per turn-order slot. Both initial sites are used.
        features = tuple(pips[a][r]+pips[b][r] for r in resources) + tuple(
            2*starts[b][r] for r in resources) + (i,)
        rows = []
        settled = grew = False
        for j in range(i+1,turn+1,4):
            x = counts[j]
            x['growth'] = x['settle']+x['city']
            x['spend'] = 4*x['settle']+5*x['city']+2*x['road']+3*x['draw']
            x['idle'] = int(not x['spend'])
            x['pre_settle'] = int(not settled)
            x['new_settle'] = int(not settled and bool(x['settle']))
            x['first_growth'] = int(not grew and bool(x['growth']))
            settled |= bool(x['settle'])
            grew |= bool(x['growth'])
            rows.append([x[k] for k in METRICS])
        result[who] = Seat(game,i,features,np.array(rows,dtype=float))
    return result


def collect():
    groups = defaultdict(list)
    ids = set()
    for name,folder in [('live','ladder/live22/replays'),('elite','v3/elite')]:
        included = []
        for path in sorted((Path('.local')/folder).glob('?'*16+'.json')):
            d = json.loads(path.read_text())
            if any(e['type']=='playerLeft' for e in d['events']):
                continue
            if (d['status']!='completed' or d['config']['victoryPoints']!=10 or
                    d['gameId']!=path.stem or path.stem in ids):
                raise ValueError('Public replay mismatch')
            ids.add(path.stem)
            included.append(path.stem)
            setup = [(e['player'],e['vertex']) for e in d['events'] if e['type']=='setupSettlementPlaced']
            b = dict(tiles=[dict(t, hex=t['location']) for t in d['board']['tiles']])
            rows = seats(path.stem,b,d['turnOrder'],setup,public_moves(d))
            for p in d['players']:
                s = rows[p['color']]
                if name=='live':
                    groups['hero' if p['name']==HERO else 'opponents'].append(s)
                elif p['name'] in LEADERS:
                    groups['leaders'].append(s)
                    groups['leader/'+p['name']].append(s)
        if sha256('\n'.join(included).encode()).hexdigest()!=IDS[name]:
            raise ValueError('Unpinned archive')
    layouts = set()
    for folder,start,count in LOCAL:
        path = Path('.local/v3')/folder
        if any((p/'SOURCE_DRIFT').exists() for p in (path,path.parent)):
            raise ValueError('Quarantined comparison')
        cfg,_,pairs = read(path)
        if (cfg['start'],cfg['count'],cfg['policies'][0],cfg['cached']) != (start,count,'auctionv22',True):
            raise ValueError('Wrong control')
        for pair in pairs:
            g = pair['games']['auctionv22']
            validate(g)
            measures(g)
            if g['board_id'] in layouts:
                raise ValueError('Duplicate board')
            layouts.add(g['board_id'])
            order = ('red','blue','white','orange')
            setup = [(c,m['vertex']) for _,c,m in g['trace'] if m['type']=='placeInitialSettlement']
            rows = seats(str(g['seed']),layout(g['seed'],g['board_id']),order,setup,local_moves(g))
            for c,s in rows.items():
                who = 'hero' if c==g['hero'] else 'opponents'
                groups[who+'/all'].append(s)
                groups[who+'/'+g['field']].append(s)
        del pairs
    return groups


def matches(target, source, k=8, stage=False):
    """Exact own turn + nearest distinct games on public setup geometry."""
    matrix = np.array([s.features for s in source])
    for s in target:
        order = np.argsort(abs(matrix-np.array(s.features)).sum(axis=1),kind='stable')
        for j,y in enumerate(s.turns[:18]):
            chosen = {}
            for i in order:
                b = source[i]
                if len(b.turns)>j and (not stage or
                        b.turns[j,METRICS.index('pre_settle')]==y[METRICS.index('pre_settle')]):
                    chosen.setdefault(b.game,b)
                if len(chosen)==k:
                    break
            if len(chosen)==k:
                x = list(chosen.values())
                yield (s.game,j,y,np.mean([b.turns[j] for b in x],axis=0),
                       np.mean([b.features for b in x],axis=0)-s.features)


def aggregate(rows):
    by_game = defaultdict(list)
    for game,j,y,x,d in rows:
        by_game[game].append((y,x,d))
    if not rows:
        return {}
    weights = np.array([len(r) for r in by_game.values()])
    diff = np.array([sum(x-y for y,x,_ in r) for r in by_game.values()])
    samples = np.random.default_rng(665).multinomial(len(weights), np.ones(len(weights))/len(weights),size=3000)
    boot = (samples@diff)/(samples@weights)[:,None]
    target = np.mean([r[2] for r in rows],axis=0)
    local = np.mean([r[3] for r in rows],axis=0)
    stats = np.vstack((target,local,local-target,np.quantile(boot,[.025,.975],axis=0))).T
    return dict(games=len(weights),turns=len(rows),metrics=dict(zip(METRICS,stats.round(4).tolist())),
                balance=np.mean([r[-1] for r in rows],axis=0).round(3).tolist())


def marker(sample):
    # Classify each anonymous seat using its own first six turns only.
    by_status = defaultdict(list)
    for s in sample:
        label = 'few' if s.turns[:6,METRICS.index('deals')].sum() <= 1 else 'many'
        by_status[label].append(s)
    result = {}
    for status, seats in by_status.items():
        later = np.vstack([s.turns[6:12] for s in seats])
        result[status] = dict(seats=len(seats), turns=len(later),
                              rates=dict(zip(METRICS,later.mean(axis=0).round(4).tolist())) if len(later) else None)
    return result


def compare(groups):
    report = {}
    for target in ('leaders','opponents','hero'):
        whom = 'hero' if target=='hero' else 'opponents'
        for field in ('all','normal','mixed','novel','resistant'):
            sample = groups[target]
            rows = list(matches(sample,groups[whom+'/'+field]))
            report[target+'/'+field] = dict(seats=len(sample),available=sum(min(18,len(s.turns)) for s in sample),
                 all=aggregate(rows), opening=aggregate([x for x in rows if x[1]<6]),
                 middle=aggregate([x for x in rows if 6<=x[1]<12]),late=aggregate([x for x in rows if x[1]>=12]))
            if field=='all':
                result = report[target+'/'+field]
                result['stage'] = aggregate(list(matches(sample,groups[whom+'/all'],stage=True)))
                result['early_first'] = aggregate([x for x in rows if x[1]<12])
                result['sensitivity'] = {k:aggregate(list(matches(sample,groups[whom+'/all'],k=int(k))))
                                         for k in ('3','16')}
    report['by_leader'] = {name:aggregate(list(matches(sample,groups['opponents/all'])))
                           for name,sample in groups.items() if name.startswith('leader/')}
    report['marker'] = {name:marker(groups[name]) for name in
                        ('leaders','opponents','hero','opponents/all','hero/all')}
    return report


if __name__ == '__main__':
    print(json.dumps(compare(collect()),indent=2))
