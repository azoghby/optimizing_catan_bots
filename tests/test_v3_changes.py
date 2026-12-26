"""Synthetic traces only. Never run a game or load an active panel."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import SkipTest, TestCase
from unittest.mock import patch

try:
    from evaluations import v3_changes as changes
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(str(exc)) from exc

from tests.test_v3_arena import ARMS, COLORS, trial

BANK = dict(type='tradeWithBank', offering={'wood': 4}, requesting={'ore': 1})
BID = dict(type='proposeTrade', offering={'brick': 1}, requesting={'ore': 1})


def paired(key):
    seed, seat, _ = key
    pair = trial(key, seat == 1, seat == 0)
    for name, g in pair['games'].items():
        hero = g['hero']
        trace = [[1, hero, dict(type='rollDice')]]
        if seat < 2:
            move = dict(BANK, offering={'wheat': 3}) if name == ARMS[1] else BANK
            trace.extend([[1, hero, move], [1, hero, dict(type='buyDevCard')]])
        digest = sha256()
        for _, actor, m in trace:
            digest.update(json.dumps([actor, m], sort_keys=True).encode())
        counts = dict(Counter(m['type'] for _, _, m in trace))
        g.update(actions_sha256=digest.hexdigest(), board_id=f'{seed:064x}', trace=trace,
                 us=[10]*len(trace), actions=len(trace), hero_moves=counts, counts=counts,
                 turns=1, market={c: {} for c in COLORS})
        if seat < 2:
            g['market'][hero]['bank_got'] = 1
        for i, monitor in enumerate(g['monitors']):
            monitor['moves'] = len(trace) if i == seat else 0
    return pair


class ChangesTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        cfg = dict(start=400, count=4, fields=['mixed'], policies=list(ARMS),
                   cached=True, shared_control=True, revision='a'*40, digest='b'*64)
        keys = changes.panel.grid(400, 4, ['mixed'])
        self.rows = [paired(k) for k in keys]
        self.write('manifest', cfg)
        diffs = {}
        for pair in self.rows:
            diff = changes.panel.first_difference(pair, ARMS)
            if diff:
                diffs[str(pair['key'][0])] = dict(diff, rival_first=False)
            self.write(str(pair['key'][0]), pair)
        self.write('changes', diffs)
        self.write('report', changes.panel.report(self.rows, keys, ARMS))

    def write(self, key, obj):
        (self.root / (key + '.json')).write_text(json.dumps(obj))

    def test_no_artifact_reads_without_report(self):
        (self.root / 'report.json').unlink()
        with patch.object(Path, 'read_text', side_effect=AssertionError('interim file')):
            with self.assertRaisesRegex(ValueError, 'Missing completed'):
                changes.analyze(self.root)

    def test_fail_closed_before_pairs(self):
        self.write('report', {'pairs': 4})
        with patch.object(changes.market, 'read', side_effect=AssertionError('opened pairs')):
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                changes.analyze(self.root)
        (self.root / 'SOURCE_DRIFT').touch()
        with self.assertRaisesRegex(ValueError, 'Quarantined'):
            changes.analyze(self.root)

    def test_full_denominator_and_price(self):
        with patch.object(changes.panel, 'game', side_effect=AssertionError('simulation')):
            data = changes.analyze(self.root, cases=True)
        self.assertEqual(data['all']['unchanged'], 2)
        self.assertEqual(data['all']['change_rate'], .5)
        self.assertEqual(data['seat']['2']['changed'], 0)
        self.assertEqual(data['identical']['pairs'], 2)
        self.assertEqual(len(data['cases']), 2)
        self.assertEqual(data['price']['4/1 -> 3/1']['gains'], 1)
        cat = data['categories']['tradeWithBank -> tradeWithBank']
        self.assertEqual(cat['trial']['buyDevCard']['pairs'], 2)
        self.assertEqual(cat['control']['buyDevCard']['losses'], 1)

    def test_no_cross_turn_or_other_actor_credit(self):
        trace = [[1, 'red', BANK], [1, 'blue', {'type': 'buildCity'}],
                 [2, 'red', {'type': 'buyDevCard'}]]
        self.assertEqual(changes.follow(trace, 0)['flags'], [])

    def test_counter_execution_and_price_orientation(self):
        counter = dict(BID, counterTo=1, offering={'ore': 1}, requesting={'sheep': 2})
        trace = [[1, 'red', BID], [1, 'blue', counter],
                 [1, 'red', dict(type='confirmTrade', tradeId=2)]]
        self.assertFalse(changes.follow(trace, 0)['flags'])
        self.assertIn('quote_executed_with_actor', changes.follow(trace, 1)['flags'])
        self.assertEqual(changes.price(changes.follow(trace, 1)['terms']), '1/2')
        self.assertEqual(changes.price(changes.follow(trace, 2)['terms']), '2/1')
        trace = [[1, 'red', BID], [1, 'blue', dict(type='acceptTrade', tradeId=1)],
                 [1, 'red', dict(type='confirmTrade', tradeId=1, partner='orange')]]
        self.assertFalse(changes.follow(trace, 1)['flags'])

    def test_hash_or_turn_corruption_refused(self):
        for index, value, reason in ((0, 3, 'Broken turn'), (2, BID, 'Corrupt action')):
            row = paired(self.rows[0]['key'])
            row['games'][ARMS[1]]['trace'][1][index] = value
            self.write('400', row)
            with self.assertRaisesRegex(ValueError, reason):
                changes.analyze(self.root)

    def test_stale_changes_refused(self):
        self.write('changes', {})
        with self.assertRaisesRegex(ValueError, 'First differences'):
            changes.analyze(self.root)
