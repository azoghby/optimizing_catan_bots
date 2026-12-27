"""Matched sixth-turn pip direction on ten completed exploratory screens."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .v3_panel import validate
from .v3_production import layout, sixth
from .v3_results import extract, read

PANELS = ('panel1', 'learning128', 'panel2', 'trade256', 'panel3', 'panel4',
          'pressure96', 'city192', 'supplier192', 'strategy192')
MANIFESTS = '0218086f4a6f38a9aa513aa27787618d563abf5d68f48eeb9cd3389668f1184d'
METRICS = ('higher_net', 'higher_share_flips', 'increase_net', 'decrease_net',
           'overall_net', 'mean_pips')


class Difference(NamedTuple):
    policy: str
    pips: int
    win: int
    draws: int
    setup: int
    signature: str


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def archive(root=Path('.local/v3')):
    sources = [read(root / name / 'manifest.json') for name in PANELS]
    if digest(sources) != MANIFESTS:
        raise ValueError('changed screening sources')
    boards = []
    for name, cfg in zip(PANELS, sources, strict=True):
        folder = root / name
        panel = extract(folder)
        if panel['source'] != cfg:
            raise ValueError('changed manifest')
        control, *trials = cfg['policies']
        shared = (folder / 'games').is_dir()
        signatures = {a: sha256() for a in cfg['policies']}
        for seed in range(cfg['start'], cfg['start'] + cfg['count']):
            games = {}
            for trial in trials:
                pair = read((folder / trial if shared else folder) / f'{seed}.json')['games']
                if games and games[control] != pair[control]:
                    raise ValueError('changed control')
                games.update(pair)
            board = layout(seed, games[control]['board_id'])
            rows, wins = {}, {}
            for a, g in games.items():
                validate(g)
                if 'trace_sha256' in g and digest(g['trace']) != g['trace_sha256']:
                    raise ValueError('damaged trace')
                signatures[a].update(g['actions_sha256'].encode())
                rows[a] = sixth(board, g)
                wins[a] = int(g['winner'] == g['hero'])
            if not all(rows.values()):
                raise ValueError('incomplete sixth-turn match')
            base = rows[control]
            boards.append((name, seed, [
                Difference(a, rows[a]['total'] - base['total'], wins[a] - wins[control],
                           rows[a]['dev_buys'] - base['dev_buys'], rows[a]['start'] - base['start'],
                           games[a]['actions_sha256']) for a in trials]))
        if any(h.hexdigest() != panel['arms'][a]['actions'] for a, h in signatures.items()):
            raise ValueError('changed action ledger')
    return boards


def study(boards, keep=lambda d: True, *, unique=False, replicates=5000):
    """One unit per board divided among qualifying arms, then condition via ratios."""
    groups, counts, seen = defaultdict(list), Counter(), set()
    active = 0
    for name, seed, diffs in boards:
        if seed in seen:
            raise ValueError('overlapping boards')
        seen.add(seed)
        if unique:
            diffs = {d.signature: d for d in diffs}.values()
        pairs = [(d.pips, d.win) for d in diffs if keep(d)]
        if not pairs:
            continue
        counts.update((np.sign(x), y) for x, y in pairs)
        active += any(x for x, _ in pairs)
        groups[name].append(np.mean([
            [x != 0, np.sign(x)*y, abs(y)*(x != 0), x > 0, y*(x > 0), x < 0, y*(x < 0), y, x]
            for x, y in pairs], axis=0))
    n = sum(map(len, groups.values()))
    if not n:
        raise ValueError('no boards')

    def metrics(values):
        changed, aligned, flips, up, up_wins, down, down_wins, wins, pips = values.T
        with np.errstate(invalid='ignore'):
            return np.array([aligned/changed, .5 + .5*aligned/flips, up_wins/up, down_wins/down,
                             wins/n, pips/n]).T

    rng = np.random.default_rng(922)
    samples = np.zeros((replicates, 9))
    for group in groups.values():
        rows = np.array(group)
        for start in range(0, replicates, 500):
            batch = samples[start:start+500]
            batch += rows[rng.integers(len(rows), size=(len(batch), len(rows)))].sum(axis=1)
    estimate = metrics(np.concatenate(list(groups.values())).sum(axis=0))
    # Undefined conditional rates stay undefined, including sparse bootstrap bounds.
    result = np.vstack([estimate, np.quantile(metrics(samples), [.025, .975], axis=0)]).T
    rates = {key: [round(x, 6) if np.isfinite(x) else None for x in vals]
             for key, vals in zip(METRICS, result, strict=True)}
    raw = [[counts[i, j] for j in (-1, 0, 1)] for i in (-1, 0, 1)]
    return dict(boards=n, active=active, comparisons=sum(counts.values()), raw=raw, rates=rates)


def report(boards):
    sites = {'v3draft', 'v3yield_site', 'v3builder', 'v3select', 'v3snake'}
    savers = {'v3expand', 'v3expand2', 'v3patient', 'v3hold', 'v3city', 'v3sequence',
              'v3points', 'v3strategy', 'v3repeat'}
    return dict(all=study(boards),
                native=study([b for b in boards if b[0] not in ('learning128', 'pressure96')]),
                unique=study(boards, unique=True),
                same_setup_pips=study(boards, lambda d: not d.setup),
                site=study(boards, lambda d: d.policy in sites),
                savers=study(boards, lambda d: d.policy in savers),
                large=study(boards, lambda d: abs(d.pips) >= 5),
                fewer_draws=study(boards, lambda d: d.draws < 0))


if __name__ == '__main__':
    print(json.dumps(report(archive()), allow_nan=False, indent=2))
