"""Freeze the point reference solely on the archived first 128 board prompts.

    PYTHONHASHSEED=0 python -m evaluations.v3_points_audit

    python -m evaluations.v3_points_audit --score .local/v3/plans128

Default mode only reads plans128/roots/<seed>.json and the original freeze.
Explicit --score requires a complete teacher report and never recomputes choices.
Arm 0 buys, arm 1 ends. Denominator includes boards with no eligible action.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic

from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import ActionPrompt, ActionType as T

from . import goal_v3points as policy
from .hexbridge.agent import connected
from .hexbridge.position import Geometry, color
from .v3_loop import freeze, digest
from .v3_branch import estimate
from .v3_arena import FIELDS
from .v3_teacher import MOVES, PANELS

ROOTS = Path('.local/v3/plans128/roots')
DEST = Path('.local/v3/points-fixed.json')
START = 131003000
N = 128
FIXED = 'be553ad445c42f79f5b180987cb16937cddd98c2811afd9bd3974f96e9950bb2'
# Attribution for the original decisions. A subsequent runtime guard changed
# the current file hash. Recheck every decision against the original digest.
ORIGINAL = 'bad6baf3dba5565fdb8b53d45c909716502b153802df56f15684cf250af10851'


def decision(seed,raw):
    name = raw['hero']
    view = raw['view']
    if (raw['index']!=seed-START or raw['moves']!=[{'type':'buyDevCard'},{'type':'endTurn'}]
            or view['currentPlayer']!=name or view['trades'] or view.get('pendingAction')
            or raw['inputs'][0] not in (0,1)):
        raise ValueError('Unexpected prompt')
    hero = color(name)
    game = Geometry(raw['board']).project(view,name,raw['events'])
    state = game.state
    state.current_prompt = ActionPrompt.PLAY_TURN
    board = state.board
    board.buildable_edges_cache[hero] = [e for e in board.buildable_edges(hero)
                                         if connected(board,hero,e)]
    game.playable_actions = actions = generate_playable_actions(state)
    kind = T.BUY_DEVELOPMENT_CARD if raw['inputs'][0] else T.END_TURN
    original = next(a for a in actions if a.action_type==kind)
    start = monotonic()
    result = policy.evaluate(game,hero,actions,original,raw['events'],deadline=start+policy.BUDGET)
    elapsed = monotonic()-start
    if not result or list(result.features)!=raw['inputs'] or result.move not in actions:
        raise ValueError(f'Unreproduced prompt {seed}')
    return dict(board=seed,root=digest(raw),incumbent=int(kind==T.END_TURN),
                points=int(result.move.action_type==T.END_TURN),
                **{k:str(getattr(result,k)) for k in ('save','draw','vp','army')}),elapsed


def audit():
    choices,skipped,times = [],[],[]
    for seed in range(START,START+N):
        entry = json.loads((ROOTS/f'{seed}.json').read_text())
        if entry.pop('checksum')!=digest(entry):
            raise ValueError('Damaged prompt')
        if entry['root'] is None:
            skipped.append(seed)
            continue
        row,elapsed = decision(seed,entry['root'])
        choices.append(row)
        times.append(elapsed)
    if len(choices)!=122:
        raise ValueError('Unexpected eligibility')
    payload = dict(start=START,count=N,skipped=skipped,decisions=choices,
                   policy_sha256=ORIGINAL)
    if digest(payload)!=FIXED:
        raise ValueError('Choices differ from the original freeze')
    print('current implementation',sha256(Path(policy.__file__).read_bytes()).hexdigest())
    freeze(DEST,payload)
    print('digest',digest(payload),'eligible',len(choices),'of',N,'max ms',round(max(times)*1000,2))
    print('incumbent to points',Counter((c['incumbent'],c['points']) for c in choices),
          'army bonus',sum(c['army']!='0' for c in choices))


def paired(fixed, rows):
    """Score each board once per field. Never bootstrap individual worlds."""
    decisions = {d['board']:d for d in fixed['decisions']}
    seeds = sorted(decisions)
    skipped = fixed['skipped']
    if (len(seeds)!=len(fixed['decisions']) or sorted(seeds+skipped)!=list(range(START,START+N))
            or sorted(r['board'] for r in rows)!=seeds):
        raise ValueError('Incomplete or duplicated boards')
    by_field = {'all':[], 'native':[], 'pressure':[], **{k:[] for k in FIELDS}}
    changes = Counter()
    for row in sorted(rows,key=lambda r:r['board']):
        seed = row['board']
        decision = decisions[seed]
        old,new = decision['incumbent'],decision['points']
        if (row['root']!=decision['root'] or row['x'][0]!=1-old
                or old not in (0,1) or new not in (0,1) or len(row['results'])!=8):
            raise ValueError('Frozen prompt mismatch')
        seq = [[world[old],world[new]] for world in row['results']]
        field = FIELDS[((seed-START)//4)%len(FIELDS)]
        native = [v for i,v in enumerate(seq) if i%4<2]
        pressure = [v for i,v in enumerate(seq) if i%4>=2]
        for label,sample in [('all',seq),('native',native),('pressure',pressure),(field,native)]:
            by_field[label].append(dict(board=seed,results=sample))
            changes[label] += int(old!=new)
    output = {}
    for name,sample in by_field.items():
        if not sample:
            continue
        stats = estimate(sample)
        count = N//len(FIELDS) if name in FIELDS else N
        stats.update(switches=changes[name],all_boards=count,all_board_pp=stats['delta_pp']*len(sample)/count)
        # Zero treatment effect on ineligible boards. No invented absolute wins.
        missing = sorted(set(range(START,START+N))-set(seeds))
        if name in FIELDS:
            missing = [b for b in missing if FIELDS[((b-START)//4)%len(FIELDS)]==name]
        zeros = [dict(board=b,results=[[0,0]]*len(sample[0]['results'])) for b in missing]
        stats['all_board_interval_pp'] = estimate(sorted(sample+zeros,key=lambda r:r['board']))['interval_pp']
        output[name] = stats
    return output


def verify_trial(trial, root, row, i):
    seed = row['board']
    name = FIELDS[((seed-START)//4)%len(FIELDS)] if i%4<2 else 'pressure'
    a,b = trial['results']
    if (trial['board']!=seed or trial['world']!=i or trial['field']!=name
            or trial['seed']!=PANELS[START][1]+(seed-START)*100+i
            or trial['source']!=row['root'] or not a['world'] or a['world']!=b['world']
            or [a['move'],b['move']]!=list(map(digest,MOVES))
            or any(r['winner'] not in root['view']['turnOrder'] or
                   r['won']!=int(r['winner']==root['hero']) for r in (a,b))
            or row['results'][i]!=[a['won'],b['won']]):
        raise ValueError('Unpaired, mislabeled or wrong-field continuation')


def score(folder):
    folder = Path(folder)
    if (not (folder/'report.json').is_file() or (folder/'SOURCE_DRIFT').exists()
            or (folder/'failures.jsonl').exists()):
        raise ValueError('Require completed teacher report without drift or failures')
    fixed = json.loads(DEST.read_text())
    if digest(fixed)!=FIXED:
        raise ValueError('Unrecognized points freeze')
    def read(name):
        return json.loads((folder/name).read_text())
    cfg = read('manifest.json')
    raw = cfg['source']
    if (cfg['keys']!=list(policy.KEYS) or cfg['limit'] is not None or cfg['worlds']!=8
            or (raw['start'],raw['count'],cfg['base'])!=(START,N,PANELS[START][1])
            or tuple(raw['fields'])!=FIELDS or raw['policies'][0]!='auctionv22' or not raw['cached']):
        raise ValueError('Incorrect teacher source')
    expected = {str(d['board']):d['root'] for d in fixed['decisions']}
    if read('roots.json')!=expected:
        raise ValueError('Changed prompt index')
    rows = read('labels.json')
    if read('report.json')!=estimate(rows):
        raise ValueError('Teacher report does not reproduce')
    stats = paired(fixed,rows)
    for row in rows:
        seed = row['board']
        entry = read(f'roots/{seed}.json')
        check = entry.pop('checksum')
        root = entry['root']
        if (digest(entry)!=check or digest(root)!=row['root'] or root['inputs']!=row['x']
                or root['index']!=seed-START or root['moves']!=list(MOVES)):
            raise ValueError('Changed teacher prompt')
        for i in range(8):
            verify_trial(read(f'{seed}/{i}.json'),root,row,i)
    return dict(freeze=FIXED, wins_order=['incumbent','points'], groups=stats)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--score',type=Path,help='Completed teacher archive only')
    args = parser.parse_args()
    if args.score is not None:
        print(json.dumps(score(args.score),indent=2,allow_nan=False))
    else:
        audit()
