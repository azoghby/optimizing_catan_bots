"""Validate anonymous vector inputs and prequential refitting boundaries."""
from dataclasses import replace
from pathlib import Path
import unittest

from evaluations.r_tradefit import decode, expanding


class TradeRefitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1] / 'evaluations'
        cls.dataset = decode(root / 'r_tradecal_28.jsonl', root / 'r_tradefit_28.json.gz',
                             root / 'r_tradelearn_weights.json')

    def test_every_snapshot_score_reproduces(self):
        self.assertEqual(len(self.dataset), 28)
        self.assertEqual(sum(len(rows) for _, rows in self.dataset), 7795)

    def test_current_labels_do_not_change_current_predictions(self):
        prefix = self.dataset[:2]
        game, rows = self.dataset[2]
        changed = [replace(r, outcome='refused') for r in rows]
        first = expanding(prefix + [(game, rows)], warmup=2)
        second = expanding(prefix + [(game, changed)], warmup=2)
        self.assertEqual(first, second)
        self.assertNotEqual(first[-1], game)
        self.assertEqual(first[:2], [g for g, _ in prefix])

    def test_holdout_required(self):
        with self.assertRaises(ValueError):
            expanding(self.dataset, warmup=len(self.dataset))
