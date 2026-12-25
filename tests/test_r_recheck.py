from unittest import TestCase
from unittest.mock import patch
from evaluations.r_recheck import audit, incomplete, panels


def row(seed=1, **changes):
    return dict(dict(seed=seed, seat=0, hero='red', revision='fixed', winner='blue',
                     field='transfer', max_seconds=.2, search={'forks': 1, 'pairs': 4}), **changes)


class RecheckTests(TestCase):
    def test_partial_budget(self):
        self.assertFalse(incomplete({}, 4))
        self.assertFalse(incomplete({'pairs': 12, 'forks': 3}, 4))
        self.assertTrue(incomplete({'pairs': 11, 'forks': 3, 'under_two': 0}, 4))

    def test_grid_integrity(self):
        for change in (dict(seed=2), dict(seat=1), dict(hero='blue'),
                       dict(field='resistant'), dict(revision='other')):
            with self.assertRaises(ValueError):
                list(panels([([row()], [row(**change)])]))
        with self.assertRaises(ValueError):
            list(panels([([row()], [row()])] * 2))
        with self.assertRaises(ValueError):
            list(audit([]))

    @patch('evaluations.r_recheck.replay', return_value=dict(changed=[], partial=[], slow=False))
    def test_recheck_flips_and_truncation_keep_full_denominator(self, replay):
        base = [row(1), row(2), row(3, winner='red'), row(4)]
        trial = [row(1, winner='red'), row(2), row(3), row(4, search={'forks': 1, 'pairs': 3})]
        *replayed, summary = audit([(base, trial)])
        self.assertEqual([r['seed'] for r in replayed], [1, 3, 4])
        self.assertEqual(replay.call_count, 6)
        self.assertEqual(summary, dict(boards=4, gains=1, losses=1, checked=3, mismatched_pairs=0,
                                       partial_seats=0, slow_pairs=0, verified=True, p=1.))

    @patch('evaluations.r_recheck.replay', return_value=dict(changed=['winner'], partial=[2], slow=True))
    def test_slow_rival_even_without_flip(self, replay):
        _, summary = audit([([row(max_seconds=1.25)], [row()])])
        self.assertFalse(summary['verified'])
        self.assertIsNone(summary['p'])
        self.assertEqual(summary['partial_seats'], 2)
        self.assertEqual(summary['mismatched_pairs'], 1)

    @patch('evaluations.r_recheck.replay')
    def test_each_failure_alone_withholds_inference(self, replay):
        clean = dict(changed=[], partial=[], slow=False)
        for failure in (dict(changed=['counts']), dict(partial=[1]), dict(slow=True)):
            with self.subTest(failure=failure):
                replay.side_effect = [clean, dict(clean, **failure)]
                _, result = audit([([row()], [row(winner='red')])])
                self.assertFalse(result['verified'])
                self.assertIsNone(result['p'])
