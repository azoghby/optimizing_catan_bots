"""Synthetic teacher ledger. No archived outcomes or simulated continuations."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, SkipTest
from unittest.mock import patch

try:
    from evaluations import v3_teacher_check as check
except ModuleNotFoundError as exc:
    if exc.name != 'openhex':
        raise
    raise SkipTest('OpenHex reference engine needed') from exc


def save(path, record):
    path.write_text(json.dumps(record))


class Ledger(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = folder = Path(temp.name)
        self.seed = seed = 131003004  # Mixed field, seat zero.
        self.trial = folder/str(seed)/'0.json'
        self.trial.parent.mkdir()
        (folder/'roots').mkdir()
        source = dict(start=131003000, count=128, fields=list(check.FIELDS), cached=True,
                      policies=['auctionv22', 'v3trade'], revision='a'*40, digest='b'*64)
        save(folder/'manifest.json', dict(source=source, base=130500000, worlds=4, limit=None,
                                          keys=list(check.KEYS), trace_digest='c'*64,
                                          digest='d'*64, revision='e'*40))
        hero = check.COLORS[0]
        view = dict(turnNumber=5, turnOrder=list(check.COLORS), currentPlayer=hero, trades=[])
        root = dict(hero=hero, view=view, index=4, prompt=22, events=[], board={'seed': seed},
                    inputs=[1.] * len(check.KEYS), moves=list(check.MOVES))
        h = check.digest(root)
        for n in range(131003000, 131003128):
            record = dict(root=root, ms=1.) if n == seed else dict(root=None)
            save(folder/'roots'/f'{n}.json', dict(record, checksum=check.digest(record)))
        save(folder/'roots.json', {str(seed): h})
        self.rows = [dict(board=seed, x=root['inputs'], root=h, results=[[0, 1]]*4)]
        save(folder/'labels.json', self.rows)
        save(folder/'report.json', check.estimate(self.rows))
        monitors = {c: dict(calls=1, partial=0, under_two=0, peak_ms=1.) for c in check.COLORS}
        for i in range(4):
            arms = [dict(world=check.digest(i), move=check.digest(move), winner=check.COLORS[1-j],
                         won=j, actions=5, turns=13, hero_peak_ms=1., monitors=monitors)
                    for j, move in enumerate(check.MOVES)]
            save(self.trial.with_name(f'{i}.json'),
                 dict(world=i, seed=130500400+i, source=h, board=seed, results=arms,
                      field='mixed' if i < 2 else 'pressure'))
        for stub in (patch.object(check, 'board_id', side_effect=lambda n: check.digest({'seed': n})),
                     patch.object(check, '_first', return_value=False)):
            stub.start()
            self.addCleanup(stub.stop)

    def test_binding_and_sealed_eligibility(self):
        self.assertEqual(check.validate(self.folder, self.rows), {self.seed: False})
        self.rows[0]['results'][0] = [1, 1]
        with self.assertRaisesRegex(ValueError, 'fitting rows'):
            check.validate(self.folder, self.rows)
        (self.folder/'labels.json').unlink()
        self.trial.unlink()
        self.assertEqual(check.eligibility(self.folder), {self.seed: False})
        with self.assertRaisesRegex(ValueError, 'trial grid'):
            check.validate(self.folder)

    def test_rejects_missing_null_board_and_prompt_tampering(self):
        path = self.folder/'roots'/'131003000.json'
        path.unlink()
        with self.assertRaisesRegex(ValueError, 'teacher grid'):
            check.validate(self.folder)
        save(path, dict(root=None, checksum='x'))
        with self.assertRaisesRegex(ValueError, 'checksum'):
            check.validate(self.folder)
        save(path, dict(root=None, checksum=check.digest(dict(root=None))))
        save(self.folder/'roots.json', {})
        with self.assertRaisesRegex(ValueError, 'selection'):
            check.validate(self.folder)

    def test_wrong_board_even_after_rehash(self):
        path = self.folder/'roots'/f'{self.seed}.json'
        record = json.loads(path.read_text())
        record.pop('checksum')
        record['root']['board'] = {'seed': self.seed + 1}
        save(path, dict(record, checksum=check.digest(record)))
        with self.assertRaisesRegex(ValueError, 'Wrong board'):
            check.eligibility(self.folder)

    def test_trial_corruptions(self):
        original = self.trial.read_text()
        for mutate in (
                lambda t: t.update(world=1),
                lambda t: t.update(seed=130500401),
                lambda t: t.update(field='normal'),
                lambda t: t.update(source='0'*64),
                lambda t: t['results'].reverse(),
                lambda t: t['results'][0].update(winner='unknown'),
                lambda t: t['results'][0].update(won=1),
                lambda t: t['results'][0].update(actions=3),
                lambda t: t['results'][0].update(world='0'*64),
                lambda t: [a.update(world='') for a in t['results']],
                lambda t: t['results'][0]['monitors'][check.COLORS[0]].update(partial=2)):
            with self.subTest(line=mutate.__code__.co_firstlineno):
                record = json.loads(original)
                mutate(record)
                save(self.trial, record)
                with self.assertRaises(ValueError):
                    check.validate(self.folder)

    def test_unmatched_report_and_quarantine(self):
        save(self.folder/'report.json', {})
        with self.assertRaisesRegex(ValueError, 'report'):
            check.validate(self.folder)
        (self.folder/'SOURCE_DRIFT').touch()
        with self.assertRaisesRegex(ValueError, 'Quarantined'):
            check.eligibility(self.folder)


class FirstOpportunity(TestCase):
    def test_projects_reconciled_prefix_without_scoring(self):
        from tests.test_trades import opening, set_hand
        game = opening()
        hero = game.state.current_color()
        name = hero.name.lower()
        set_hand(game, hero, (0, 0, 1, 2, 2))
        start = [dict(player=name, type='setupSettlementPlaced')]*2 + [
            dict(player=name, type='diceRolled')]
        income = dict(type='resourcesProduced', production={name: dict(sheep=1, wheat=2, ore=2)})
        prior = [dict(type='setupResourcesGranted', player=name,
                      resources=dict(sheep=1, wheat=1, ore=1)), dict(type='devCardBought', player=name)]
        with patch.object(check, 'Geometry') as geometry:
            geometry.return_value.project.return_value = game
            for earlier in ([], prior):
                events = start + earlier + [income]
                actions = game.playable_actions
                draw = next(a for a in actions if a.action_type == check.DRAW)
                _, features = check.fork(game, hero, actions, draw, events)
                root = dict(hero=name, view={}, board={}, events=events, inputs=features)
                self.assertEqual(check._first(root), not earlier)
                root['inputs'][1] += 1
                with self.assertRaisesRegex(ValueError, 'Feature mismatch'):
                    check._first(root)
