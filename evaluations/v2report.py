"""Validate complete pre-registered trial grids, then summarize paired wins."""
import argparse
from collections import Counter
from math import comb
from statistics import mean, median

from .goal_report import ROOT, rows
from .goal_arena import compare


def exact(gained, lost):
    """Exact two-sided McNemar test, conditional on discordant pairs."""
    n = gained + lost
    return min(1., 2 * sum(comb(n, i) for i in range(min(gained, lost) + 1)) / (1 << n))


def load(folder, name, start, count, field):
    data = list(rows(ROOT / folder / (name + '.jsonl')))
    if len(data) != count or len({r["revision"] for r in data}) != 1:
        raise ValueError('Incomplete trial or mixed revisions')
    for i, r in enumerate(data):
        expected = ('normal', 'mixed')[i//4%2] if field == 'vary' else field
        if (r['seed'], r['seat'], r['field'], r['matched'], r['candidate']) != (
                start+i, i%4, expected, True, name):
            raise ValueError(f'Unexpected assignment at index {i}')
        order = ('red', 'blue', 'white', 'orange')  # local.run passes list(PlayerColor)
        if set(r['market']) != set(order) or r['hero'] != order[i % 4]:
            raise ValueError(f'Wrong player or market at index {i}')
        if r['winner'] not in r['market']:
            raise ValueError('Missing outcome')
    return data


def report(folder, start, count, field, names):
    baseline = {}
    groups = {name: load(folder, name, start, count, field) for name in names}
    if len({data[0]['revision'] for data in groups.values()}) != 1:
        raise ValueError('Unmatched revisions')
    for name, data in groups.items():
        wins = {r['seed']: int(r['hero'] == r['winner']) for r in data}
        market = [r['market'][r['hero']] for r in data]
        stats = {key: round(mean(m.get(key, 0) for m in market), 3)
                 for key in ('offers','counters','own_turn','other_turn','net_cards','bank_got','dev_cards_bought')}
        print(name, data[0]['revision'][:8], len(data), sum(wins.values()), stats,
              'median game p95, max ms', median(r['hero_p95_ms'] for r in data),
              max(r['hero_max_ms'] for r in data),
              'under two', sum(r['search'].get('under_two', 0) for r in data))
        for key in ('field', 'seat'):
            print(key, dict(Counter(r[key] for r in data if wins[r['seed']])))
        if not baseline:
            baseline = wins
        else:
            compare(baseline, wins)
            changes = Counter(v - baseline[k] for k, v in wins.items())
            print('two-sided paired p', round(exact(changes[1], changes[-1]), 6))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder')
    p.add_argument('start', type=int)
    p.add_argument('count', type=int)
    p.add_argument('field')
    p.add_argument('names', nargs='+')
    report(**vars(p.parse_args()))
