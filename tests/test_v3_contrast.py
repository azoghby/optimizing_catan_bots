"""Synthetic finished shared panel, no engine continuations."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import SkipTest, TestCase
from unittest.mock import patch

try:
    from evaluations import v3_contrast as contrast
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(str(exc)) from exc

from tests.test_v3_integrity import game, trace

panel = contrast.panel
BASE = panel.CONTROL


def ledger(seed, policy):
    moves = trace()
    # Left alone changes the winner on two boards. Both change board 2 equally.
    if (policy == 'left' and seed < 2) or (policy != BASE and seed == 2):
        moves[-1:] = [[1, 'red', {'type': 'endTurn'}], [2, 'blue', {'type':'rollDice'}]]
        if seed == 1:
            moves.append([2, 'blue', {'type': 'moveRobber'}])
        moves.append([2, 'blue', {'type':'buildCity'}])
    row = game(seed, policy, moves)
    for m in row['monitors']:
        m.update(early=0, under_two=0, offturn=0, missing=0, fallback=0,
                 partial_moves=0, requests=0, forks=0)
    return row


class Contrast(TestCase):
    def test_plan_expiry(self):
        g=ledger(0,BASE)
        m=g['monitors'][0]
        m.update(plan_expired=1,fallback=1,fallback_calls=1)
        contrast.check_timing(g)
        for value in (0,2,True,-1):
            m['plan_expired']=value
            with self.assertRaises(ValueError):
                contrast.check_timing(g)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = self.root = Path(tmp.name)
        (root/'games').mkdir()
        self.cfg = dict(start=0, count=4, fields=['normal'], cached=True, revision='a'*40,
                        digest='b'*64, policies=[BASE, 'left', 'right'])
        panel.save(root/'manifest.json', self.cfg)
        keys = panel.grid(0, 4, ['normal'])
        self.rows = {}
        for name in ('left', 'right'):
            folder = root/name
            folder.mkdir()
            names = [BASE, name]
            panel.save(folder/'manifest.json', dict(self.cfg, policies=names, shared_control=True))
            rows = self.rows[name] = []
            changes = {}
            for key in keys:
                seed = key[0]
                games = {n: ledger(seed,n) for n in names}
                for n, g in games.items():
                    panel.save(root/'games'/f'{seed}-{n}.json', g)
                pair = dict(key=list(key), games=games)
                rows.append(pair)
                panel.save(folder/f'{seed}.json', pair)
                diff = contrast.audit.divergence(games[BASE], games[name])
                if diff:
                    changes[str(seed)] = diff
            panel.save(folder/'changes.json', changes)
            panel.save(folder/'report.json', panel.report(rows, keys, names))

    def test_compare_once_with_shared_changes(self):
        with patch.object(panel, 'game', side_effect=AssertionError('simulation')):
            r = contrast.compare(self.root, 'left', 'right')
        self.assertEqual((r['pairs'], r['gains'], r['losses']), (4, 1, 1))
        self.assertEqual(r['flips'], [0, 1])
        self.assertEqual((r['changed'], r['unchanged'], r['material_changes']), (2, 2, 2))
        self.assertEqual(r['first_choices'], {'endTurn -> buildCity': 2})
        self.assertEqual(r['rival_first'], 1)
        self.assertEqual(set(r['arms']), {'left','right'})
        self.assertEqual(contrast.compare(self.root, 'right', BASE)['changed'], 1)

    def test_preflight(self):
        with patch.object(contrast.audit, 'read', side_effect=AssertionError('premature')):
            for name in ['left', 'unknown', '../right']:
                with self.assertRaises(ValueError):
                    contrast.compare(self.root, 'left', name)
            panel.save(self.root/'right'/'manifest.json', dict(self.cfg, digest='c'*64,
                       policies=[BASE, 'right'], shared_control=True))
            with self.assertRaisesRegex(ValueError, 'lineage'):
                contrast.compare(self.root, 'left', 'right')
            (self.root/'right'/'report.json').unlink()
            with self.assertRaisesRegex(ValueError, 'unfinished'):
                contrast.compare(self.root, 'left', BASE)

    def test_shared_control_must_match_in_full(self):
        row = self.rows['right'][0]
        row['games'][BASE]['monitors'][1]['peak'] += 1
        panel.save(self.root/'right'/'0.json', row)
        with self.assertRaisesRegex(ValueError, 'different source'):
            contrast.compare(self.root, 'left', 'right')

    def test_peak_and_counter_checks(self):
        row = self.rows['left'][0]
        g = row['games']['left']
        g['monitors'][0]['peak'] += 1
        panel.save(self.root/'left'/'0.json', row)
        panel.save(self.root/'games'/'0-left.json', g)
        with self.assertRaisesRegex(ValueError, 'timing'):
            contrast.compare(self.root, 'left', 'right')
        g['monitors'][0]['peak'] -= 1
        del g['monitors'][1]['requests']
        panel.save(self.root/'left'/'0.json', row)
        panel.save(self.root/'games'/'0-left.json', g)
        with self.assertRaisesRegex(ValueError, 'telemetry'):
            contrast.compare(self.root, 'left', 'right')

    def test_reject_false_differences(self):
        panel.save(self.root/'left'/'changes.json', {})
        with self.assertRaisesRegex(ValueError, 'change ledger'):
            contrast.compare(self.root, 'left', 'right')
