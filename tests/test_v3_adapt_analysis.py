"""Paired board resampling and post-treatment subgroup diagnostics."""
from unittest import TestCase, SkipTest

try:
    import numpy as np
    from evaluations import v3_adapt_analysis as analysis
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest('Requires optional ladder dependencies') from exc


def observations():
    rows = []
    for field in analysis.FIELDS:
        for seat in range(4):
            for i in range(4):
                values = np.zeros((2, len(analysis.METRICS)))
                values[0, 1], values[1, 1] = i+1, i
                values[:, -2] = (i, .5*i)
                rows.append(dict(key=(len(rows), seat, field), values=values))
    return rows


class AdaptiveAnalysis(TestCase):
    def test_paired_intervals_preserve_constant_deltas(self):
        stats = analysis.summarize(observations(), repeats=60)
        self.assertEqual(stats['all']['metrics']['offers'], [2.5, 1.5, -1., -1., -1.])
        self.assertEqual(stats['mixed_minus_other']['offers'], [0., 0., 0.])
        self.assertEqual(stats['mixed']['boards'], 16)
        self.assertEqual(stats['other']['boards'], 48)

    def test_sampling_preserves_every_field_seat_count(self):
        rows = observations()
        sampled = analysis.resample(rows, range(64), np.random.default_rng(9), 50)
        for indices in sampled:
            self.assertEqual(np.bincount(indices // 4).tolist(), [4]*16)
        with self.assertRaises(ValueError):
            analysis.resample(rows, range(5), np.random.default_rng(9), 50)

    def test_density_split_symmetric_balanced_disjoint(self):
        rows = observations()
        expected = analysis.partition(rows)
        self.assertEqual(len(expected['low']), 32)
        self.assertEqual(set(expected['high']), {i for i in range(64) if i % 4 >= 2})
        for row in rows:
            row['values'] = row['values'][::-1]
        self.assertEqual(analysis.partition(rows), expected)
        with self.assertRaises(ValueError):
            analysis.partition(rows[:-1])

    def test_count_wins_gains_losses_and_ties(self):
        cells = np.zeros((4, 2, len(analysis.METRICS)))
        cells[:, :, 0] = [(0, 100), (100, 0), (0, 0), (100, 100)]
        cells[0, 1, 3] = 1
        cells[0, 1, 5] = -.5
        result = analysis.census(cells)
        self.assertEqual((result['wins'], result['gains'], result['losses']), ([2, 2], 1, 1))
        self.assertEqual(result['yield_up_net_down'], 1)

    def test_sparse_flip_direction_exact(self):
        left = dict(gains=0, losses=2)
        right = dict(gains=9, losses=5)
        self.assertEqual(analysis.direction_test(left, right), .175)
        self.assertEqual(analysis.direction_test(right, left), .175)
        self.assertIsNone(analysis.direction_test(left, dict(gains=0, losses=0)))
