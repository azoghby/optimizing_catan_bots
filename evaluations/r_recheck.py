"""Replay decisive paired outcomes and detect truncated searches at every seat."""
import argparse
import json
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch

from .goal_arena import play
from .v2report import load, exact


def incomplete(stats, worlds):
    """A two-world minimum alone misses partial four-world evaluations."""
    return stats.get('pairs', 0) != worlds * stats.get('forks', 0)


def replay(row):
    from .hexbridge import local
    seats = []

    class Observed(local.Seat):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            seats.append(self)

    with patch.object(local, 'Seat', Observed):
        result = play(tuple(row[k] for k in ('candidate', 'seed', 'seat', 'field', 'matched')))
    if len(seats) != 4:
        raise ValueError('Expected four monitored seats')
    fields = ('hero', 'winner', 'turns', 'actions', 'counts', 'market', 'hero_moves', 'search')
    return dict(changed=[k for k in fields if result[k] != row[k]],
                partial=[i for i, s in enumerate(seats)
                         if s.search_stats.get('forks') and incomplete(s.search_stats, s.policy.worlds)],
                winner=result['winner'], max_ms=result['hero_max_ms'],
                slow=result['max_seconds'] >= 1.25)


def panels(groups):
    """Keep discovery data separate and reject repeated seeds across fields."""
    seen = set()
    revision = None
    for base, trial in groups:
        for a, b in zip(base, trial, strict=True):
            if a['seed'] in seen:
                raise ValueError('Reused board')
            seen.add(a['seed'])
            if revision is None:
                revision = a['revision']
            if any(x['revision'] != revision for x in (a, b)):
                raise ValueError('Mixed revisions')
            if any(a[k] != b[k] for k in ('seed', 'seat', 'field', 'hero')):
                raise ValueError('Unpaired assignment')
            yield a, b


def replay_pair(pair):
    return replay(pair[0]), replay(pair[1])


def audit(groups, mapper=map):
    gains = losses = total = checked = mismatches = partial = slow = 0
    selected = []
    for a, b in panels(groups):
        total += 1
        delta = int(b['hero'] == b['winner']) - int(a['hero'] == a['winner'])
        gains += delta == 1
        losses += delta == -1
        if delta or any(incomplete(r['search'], 4) or r['max_seconds'] >= 1.25 for r in (a, b)):
            selected.append((a, b))
    reruns = mapper(replay_pair, selected)
    for (a, b), (x, y) in zip(selected, reruns, strict=True):
        checked += 1
        mismatches += int(bool(x['changed'] or y['changed']))
        partial += len(x['partial']) + len(y['partial'])
        slow += int(x['slow'] or y['slow'])
        delta = int(b['hero'] == b['winner']) - int(a['hero'] == a['winner'])
        yield dict(seed=a['seed'], field=a['field'], delta=delta, base=x, trial=y)
    if not total:
        raise ValueError('No trials')
    clean = not (mismatches or partial or slow)
    yield dict(boards=total, gains=gains, losses=losses, checked=checked,
               mismatched_pairs=mismatches, partial_seats=partial, slow_pairs=slow,
               verified=clean, p=exact(gains, losses) if clean else None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--candidate', choices=('rcombined', 'rwealth'), default='rcombined')
    parser.add_argument('--panel', nargs=4, action='append', required=True,
                        metavar=('FOLDER', 'START', 'COUNT', 'FIELD'))
    args = parser.parse_args()
    grids = [[load(folder, name, int(start), int(count), field)
              for name in ('rproof', args.candidate)] for folder, start, count, field in args.panel]
    if os.environ.get('PYTHONHASHSEED') != '0':
        parser.error('Set PYTHONHASHSEED=0 before launching')
    root = Path(__file__).resolve().parents[1]
    if any(not group[0] for group in grids):
        parser.error('Each panel must have completed games')
    list(panels(grids))  # Fail before replaying any incomplete or mixed panel.
    revision = grids[0][0][0]['revision']
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    subprocess.run(['git', 'diff', '--exit-code', '--quiet', revision, '--',
                    'bots', 'evaluations', 'patches',
                    ':(exclude)evaluations/r_recheck.py', ':(exclude)evaluations/goal_auctionv22.py',
                    ':(exclude)evaluations/goal_ranked.py', ':(exclude)evaluations/ranked_cohort.py',
                    ':(exclude)evaluations/r_ranked_audit.py', ':(exclude)evaluations/hexbridge/ladder.py'],
                   cwd=root, check=True)
    print(json.dumps(dict(archive=revision, replay=head, hash_seed=0)), flush=True)
    with ProcessPoolExecutor(args.workers) as pool:
        for record in audit(grids, pool.map):
            print(json.dumps(record), flush=True)
    if not record['verified']:
        raise SystemExit('Review divergent or incomplete replays before interpreting the result')
