"""Exercise the actual panel file layout and restart logic using synthetic actions."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, SkipTest
from unittest.mock import patch

try:
    from evaluations import v3_panel as panel
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(str(exc)) from exc


START = 131090000
ARMS = ('v3market', 'v3growth')
COLORS = ('red', 'blue', 'white', 'orange')


def synthetic(name, key, cached):
    seed, seat, field = key
    hero = COLORS[seat]
    trace = []
    digest = sha256()
    for turn, actor in enumerate(COLORS, 1):
        action = 'playKnight' if name == ARMS[0] and actor == hero else 'rollDice'
        for kind in (action, 'endTurn' if turn < 4 else 'buildCity'):
            move = {'type': kind}
            digest.update(json.dumps([actor, move], sort_keys=True).encode())
            trace.append([turn, actor, move])
    return dict(seed=seed, seat=seat, field=field, policy=name, matched=True,
                board_id=sha256(str(seed).encode()).hexdigest(),
                actions_sha256=digest.hexdigest(), trace=trace, actions=len(trace),
                hero=hero, winner='orange', turns=4, us=[10, 10],
                counts=Counter(m['type'] for _, _, m in trace),
                hero_moves=Counter(m['type'] for _, a, m in trace if a == hero),
                market={c: {} for c in COLORS},
                monitors=[dict(moves=2, peak=10, over_budget=0, fallback=0, requests=0,
                               missing=0, partial_moves=0, under_two=0, forks=0,
                               offturn=0, early=0) for _ in COLORS])


class PanelResumeTests(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, PYTHONHASHSEED='0', OPENBLAS_NUM_THREADS='1'))
        self.enterContext(patch.object(panel, 'ProcessPoolExecutor', ThreadPoolExecutor))
        self.enterContext(patch('builtins.print'))
        self.revision = self.enterContext(patch.object(panel.subprocess, 'check_output',
                                                        return_value='a' * 40))
        self.source = self.enterContext(patch.object(panel, 'fingerprint', return_value='b' * 64))
        self.play = self.enterContext(patch.object(panel, 'game', side_effect=synthetic))

    def launch(self, start=START, arms=ARMS):
        panel.run(self.folder, start, 16, arms, 1)

    def interrupt(self):
        # Stop before publishing any reports. Let already submitted jobs drain.
        with patch.object(panel, 'as_completed', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.launch()
        self.assertEqual(self.play.call_count, 48)
        self.assertTrue(all(c.kwargs['cached'] for c in self.play.call_args_list))
        self.assertFalse((self.folder / ARMS[0] / 'report.json').exists())
        self.play.reset_mock()

    def test_resume_one_missing_control_then_reopen_without_replaying(self):
        self.interrupt()
        (self.folder / 'games' / f'{START}-{panel.CONTROL}.json').unlink()
        self.launch()
        self.play.assert_called_once_with(panel.CONTROL, (START, 0, 'normal'), cached=True)
        controls = []
        for arm in ARMS:
            path = self.folder / arm
            manifest = json.loads((path / 'manifest.json').read_text())
            self.assertTrue(manifest['shared_control'] and manifest['cached'])
            self.assertEqual(manifest['policies'], [panel.CONTROL, arm])
            self.assertEqual(json.loads((path / 'report.json').read_text())['pairs'], 16)
            pair = json.loads((path / f'{START}.json').read_text())
            controls.append(pair['games'][panel.CONTROL])
            changes = json.loads((path / 'changes.json').read_text())
            self.assertEqual(len(changes), 16 if arm == ARMS[0] else 0)
        self.assertEqual(*controls)
        self.play.reset_mock()
        self.launch()
        self.play.assert_not_called()

    def test_restart_requires_original_revision_fingerprint_grid_and_arm_order(self):
        self.interrupt()
        for target, value in ((self.revision, 'c' * 40), (self.source, 'd' * 64)):
            with patch.object(target, 'return_value', value), self.assertRaises(ValueError):
                self.launch()
        with self.assertRaises(ValueError):
            self.launch(start=START + 16)
        with self.assertRaises(ValueError):
            self.launch(arms=ARMS[::-1])
        (self.folder / 'manifest.json').unlink()
        with self.assertRaises(ValueError):
            self.launch()
        self.play.assert_not_called()

    def test_drift_during_batch_does_not_publish_report(self):
        self.source.side_effect = ['b' * 64, 'c' * 64]
        with self.assertRaises(ValueError):
            self.launch()
        self.assertFalse(list(self.folder.glob('*/report.json')))

    def test_drift_quarantine_survives_restoring_the_original_source(self):
        self.source.side_effect = ['b' * 64, 'c' * 64]
        with self.assertRaises(ValueError):
            self.launch()
        self.assertTrue((self.folder / 'SOURCE_DRIFT').exists())
        self.source.side_effect = None
        self.play.reset_mock()
        with self.assertRaises(ValueError):
            self.launch()
        self.play.assert_not_called()
        self.assertFalse(list(self.folder.glob('*/report.json')))

    def reject_corruption(self, names, edit):
        self.interrupt()
        for name in names:
            path = self.folder / 'games' / f'{START}-{name}.json'
            row = json.loads(path.read_text())
            edit(row)
            path.write_text(json.dumps(row))
        with self.assertRaises(ValueError):
            self.launch()
        self.assertFalse(list(self.folder.glob('*/report.json')))
        self.play.assert_not_called()

    def test_truncated_equal_prefix_is_rejected_on_resume(self):
        self.reject_corruption([ARMS[1]], lambda row: row['trace'].pop())

    def test_all_arms_missing_the_same_board_identity_are_rejected_on_resume(self):
        self.reject_corruption([panel.CONTROL, *ARMS], lambda row: row.update(board_id=None))

    def test_changed_arm_with_well_formed_but_incorrect_digest_is_rejected_on_resume(self):
        self.reject_corruption([ARMS[0]], lambda row: row.update(actions_sha256='0' * 64))

    def test_first_rival_divergence_is_distinguished_from_hero_choice(self):
        self.interrupt()
        path = self.folder / 'games' / f'{START}-{ARMS[1]}.json'
        row = json.loads(path.read_text())
        row['trace'][2][2] = {'type': 'playKnight'}
        row['counts'].update(rollDice=3, playKnight=1)
        row['actions_sha256'] = sha256(b''.join(
            json.dumps([actor, move], sort_keys=True).encode()
            for _, actor, move in row['trace'])).hexdigest()
        path.write_text(json.dumps(row))
        self.launch()
        for name, rival, player in ((ARMS[0], False, 'red'), (ARMS[1], True, 'blue')):
            change = json.loads((self.folder / name / 'changes.json').read_text())[str(START)]
            self.assertIs(change['rival_first'], rival)
            self.assertEqual(change['player'], player)
        self.play.assert_not_called()

    def test_saved_arm_on_different_board_is_rejected(self):
        self.interrupt()
        path = self.folder / 'games' / f'{START}-{ARMS[0]}.json'
        row = json.loads(path.read_text())
        row['board_id'] = 'e' * 64
        path.write_text(json.dumps(row))
        with self.assertRaises(ValueError):
            self.launch()
        self.assertFalse((self.folder / ARMS[0] / 'report.json').exists())
        self.play.assert_not_called()

    def test_reusing_a_board_across_seeds_is_rejected_even_if_every_arm_agrees(self):
        self.interrupt()
        for name in (panel.CONTROL, *ARMS):
            path = self.folder / 'games' / f'{START + 1}-{name}.json'
            row = json.loads(path.read_text())
            row['board_id'] = sha256(str(START).encode()).hexdigest()
            path.write_text(json.dumps(row))
        with self.assertRaises(ValueError):
            self.launch()
        self.assertFalse(list(self.folder.glob('*/report.json')))
        self.play.assert_not_called()

    def test_existing_published_pair_is_never_silently_replaced(self):
        self.launch()
        self.play.reset_mock()
        saved = self.folder / ARMS[0] / f'{START}.json'
        row = json.loads(saved.read_text())
        row['games'][panel.CONTROL]['winner'] = 'blue'
        saved.write_text(json.dumps(row))
        with self.assertRaises(ValueError):
            self.launch()
        self.assertEqual(json.loads(saved.read_text()), row)
        self.play.assert_not_called()
