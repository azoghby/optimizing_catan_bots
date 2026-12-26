"""Check whether a finished pressure field resembles the pinned public economy.

    OPENBLAS_NUM_THREADS=1 python -m evaluations.v3_pressure_eval --pressure .local/v3/pressure96
    OPENBLAS_NUM_THREADS=1 python -m evaluations.v3_pressure_eval --pressure PATH --json

Requires the local OpenHex research environment and the archives in V3_SHIFT.md.
The command is read-only. Both arms must verify. Use only the V2.2 control
for calibration so the challenger and shared boards never enter twice.

Match the five archived leaders and the actual opponents of ranked V2.2
separately. Each public seat-turn is rematched in each local pool using
v3_shift.matches (eight distinct boards, same own turn, nearest initial pips,
second-site grant and seat). Use intersection support within each comparison.
Native is the pooled historical four-field control, not an equal field mean.
The second analysis additionally matches prior paid settlement status.
First-six-turn liquidity splits are descriptive, including other players'
behavior and stock, and are never inputs to a policy.

Metric arrays are [public, local, local minus public, lower, upper]. Intervals
resample whole public games conditional on fixed local neighbors. They ignore
local match uncertainty and dependence from recurring bots. Gaps are signed
except absolute_error_change, where negative means closer to that public group.
Rates per active turn include turns without purchases. Net counts domestic
cards received minus paid on that seat's own turn only. Late turns condition
on survival. These selected archives provide no causal or win-strength claim.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from . import v3_shift as shift
from .v3_arena import FIELDS
from .v3_panel import CONTROL

ORDER = ('red', 'blue', 'white', 'orange')
RATES = ('draw', 'knight', 'deals', 'net', 'bank', 'growth', 'road', 'spend')
PHASES = {'all': (0,18), 'opening': (0,6), 'middle': (6,12), 'late': (12,18)}


def validate_trace(game):
    shift.validate(game)
    shift.measures(game)
    trace = game['trace']
    digest = sha256(json.dumps(trace, sort_keys=True).encode()).hexdigest()
    if game.get('trace_sha256', digest) != digest:
        raise ValueError('Trace digest mismatch')
    if (Counter(m['type'] for _,_,m in trace) != game['counts'] or
            Counter(m['type'] for _,c,m in trace if c==game['hero']) != game['hero_moves']):
        raise ValueError('Trace and action totals disagree')
    turn = trace[0][0]
    roads = 0
    for t,actor,m in trace:
        if t != turn or actor not in ORDER or (roads<8 and t not in (0,1)):
            raise ValueError('Inconsistent turn sequence')
        if m['type']=='placeInitialRoad':
            roads += 1
            if roads==8:
                turn = 1
        elif m['type']=='endTurn':
            turn += 1
    if turn!=game['turns'] or roads!=8:
        raise ValueError('Incomplete setup or turn count')


def controls(folder, *, fields=('pressure',)):
    """The fields argument supports local fixture checks, never a CLI override."""
    folder = Path(folder)
    if any((p/'SOURCE_DRIFT').exists() for p in (folder,folder.parent)):
        raise ValueError('Quarantined comparison')
    cfg,_,pairs = shift.read(folder)
    if tuple(cfg['fields'])!=fields or cfg['policies'][0]!=CONTROL:
        raise ValueError('Require matching field and Auction V2.2 control')
    result = []
    for pair in pairs:
        for game in pair['games'].values():
            validate_trace(game)
        game = pair['games'][CONTROL]
        board = shift.layout(game['seed'],game['board_id'])
        setup = [(c,m['vertex']) for _,c,m in game['trace'] if m['type']=='placeInitialSettlement']
        rows = shift.seats(str(game['seed']), board, ORDER, setup, shift.local_moves(game))
        result.extend(s for c,s in rows.items() if c!=game['hero'])
    return cfg,result


def indexed(sample, source, stage=False):
    rows = {}
    for seat in sample:
        for row in shift.matches([seat],source,stage=stage):
            key = (seat.game,seat.seat,row[1])
            if key in rows:
                raise ValueError('Duplicate target seat-turn')
            rows[key] = row
    return rows


def compare(sample, pools, stage=False):
    by_pool = {label:indexed(sample, seats, stage) for label,seats in pools.items()}
    common = sorted(set.intersection(*(set(rows) for rows in by_pool.values())))
    output = {}
    for phase,(lo,hi) in PHASES.items():
        eligible = sum(max(0,min(len(s.turns),hi)-lo) for s in sample)
        keys = [k for k in common if lo<=k[2]<hi]
        item = dict(eligible=eligible,turns=len(keys),seats=len({k[:2] for k in keys}),
                    games=len({k[0] for k in keys}))
        if keys:
            item['rates'] = {label:shift.aggregate([rows[k] for k in keys])
                             for label,rows in by_pool.items()}
            rates = item['rates']
            item['absolute_error_change'] = {
                m:round(abs(rates['pressure']['metrics'][m][2])-abs(rates['native']['metrics'][m][2]),4)
                for m in shift.METRICS}
        output[phase] = item
    return output


def analyze(folder):
    cfg,pressure = controls(folder)
    groups = shift.collect()
    pools = dict(native=groups['opponents/all'], pressure=pressure)
    if {s.game for s in pressure} & {s.game for s in pools['native']}:
        raise ValueError('Overlapping pressure and native control seeds')
    for name in FIELDS:
        pools[name] = groups['opponents/'+name]
    out = dict(manifest=cfg, local_seats={name:len(group) for name,group in pools.items()})
    for cohort in ('leaders','opponents'):
        target = groups[cohort]
        out[cohort] = dict(seats=len(target), standard=compare(target,pools),
                           settlement=compare(target,pools,stage=True))
    out['early_activity'] = {name:shift.marker(sample) for name,sample in
                             {**pools,'leaders':groups['leaders'],'opponents':groups['opponents']}.items()}
    return out


def render(report):
    print('Per own turn. Net is active domestic cards received minus paid.')
    for cohort in ('leaders','opponents'):
        for check in ('standard','settlement'):
            for phase,item in report[cohort][check].items():
                print(f"\n{cohort} {check} {phase}   {item['turns']}/{item['eligible']} turns"
                      f"   {item['seats']} seats   {item['games']} games")
                if not item['turns']:
                    continue
                print(' '*12 + ''.join(f'{m:>9}' for m in RATES))
                for label in ('public','native','pressure',*FIELDS):
                    rates = item['rates']['native' if label=='public' else label]['metrics']
                    print(f'{label:12}' + ''.join(f"{rates[m][int(label!='public')]:9.3f}" for m in RATES))
                print('change |err|' + ''.join(f"{item['absolute_error_change'][m]:9.3f}" for m in RATES))
    print('\nNegative change means closer. Selected games and surviving turns only.')
    print('JSON includes public-game conditional intervals and early activity splits. No win inference.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pressure',type=Path,required=True)
    parser.add_argument('--json',action='store_true')
    args = parser.parse_args()
    report = analyze(args.pressure)
    if args.json:
        print(json.dumps(report,indent=2,allow_nan=False))
    else:
        render(report)
