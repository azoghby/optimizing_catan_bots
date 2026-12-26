"""Replay discordant boards and audit the V3 promotion protocol.

A legacy ledger can be inspected under its frozen runtime. Only a complete
stamped ledger with per-call fallback telemetry is eligible for promotion.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from importlib import import_module
import json
import os
from pathlib import Path
import re

from . import v3_integrity as integrity
from .v3_arena import FIELDS, checked, fingerprint, grid, opponents, paired, report, save


def load(path):
    return json.loads(path.read_text())


def stamped(trace):
    return sha256(json.dumps(trace, sort_keys=True).encode()).hexdigest()


def _monitor(m, width=None):
    """Raw reasons can overlap. Calls and search requests each count at most once."""
    names = ('moves', 'fallback', 'missing', 'partial_moves', 'under_two', 'forks',
             'offturn', 'early', 'peak', 'over_budget')
    modern = 'fallback_calls' in m or 'worlds' in m
    if modern:
        names += ('fallback_calls', 'worlds', 'requests')
    elif 'requests' in m:
        names += ('requests',)
    if any(type(m.get(k)) != int or m[k] < 0 for k in names):
        raise ValueError('Bad safety counter')
    forks, moves, missing = m['forks'], m['moves'], m['missing']
    requests = m.get('requests', forks)
    expired=m.get('plan_expired',0)
    if (type(expired)!=int or not 0<=expired<=m.get('fallback_calls',0)
            or m['fallback'] != m['early'] + m['under_two'] + m['offturn'] + expired
            or m['under_two'] > forks or m['partial_moves'] > requests
            or requests > forks or bool(requests) != bool(forks)
            or ('requests' in m and requests > moves)
            or bool(missing) != bool(m['partial_moves']) or m['partial_moves'] > missing
            or m['over_budget'] > moves or bool(m['over_budget']) != (m['peak'] >= 1250000)):
        raise ValueError('Inconsistent search telemetry')
    if modern:
        if (not m['offturn'] <= m['fallback_calls'] <= min(moves, m['fallback'])
                or bool(m['fallback_calls']) != bool(m['fallback'])
                or (width is not None and m['worlds'] != width)):
            raise ValueError('Inconsistent fallback calls or search width')
        width = m['worlds']
    if width is not None:
        # Each under-two fork completed at most one world, each other at least two.
        completed = width * forks - missing
        if ((forks and not width) or completed < 2 * (forks - m['under_two'])
                or missing < max(0, width - 1) * m['under_two']):
            raise ValueError('Impossible completed world count')


def _telemetry(game, width):
    rivals = opponents(game['seed'], game['seat'], game['field'])
    for i, m in enumerate(game['monitors']):
        rival = rivals[i] if isinstance(rivals, tuple) else rivals
        _monitor(m, width if i == game['seat'] else getattr(rival, 'worlds', 0))
    hero = game['monitors'][game['seat']]
    times = game['us']
    if (not times or any(type(t) != int or t < 0 for t in times)
            or hero['peak'] != max(times) or hero['over_budget'] != sum(t >= 1250000 for t in times)):
        raise ValueError('Wrong latency counters')
    search = game.get('search')
    if not isinstance(search, dict):
        raise ValueError('Missing raw hero search counters')
    expected = dict(forks=hero['forks'], pairs=width * hero['forks'] - hero['missing'],
                    under_two=hero['under_two'], offturn_finish=hero['offturn'])
    if (any(type(search.get(k, 0)) != int or search.get(k, 0) != n for k, n in expected.items())
            or type(search.get('switches', 0)) != int
            or not 0 <= search.get('switches', 0) <= hero['forks'] - hero['under_two']):
        raise ValueError('Raw hero search counts disagree')


def _schema(g):
    traced = 'trace' in g
    modern = 'trace_sha256' in g
    if (traced != ('board_id' in g) or (modern and not traced)
            or any(('worlds' in m) != modern or ('fallback_calls' in m) != modern
                   or (traced and 'requests' not in m) for m in g['monitors'])):
        raise ValueError('Incomplete trace or telemetry schema')
    return 'stamped' if modern else 'trace' if traced else 'digest-only'


def _validate(row, policies, widths, schema):
    board = integrity.board_id(row['key'][0]) if schema != 'digest-only' else None
    for name in policies:
        g = row['games'][name]
        if _schema(g) != schema or not re.fullmatch(r'[0-9a-f]{64}', g.get('actions_sha256') or ''):
            raise ValueError('Mixed ledger versions or missing action digest')
        if board is not None:
            integrity.check_game(g, board)
        if schema == 'stamped' and g['trace_sha256'] != stamped(g['trace']):
            raise ValueError('Stamped trace digest mismatch')
        _telemetry(g, widths[name])
    if board is not None:
        return integrity.divergence(*(row['games'][p] for p in policies))


def _widths(policies):
    return {p: getattr(import_module('evaluations.goal_' + p).Candidate, 'worlds', 0)
            for p in policies}


def _root(folder, config):
    return folder.parent if config.get('shared_control') else folder


def _clean(folder, config):
    if any((p / 'SOURCE_DRIFT').exists() for p in (folder, _root(folder, config))):
        raise ValueError('Quarantined source')
    if config['digest'] != fingerprint():
        raise ValueError('Restore the original sources and models before replay')


def audit(folder):
    if os.getenv('PYTHONHASHSEED') != '0':
        raise ValueError('Use PYTHONHASHSEED=0')
    folder = Path(folder)
    if not (folder / 'report.json').is_file():
        raise ValueError('Incomplete panel')
    config = load(folder / 'manifest.json')
    _clean(folder, config)
    keys = grid(config['start'], config['count'], config['fields'])
    policies = tuple(config['policies'])
    if (len(policies) != 2 or len(set(policies)) != 2 or not all(p.isidentifier() for p in policies)
            or not re.fullmatch(r'[0-9a-f]{40}', config['revision'])
            or type(config.get('cached', False)) != bool
            or type(config.get('shared_control', False)) != bool):
        raise ValueError('Invalid lineage')
    if config.get('shared_control'):
        # Verify parent/child lineage, every sibling's completion and raw game equality.
        integrity.audit(folder)
    if {p.stem for p in folder.glob('*.json') if p.stem.isdecimal()} != {str(k[0]) for k in keys}:
        raise ValueError('Missing or extra board records')
    rows = [load(folder / f'{k[0]}.json') for k in keys]
    summary = report(rows, keys, policies)
    schema = _schema(rows[0]['games'][policies[0]])
    if schema != 'digest-only' and 'cached' not in config:
        raise ValueError('Missing cache setting')
    if schema == 'digest-only':
        # Early snapshots predate the per-submission request counter.
        requests = {'requests' in m for row in rows for g in row['games'].values()
                    for m in g['monitors']}
        if len(requests) != 1:
            raise ValueError('Mixed request counter schemas')
        if requests == {False}:
            for arm in summary['arms'].values():
                for section in ('hero', 'all_seats'):
                    arm[section].pop('requests', None)
    if summary != load(folder / 'report.json'):
        raise ValueError('Report differs from the underlying pairs')
    widths = _widths(policies)
    for row in rows:
        _validate(row, policies, widths, schema)
    return config, keys, policies, rows, summary


def reasons(summary, policies):
    control, trial = (summary['arms'][p] for p in policies)
    problems = []
    if not summary['ci_pp'] or summary['ci_pp'][0] <= 0 or summary['p'] >= .05:
        problems.append('insufficient win evidence')
    if min(summary['fields'].values()) < -3 or sum(v > 0 for v in summary['fields'].values()) < 2:
        problems.append('field regression or narrow gain')
    if min(summary['seats'].values()) < -5:
        problems.append('seat regression')
    p99 = control['latency_ms'][2]
    if trial['latency_ms'][2] > max(p99*1.25, p99+25) or trial['latency_ms'][3] >= 3000:
        problems.append('latency')
    fallback = 'fallback_calls' if 'fallback_calls' in trial['hero'] else 'fallback'
    requests = 'requests' if 'requests' in trial['hero'] else 'forks'
    for key, denom in [('partial_moves', requests), ('under_two', 'forks'),
                       ('early', 'moves'), (fallback, 'moves')]:
        def total(arm):
            return arm['moves'] if denom == 'moves' else arm['hero'][denom]
        a, b = total(control), total(trial)
        if not a or not b:
            if 'no comparable search coverage' not in problems:
                problems.append('no comparable search coverage')
        elif 200 * (trial['hero'][key] * a - control['hero'][key] * b) > a * b:
            problems.append(key)
    return problems


def signature(pair, *, legacy=False):
    """Compare actual turn-stamped payloads, even when stored hashes are unchanged."""
    return {p: (g['actions_sha256'], g['actions'], g['winner'], g['turns'],
                None if legacy else g.get('board_id'),
                None if legacy else stamped(g.get('trace')))
            for p, g in pair['games'].items()}


def verify(folder, workers):
    folder = Path(folder)
    config, keys, policies, rows, summary = audit(folder)
    problems = reasons(summary, policies)
    schema = _schema(rows[0]['games'][policies[0]])
    if schema != 'stamped':
        problems.append('legacy telemetry requires review')
    if schema != 'digest-only' and any(
        (diff := integrity.divergence(*(row['games'][p] for p in policies))) and diff['rival_first']
        for row in rows
    ):
        problems.append('rival diverged first')
    if keys != grid(139000000, 1024, FIELDS) or policies[0] != 'auctionv22' or config.get('shared_control'):
        problems.append('exploratory panel')
    root = _root(folder, config)
    if (any((p/'failures.jsonl').exists() for p in (folder, root))
            or any((root/'games').glob('*.failure'))):
        problems.append('review failure journal')
    by_seed = {row['key'][0]: row for row in rows}
    flips = set(summary['flips'])
    jobs = [(key, policies, config.get('cached', False)) for key in keys if key[0] in flips]
    mismatches, replayed, slow = [], set(), []
    if jobs:
        widths = _widths(policies)
        with ProcessPoolExecutor(workers) as pool:
            for replay in pool.map(paired, jobs):
                i = replay['key'][0]
                if i not in flips or i in replayed or list(replay['key']) != list(by_seed[i]['key']):
                    raise ValueError('Unexpected or duplicate replay')
                replayed.add(i)
                legacy = schema == 'digest-only'
                if signature(replay, legacy=legacy) != signature(by_seed[i], legacy=legacy):
                    mismatches.append(i)
                elif schema == 'stamped':
                    # A matching trace alone cannot establish who occupied the hero seat
                    # or whether the recorded transaction and timing summaries are valid.
                    checked([replay], [tuple(by_seed[i]['key'])], policies)
                    _validate(replay, policies, widths, schema)
                    if max(replay['games'][policies[1]]['us']) >= 3000000:
                        slow.append(i)
    if replayed != flips:
        raise ValueError('Incomplete replay coverage')
    if mismatches:
        problems.append('unstable decisions')
    if slow:
        problems.append('replay latency ceiling')
    _clean(folder, config)
    result = dict(replayed=len(replayed), mismatches=sorted(mismatches), concerns=problems,
                  schema=schema, slow_replays=sorted(slow),
                  soft_limit_counts={p: summary['arms'][p]['hero']['over_budget'] for p in policies},
                  requires_independent_review=True)
    save(folder / 'review.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--workers', type=int, default=1)
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2))
