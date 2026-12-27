"""Direct paired comparison in a completed shared panel, second minus first.

    python -m evaluations.v3_contrast .local/v3/panel1 v3market v3trade

Use two distinct manifest names, optionally including the control. Read only
finished artifacts. Each board contributes one pair, including unchanged games.
Gains are second-only hero wins, losses first-only wins. The arena reports an
exact paired p and a seat/field-stratified bootstrap interval. These are
exploratory, unadjusted comparisons. Latency is in ms (p50/p95/p99/max).
First choices include price changes even if the action type stays the same.
Material changes ignore unexecuted negotiations and normalize executed trades.
No policy execution, private hand reconstruction or game replay.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from . import v3_integrity as audit
from . import v3_panel as panel
from .goal_v3temper_audit import material
from .v3_changes import category
from .v3_integrity import require


def preflight(root, names):
    require((root/'manifest.json').is_file(), 'missing shared manifest')
    cfg = json.loads((root/'manifest.json').read_text())
    policies = cfg['policies']
    require(cfg.get('cached') is True and policies[0] == panel.CONTROL
            and all(n.isidentifier() for n in policies) and len(set(policies)) == len(policies)
            and len(set(names)) == 2 and set(names) <= set(policies), 'invalid panel or arms')
    require(not (root/'SOURCE_DRIFT').exists(), 'quarantined panel')
    for name in policies[1:]:
        child = root/name
        require(child.resolve() == root.resolve()/name and not (child/'SOURCE_DRIFT').exists()
                and all((child/f).is_file() for f in ('manifest.json','changes.json','report.json')),
                'unfinished or quarantined panel')
        expected = dict(cfg, policies=[panel.CONTROL, name], shared_control=True)
        require(json.loads((child/'manifest.json').read_text()) == expected
                and json.loads((child/'report.json').read_text()).get('pairs') == cfg['count'],
                'panel lineage or completion mismatch')
    return cfg


def check_timing(game):
    # check_game has already reconciled actor counts, peaks and budget flags.
    for m in game['monitors']:
        expired=m.get('plan_expired',0)
        require(type(expired) is int and 0 <= expired <= m.get('fallback_calls',0)
                and all(type(m.get(k)) is int and m[k] >= 0 for k in
                    ('early','under_two','offturn','missing','fallback','partial_moves','requests','forks'))
                and m['fallback'] == m['early'] + m['under_two'] + m['offturn'] + expired
                and m['partial_moves'] <= m['requests'] <= min(m['moves'], m['forks']),
                'inconsistent search telemetry')


def compare(root, first, second):
    root = Path(root)
    names = [first, second]
    cfg = preflight(root, names)
    keys = panel.grid(cfg['start'], cfg['count'], cfg['fields'])
    direct = [dict(key=list(k), games={}) for k in keys]
    boards = {k[0]: audit.board_id(k[0]) for k in keys}
    controls = {}
    for name in names:
        if name == panel.CONTROL:
            continue
        manifest, _, rows = audit.read(root/name)
        require(manifest == dict(cfg, policies=[panel.CONTROL, name], shared_control=True),
                'different panel lineage')
        changes = {}
        for dst, row in zip(direct, rows, strict=True):
            require(row['key'] == dst['key'], 'unmatched grid')
            seed = row['key'][0]
            for policy, game in row['games'].items():
                # Both control copies must match the same full source ledger, including timing.
                path = root/'games'/f'{seed}-{policy}.json'
                require(path.is_file(), 'missing source game')
                raw = path.read_bytes()
                require(game == json.loads(raw), 'different source game')
                if policy == panel.CONTROL:
                    digest = sha256(raw).digest()
                    require(controls.setdefault(seed, digest) == digest, 'different shared controls')
                audit.check_game(game, boards[seed])
                check_timing(game)
                if policy in names:
                    dst['games'][policy] = game
            diff = audit.divergence(row['games'][panel.CONTROL], row['games'][name])
            if diff:
                changes[str(seed)] = diff
        require(changes == json.loads((root/name/'changes.json').read_text()), 'wrong change ledger')
        del rows
    require(preflight(root, names) == cfg, 'panel changed during comparison')
    report = panel.report(direct, keys, names)
    transitions = Counter()
    rivals = economic = 0
    for pair in direct:
        a, b = (pair['games'][n] for n in names)
        diff = audit.divergence(a, b)
        if diff:
            transitions[category(diff['control']) + ' -> ' + category(diff['trial'])] += 1
            rivals += diff['rival_first']
            economic += list(material(a['trace'])) != list(material(b['trace']))
    return dict(report, policies=names, manifest=cfg, changed=transitions.total(),
                unchanged=len(keys)-transitions.total(), rival_first=rivals,
                material_changes=economic, first_choices=dict(transitions))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel', type=Path)
    parser.add_argument('first')
    parser.add_argument('second')
    args = parser.parse_args()
    print(json.dumps(compare(args.panel, args.first, args.second), indent=2))
