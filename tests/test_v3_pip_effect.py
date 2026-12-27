import json
from unittest import TestCase

from evaluations.v3_pip_effect import Difference, study


def delta(x, y, code='a'):
    return Difference('arm', x, y, 0, 0, code)


class PipEffectTests(TestCase):
    def test_one_vote_per_board_and_flip_direction(self):
        rows = [('x', 1, [delta(2, 1)] * 3), ('y', 2, [delta(-2, 1)])]
        got = study(rows, replicates=30)
        self.assertEqual(got['raw'], [[0, 0, 1], [0, 0, 0], [0, 0, 3]])
        self.assertEqual(got['rates']['higher_share_flips'], [.5]*3)
        self.assertEqual(got['rates']['higher_net'], [0.]*3)
        self.assertEqual(got['rates']['overall_net'], [1.]*3)
        self.assertEqual(study(rows, unique=True, replicates=30)['comparisons'], 2)

    def test_ties_keep_weight_prior_to_conditioning(self):
        rows = [('x', 1, [delta(1, 1), delta(0, 0, 'b')]), ('x', 2, [delta(1, -1)])]
        got = study(rows, replicates=505)
        self.assertEqual(got['rates']['increase_net'][0], -.333333)
        self.assertEqual(got['rates']['overall_net'][0], -.25)
        self.assertEqual(got['rates']['decrease_net'], [None]*3)
        self.assertEqual(study(rows, replicates=505), got)
        json.dumps(got, allow_nan=False)

    def test_no_flip_does_not_imply_half_success(self):
        result = study([('x', 1, [delta(-3, 0), delta(0, 1)])], replicates=8)
        self.assertEqual(result['rates']['higher_share_flips'], [None]*3)
        self.assertEqual(result['rates']['higher_net'], [0.]*3)

    def test_overlap_and_empty_slice_rejected(self):
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            study([('x', 1, [delta(1, 0)]), ('y', 1, [delta(-2, 1)])])
        with self.assertRaisesRegex(ValueError, 'no boards'):
            study([('x', 1, [delta(1, 0)])], lambda d: False)
