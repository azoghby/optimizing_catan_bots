"""Read completed V3 arena trials locally. No simulations or network calls.

    python -m evaluations.v3_market_report .local/v3/adapt64 .local/v3/retry64
    python -m evaluations.v3_market_report .local/v3/adapt64 --json

Each folder is a separate paired comparison against its manifest control.
Different seed ranges, lineups and revisions are never pooled. Rates give
each board equal weight. Delta is challenger minus control on the same boards.
Undefined denominators are excluded from both arms and coverage is shown.

A table turn is one active player, including the terminal turn before a roll.
Hero workload includes setup and responses on other players' turns. Own deals
include counterprices confirmed by the hero. Own deals per offer is a yield,
not direct acceptance probability. Net cards and deals include both sides of
the turn order. Net cards counts domestic exchanges only. Hero flips are gains
or losses. Neutral pairs include two losses with different opposing winners.
Conditioning on outcomes is descriptive and cannot establish causality.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import fmean

from . import v3_arena as arena


def read(folder):
    """Do not open pair files unless the final report and complete grid exist."""
    folder = Path(folder)
    result = folder / 'report.json'
    if not result.is_file():
        raise ValueError(f'{folder} has no completed report')
    report = json.loads(result.read_text())
    manifest = json.loads((folder / 'manifest.json').read_text())
    if not all(key in manifest for key in ('start', 'count', 'fields', 'policies', 'revision', 'digest')):
        raise ValueError('Expected a V3 paired arena manifest')
    policies = manifest['policies']
    if (len(policies) != 2 or len(set(policies)) != 2 or not all(p.isidentifier() for p in policies)
            or not re.fullmatch('[0-9a-f]{40}', manifest['revision'])
            or not re.fullmatch('[0-9a-f]{64}', manifest['digest'])):
        raise ValueError('Invalid policies or lineage')
    keys = arena.grid(manifest['start'], manifest['count'], manifest['fields'])
    found = {p.stem for p in folder.glob('*.json') if p.stem.isdecimal()}
    if found != {str(k[0]) for k in keys}:
        raise ValueError('Missing or extra board records')
    rows = [json.loads((folder / f'{k[0]}.json').read_text()) for k in keys]
    if arena.report(rows, keys, policies) != report:
        raise ValueError('Final report does not reproduce from paired records')
    return manifest, report, rows


def measures(game):
    """Validate market and action totals independently of the arena win report."""
    hero, seat = game['hero'], game['seat']
    market = game['market']
    own, table = Counter(game['hero_moves']), Counter(game['counts'])
    turns = game['turns']
    if (game['matched'] is not True or type(turns) is not int or turns <= 0
            or turns != table['endTurn'] + 1 or sum(table.values()) != game['actions']
            or sum(own.values()) != len(game['us']) or own - table
            or any(type(v) is not int or v < 0 for counts in (own, table) for v in counts.values())):
        raise ValueError('Inconsistent turn or action counts')
    totals = Counter()
    for entry in market.values():
        for k, value in entry.items():
            if type(value) is not int or (k != 'net_cards' and value < 0):
                raise ValueError('Invalid market count')
        totals.update(entry)
    m = Counter(market[hero])
    for acts, trades in ((own, m), (table, totals)):
        if (trades['offers'] + trades['counters'] != acts['proposeTrade']
                or trades['own_turn'] != acts['confirmTrade']
                or trades['acceptances'] != acts['acceptTrade']):
            raise ValueError('Market and action ledgers disagree')
    if m['bank_got']!=own['tradeWithBank']:
        raise ValueError('Hero imports must match single-card bank moves')
    if totals['net_cards'] or totals['own_turn'] != totals['other_turn']:
        raise ValueError('Domestic exchanges do not balance')
    hero_turns = (turns + 3 - seat) // 4
    deals = m['own_turn'] + m['other_turn']
    return dict(
        turns=turns,
        table_moves_per_turn=game['actions'] / turns,
        table_deals_per_turn=totals['own_turn'] / turns,
        hero_moves_per_turn=len(game['us']) / turns,
        hero_deals_per_turn=deals / turns,
        hero_turns=hero_turns,
        hero_moves_per_hero_turn=len(game['us']) / hero_turns if hero_turns else None,
        offers_per_hero_turn=m['offers'] / hero_turns if hero_turns else None,
        own_deals_per_hero_turn=m['own_turn'] / hero_turns if hero_turns else None,
        own_deals_per_offer=m['own_turn'] / m['offers'] if m['offers'] else None,
        total_deals=deals,
        net_cards=m['net_cards'],
        net_cards_per_deal=m['net_cards'] / deals if deals else None,
        bank_cards=m['bank_got'],
    )


def summarize(rows, policies):
    """Use within-board deltas and retain gain/loss direction for discordant pairs."""
    groups = {k: [] for k in ('all', 'flip', 'gain', 'loss', 'neutral', 'rival_switch')}
    for row in rows:
        base, trial = (row['games'][name] for name in policies)
        delta = arena.outcome(trial) - arena.outcome(base)
        pair = measures(base), measures(trial)
        groups['all'].append(pair)
        groups['flip' if delta else 'neutral'].append(pair)
        if delta:
            groups['gain' if delta > 0 else 'loss'].append(pair)
        elif base['winner'] != trial['winner']:
            groups['rival_switch'].append(pair)
    output = {}
    for name, pairs in groups.items():
        stats = {}
        for metric in pairs[0][0] if pairs else ():
            usable = [(a[metric], b[metric]) for a, b in pairs
                      if a[metric] is not None and b[metric] is not None]
            stats[metric] = dict(
                n=len(usable),
                control=fmean(a for a, _ in usable) if usable else None,
                challenger=fmean(b for _, b in usable) if usable else None,
                delta=fmean(b - a for a, b in usable) if usable else None,
            )
        output[name] = dict(pairs=len(pairs), metrics=stats)
    return output


def analyze(folder):
    manifest, report, rows = read(folder)
    return dict(folder=str(folder), manifest=manifest,
                outcome={k: report[k] for k in ('pairs', 'gains', 'losses', 'delta_pp', 'ci_pp', 'p')},
                groups=summarize(rows, manifest['policies']))


def render(data):
    control, challenger = data['manifest']['policies']
    result = data['outcome']
    print(f"{data['folder']}   {challenger} minus {control}   {result['pairs']} boards"
          f"   +{result['gains']}/-{result['losses']} wins")
    for group, entry in data['groups'].items():
        print(f"\n{group}   {entry['pairs']} boards")
        if not entry['pairs']:
            continue
        print(f"{'board mean':30} {'n':>5} {'control':>10} {'trial':>10} {'delta':>10}")
        for metric, stats in entry['metrics'].items():
            values = ' '.join(f'{stats[k]:10.4f}' if stats[k] is not None else f"{'n/a':>10}"
                              for k in ('control', 'challenger', 'delta'))
            print(f"{metric:30} {stats['n']:5} {values}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('folders', type=Path, nargs='+')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    data = [analyze(folder) for folder in args.folders]
    if args.json:
        print(json.dumps(data, indent=2, allow_nan=False))
    else:
        for entry in data:
            render(entry)


if __name__ == '__main__':
    main()
