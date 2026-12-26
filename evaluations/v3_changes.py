"""Describe a finished v3_panel comparison, never the raw games directory.

    python -m evaluations.v3_changes .local/v3/panel1/CHALLENGER [--cases]

The JSON output gives counts for every matched board, then first differences
by hero seat, field, action transition, changed prices and same-turn events.
Prices are given and received by the actor whose decision changed. A later
purchase is temporal evidence only. Trace actions cannot prove that the bank
card was necessary. Outcome strata are exploratory, never promotion tests.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from . import v3_market_report as market
from . import v3_panel as panel


PURCHASES = ('buyDevCard', 'buildRoad', 'buildCity', 'buildSettlement')


def read(folder):
    """Preflight final artifacts before opening pairs, then reproduce both reports."""
    folder = Path(folder)
    if any((f / 'SOURCE_DRIFT').exists() for f in (folder, folder.parent)):
        raise ValueError('Quarantined panel')
    for name in ('manifest.json', 'changes.json', 'report.json'):
        if not (folder / name).is_file():
            raise ValueError('Missing completed panel artifacts')
    cfg, changes, result = (json.loads((folder / name).read_text())
                            for name in ('manifest.json', 'changes.json', 'report.json'))
    names = cfg['policies']
    if (cfg.get('shared_control') is not True or cfg.get('cached') is not True
            or len(names) != 2 or names[0] != panel.CONTROL or not isinstance(changes, dict)
            or result.get('pairs') != cfg['count'] or set(result.get('arms', {})) != set(names)
            or not set(('flips', 'gains', 'losses', 'seats', 'fields', 'delta_pp')) <= result.keys()):
        raise ValueError('Incomplete panel report or manifest')
    parent = folder.parent / 'manifest.json'
    if parent.is_file():
        source = json.loads(parent.read_text())
        if (names[1] not in source['policies'] or source['policies'][0] != names[0]
                or dict(source, policies=names, shared_control=True) != cfg):
            raise ValueError('Panel lineage mismatch')
    keys = panel.grid(cfg['start'], cfg['count'], cfg['fields'])
    if not set(changes) <= {str(k[0]) for k in keys}:
        raise ValueError('Outside-grid changes')
    manifest, report, rows = market.read(folder)
    if manifest != cfg or report != result:
        raise ValueError('Panel changed during read')
    expected = {}
    for pair in rows:
        for row in pair['games'].values():
            panel.validate(row)
            market.measures(row)
            trace = row['trace']
            counts = Counter(m['type'] for _, _, m in trace)
            own = Counter(m['type'] for _, c, m in trace if c == row['hero'])
            if counts != row['counts'] or own != row['hero_moves']:
                raise ValueError('Trace and action ledger disagree')
            # Action hashes exclude the turn number, which is required for follow-through.
            turn = trace[0][0]
            if turn not in (0, 1):
                raise ValueError('Invalid initial turn')
            remaining_roads = counts['placeInitialRoad']
            for t, actor, m in trace:
                if t != turn or actor not in row['market']:
                    raise ValueError('Broken turn sequence')
                if m['type'] == 'placeInitialRoad':
                    remaining_roads -= 1
                    if remaining_roads == 0:
                        turn = 1
                elif m['type'] == 'endTurn':
                    turn += 1
            if turn != row['turns']:
                raise ValueError('Inconsistent final turn')
        diff = panel.first_difference(pair, names)
        if diff:
            expected[str(pair['key'][0])] = dict(diff, rival_first=diff['player'] != diff['hero'])
    if expected != changes:
        raise ValueError('First differences do not reproduce')
    return cfg, rows, expected


def category(move):
    if move['type'] == 'proposeTrade':
        return 'offer' if move.get('counterTo') is None else 'counter'
    return move['type']


def follow(trace, i):
    """Follow the divergent actor only and resolve quote IDs from proposal order."""
    turn, actor, action = trace[i]
    offers = [(c, m) for _, c, m in trace[:i+1] if m['type'] == 'proposeTrade']
    tid = len(offers) if action['type'] == 'proposeTrade' else action.get('tradeId')
    terms = None
    if tid is not None:
        if not 1 <= tid <= len(offers):
            raise ValueError('Missing trade reference')
        sender, quote = offers[tid - 1]
        terms = quote['offering'], quote['requesting']
        if actor != sender:
            terms = terms[::-1]
    elif action['type'] == 'tradeWithBank':
        terms = action['offering'], action['requesting']
    flags = set()
    for t, who, move in trace[i:]:
        if t != turn:
            break
        if who == actor and move['type'] in PURCHASES:
            flags.add(move['type'])
        if (tid is not None and move['type'] == 'confirmTrade' and move['tradeId'] == tid
                and actor in (sender, who, move.get('partner'))):
            flags.add('quote_executed_with_actor')
    choice = category(action)
    if choice in ('placeInitialSettlement', 'placeInitialRoad'):
        occurrence = sum(c == actor and m['type'] == choice for _, c, m in trace[:i+1])
        choice += str(occurrence)
    return dict(action=choice, flags=sorted(flags), terms=terms)


def price(terms, detail=False):
    if terms is None:
        return '-'
    def bundle(cards):
        if detail:
            return '+'.join(f'{n} {r}' for r, n in sorted(cards.items()) if n)
        return str(sum(cards.values()))
    return '/'.join(map(bundle, terms))


def tally(rows):
    outcomes = Counter(c['outcome'] for c in rows)
    moved = sum('category' in c for c in rows)
    return dict(pairs=len(rows), changed=moved, unchanged=len(rows)-moved,
                change_rate=moved/len(rows) if rows else None,
                gains=outcomes['gain'], losses=outcomes['loss'],
                both_win=outcomes['both_win'], both_lose=outcomes['both_lose'],
                rival_switches=sum(c['rival_switch'] for c in rows))


def summarize(cfg, rows, changes, cases=False):
    records = []
    for pair in rows:
        seed, seat, field = pair['key']
        left, right = [pair['games'][name] for name in cfg['policies']]
        a, b = market.arena.outcome(left), market.arena.outcome(right)
        outcome = ('gain' if b else 'loss') if a != b else ('both_win' if b else 'both_lose')
        row = dict(seed=seed, seat=seat, field=field, outcome=outcome,
                   rival_switch=not (a or b) and left['winner'] != right['winner'])
        diff = changes.get(str(seed))
        if diff:
            old, new = [follow(game['trace'], diff['step']) for game in (left, right)]
            row.update(category=old['action'] + ' -> ' + new['action'],
                       actor='rival' if diff['rival_first'] else 'hero', turn=diff['turn'],
                       control=old, trial=new)
            if cases:
                row.update(step=diff['step'], player=diff['player'],
                           moves=[diff['control'], diff['trial']])
            if old['terms'] != new['terms']:
                for key, detail in (('price', False), ('resources', True)):
                    row[key] = ' -> '.join(price(arm['terms'], detail) for arm in (old, new))
        records.append(row)
    def split(group, key):
        chunks = defaultdict(list)
        for r in group:
            if key in r:
                chunks[str(r[key])].append(r)
        return {k: tally(v) for k, v in chunks.items()}
    changed = [r for r in records if 'category' in r]
    categories = split(changed, 'category')
    for name, data in categories.items():
        subset = [r for r in changed if r['category'] == name]
        data['seats'] = split(subset, 'seat')
        for arm in ('control', 'trial'):
            data[arm] = {flag: tally([r for r in subset if flag in r[arm]['flags']])
                         for flag in sorted({f for r in subset for f in r[arm]['flags']})}
    out = dict(policies=cfg['policies'], all=tally(records), diverged=tally(changed),
               identical=tally([r for r in records if 'category' not in r]),
               categories=categories, **{k: split(records, k) for k in
                                          ('seat', 'field', 'actor', 'price', 'resources')})
    if cases:
        out['cases'] = changed
    return out


def analyze(folder, cases=False):
    return summarize(*read(folder), cases=cases)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--cases', action='store_true')
    print(json.dumps(analyze(**vars(parser.parse_args())), indent=2, sort_keys=True))
