"""Read only the completed adapt64 screen. Run python -m evaluations.v3_adapt_analysis.

Paired bootstrap differences use one row per board. Density buckets and
flip categories are descriptive post-treatment summaries. The archive
does not store per-offer terms and therefore cannot estimate parity rates.
"""
from collections import defaultdict
import json
from pathlib import Path
from math import comb

import numpy as np

from .v3_market_report import measures, read

ARMS = ('auctionv22', 'v3adapt')
FIELDS = ('normal', 'mixed', 'resistant', 'novel')
STYLES = ('premium', 'cautious', 'reluctant', 'normal')
METRICS = ('wins_pct', 'offers', 'own_deals', 'own_yield_pct', 'all_deals', 'net_per_deal',
           'net_cards', 'bank_cards', 'rival_density', 'turns')


def metrics(game):
    row = measures(game)
    if not row['hero_turns'] or row['own_deals_per_offer'] is None or row['net_cards_per_deal'] is None:
        raise ValueError('This fixed screen requires an active turn, offer and deal on every board')
    return np.array([100. * (game['hero'] == game['winner']), row['offers_per_hero_turn'],
                     row['own_deals_per_hero_turn'], 100. * row['own_deals_per_offer'],
                     row['hero_deals_per_turn'], row['net_cards_per_deal'],
                     row['net_cards'], row['bank_cards'],
                     row['table_deals_per_turn'] - row['hero_deals_per_turn'], row['turns']])


def partition(rows):
    """Balance the two density groups within lineup, without favoring either arm."""
    cells = defaultdict(list)
    for i, row in enumerate(rows):
        seed, _, field = row['key']
        density = row['values'][:, METRICS.index('rival_density')].mean()
        cells[field].append((density, seed, i))
    groups = {'low': [], 'high': []}
    for entries in cells.values():
        if len(entries) % 2:
            raise ValueError('Even field counts required')
        for rank, (_, _, index) in enumerate(sorted(entries)):
            groups['low' if rank < len(entries)//2 else 'high'].append(index)
    return groups


def resample(rows, indices, rng, repeats=10000, by_seat=True):
    """Sample board indices, preserving within-pair covariance and lineup counts."""
    strata = defaultdict(list)
    for i in indices:
        _, seat, field = rows[i]['key']
        strata[field, seat if by_seat else None].append(i)
    if not strata or min(map(len, strata.values())) < 2:
        raise ValueError('Insufficient independent boards within a stratum')
    return np.column_stack([rng.choice(cell, size=(repeats, len(cell))) for cell in strata.values()])


def census(values):
    """Full board pairs include ties in outcomes and unchanged transaction counts."""
    diff = values[:, 1] - values[:, 0]
    plus, minus = (diff[:, 0] > 0), (diff[:, 0] < 0)
    return dict(boards=len(values), wins=(values[:, :, 0].sum(axis=0) / 100).astype(int).tolist(),
                gains=int(plus.sum()), losses=int(minus.sum()),
                offer_up=int(sum(diff[:, 1] > 0)), deal_up=int(sum(diff[:, 2] > 0)),
                yield_up_net_down=int(sum((diff[:, 3] > 0) & (diff[:, 5] < 0))))


def direction_test(left, right):
    """Two-sided Fisher test of gain vs loss, conditional on discordance counts."""
    n = left['gains'] + left['losses']
    gains = left['gains'] + right['gains']
    losses = left['losses'] + right['losses']
    if not n or n == gains + losses:
        return None
    def weight(k):
        return comb(gains, k) * comb(losses, n-k)
    observed = weight(left['gains'])
    return sum(weight(k) for k in range(n+1) if weight(k) <= observed) / comb(gains+losses, n)


def mixed_flips(records):
    details = {}
    for row in records:
        if row['key'][2] != 'mixed':
            continue
        games = [row['games'][arm] for arm in ARMS]
        if (games[0]['hero'] == games[0]['winner']) == (games[1]['hero'] == games[1]['winner']):
            continue
        details[row['key'][0]] = []
        for g in games:
            activity = g['market'][g['hero']]
            details[row['key'][0]].append(dict(winner=g['winner'], hero=g['hero'], turns=g['turns'],
                own=activity.get('own_turn', 0), other=activity.get('other_turn', 0),
                net=activity.get('net_cards', 0), dev=g['hero_moves'].get('buyDevCard', 0),
                knights=g['hero_moves'].get('playKnight', 0)))
    return details


def summarize(rows, repeats=10000):
    values = np.stack([r['values'] for r in rows])
    difference = values[:, 1] - values[:, 0]
    groups = {'all': list(range(len(rows)))}
    for field in FIELDS:
        groups[field] = [i for i, r in enumerate(rows) if r['key'][2] == field]
    groups['other'] = [i for i in groups['all'] if i not in groups['mixed']]
    groups.update(partition(rows))
    report, draws = {}, {}
    rng = np.random.default_rng(813)
    for name, indices in groups.items():
        sample = resample(rows, indices, rng, repeats, by_seat=name not in ('high', 'low'))
        draws[name] = difference[sample].mean(axis=1)
        stats = census(values[indices])
        means = values[indices].mean(axis=0)
        bounds = np.percentile(draws[name], [2.5, 97.5], axis=0)
        stats['metrics'] = {metric: np.round([means[0, j], means[1, j],
                                             means[1, j] - means[0, j], *bounds[:, j]], 5).tolist()
                            for j, metric in enumerate(METRICS)}
        report[name] = stats
    for a, b in [('mixed', 'other'), ('high', 'low')]:
        diff = difference[groups[a]].mean(axis=0) - difference[groups[b]].mean(axis=0)
        bounds = np.percentile(draws[a] - draws[b], [2.5, 97.5], axis=0)
        report[a + '_minus_' + b] = {k: np.round([diff[j], *bounds[:, j]], 5).tolist()
                                     for j, k in enumerate(METRICS)}
    report['mixed_direction_p'] = direction_test(report['mixed'], report['other'])
    report['field_seat'] = {}
    for field in FIELDS:
        report['field_seat'][field] = {}
        for seat in range(4):
            ix = [i for i in groups[field] if rows[i]['key'][1] == seat]
            report['field_seat'][field][seat] = census(values[ix])
    return report


def main():
    folder = Path('.local/v3/adapt64')
    manifest, result, records = read(folder)
    if (manifest['start'] != 131001000 or manifest['count'] != 64 or tuple(manifest['fields']) != FIELDS
            or tuple(manifest['policies']) != ARMS
            or manifest['digest'] != '776828f448ce27eabef25cc3b2c96ebf701d2671be5156cfe713c0f6f3d86c33'):
        raise ValueError('Wrong screen or revision')
    rows = [dict(key=p['key'], values=np.stack([metrics(p['games'][a]) for a in ARMS])) for p in records]
    report = summarize(rows)
    if (report['all']['gains'], report['all']['losses']) != (result['gains'], result['losses']):
        raise ValueError('Discordant boards disagree with the saved report')
    report['columns'] = ['control', 'adaptive', 'adaptive minus control', 'lo95', 'hi95']
    report['contrast_columns'] = ['difference in deltas', 'lo95', 'hi95']
    report['missing_mixed_style_by_seat'] = STYLES
    report['mixed_flips'] = mixed_flips(records)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
