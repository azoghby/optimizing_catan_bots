from unittest import TestCase
from unittest.mock import patch
from evaluations.v2report import load, exact


class ReportTests(TestCase):
    def test_paired(self):
        self.assertEqual(exact(0, 0), 1.)
        self.assertEqual(exact(1, 1), 1.)
        self.assertEqual(exact(0, 6), .03125)
        self.assertEqual(exact(7, 1), exact(1, 7))

    @patch('evaluations.v2report.rows')
    def test_grid(self, read):
        row = dict(revision='test', hero='red', winner='blue',
                   market=dict.fromkeys(('red','blue','white','orange'), {}),
                   seed=2, seat=0, field='normal', matched=True, candidate='a')
        read.return_value = [row]
        self.assertEqual(load('x','a',2,1,'vary'), [row])
        with self.assertRaises(ValueError):
            load('x','a',2,2,'vary')
        read.return_value = [row, row]
        with self.assertRaises(ValueError):
            load('x','a',2,2,'vary')

        for bad in (dict(row, hero='orange'), dict(row, market={'red': {}, 'blue': {}})):
            read.return_value = [bad]
            with self.assertRaises(ValueError):
                load('x','a',2,1,'vary')
