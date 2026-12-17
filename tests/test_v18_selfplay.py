import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from bots.v18 import FEATURES
from evaluations.v18_corpus import split_for_seed
from evaluations.v18_fit import partitions
from evaluations.v18_gate import check_block
from evaluations.v18_selfplay import replace_sample, selfplay, training_seeds


class SelfplayTests(unittest.TestCase):
    def test_training_prefix_and_holdout(self):
        seeds = training_seeds(19_000_000, 50)
        self.assertEqual(seeds[:8], training_seeds(19_000_000, 8))
        self.assertTrue(all(split_for_seed(s) == "train" for s in seeds))
        heldout = next(i for i in range(19_000_000, 19_000_100) if split_for_seed(i) != "train")
        with self.assertRaises(ValueError):
            selfplay((heldout, 1, "a"*64, "uniform"))

    def test_targeted_sample_switches_to_disagreement_reservoir(self):
        rng = Mock()
        rng.randrange.return_value = 0
        self.assertTrue(replace_sample(rng, "disagreement", 5, 0, False))
        rng.randrange.assert_called_once_with(5)
        self.assertTrue(replace_sample(rng, "disagreement", 6, 1, True))
        rng.randrange.assert_called_with(1)
        self.assertFalse(replace_sample(rng, "disagreement", 7, 1, False))
        self.assertTrue(replace_sample(rng, "disagreement", 8, 2, True))
        rng.randrange.assert_called_with(2)
        self.assertTrue(replace_sample(rng, "uniform", 8, 2, True))
        rng.randrange.assert_called_with(8)

    def test_explicit_selfplay_only_and_no_evaluation_reuse(self):
        seed = training_seeds(19_000_000, 1)[0]
        row = dict(source="v18_selfplay", seed=seed, move=42, parent_sha256="b"*64,
                   samples=1, paired=[[0, 1]],
                   options=[dict(features=[i]*len(FEATURES), wins=i) for i in (0, 1)])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "selfplay-19000000.jsonl"
            path.write_text(json.dumps(row))
            self.assertFalse(partitions([path])["train"])
            self.assertEqual(partitions([], selfplay=[path])["train"], [row])
            with self.assertRaises(ValueError):
                check_block(path.parent, seed, 1)
            with self.assertRaises(ValueError):
                partitions([], selfplay=[path, path])
            for counts in ([], [0], [2]):
                with self.assertRaises(ValueError):
                    partitions([], selfplay=[path], counts=counts)
            extra = dict(row, seed=training_seeds(19_000_000, 2)[1])
            path.write_text(json.dumps(row) + "\n" + json.dumps(extra))
            self.assertEqual(partitions([], selfplay=[path], counts=[1])["train"], [row])
            path.write_text(json.dumps(dict(row, source="games.sqlite")))
            with self.assertRaises(ValueError):
                partitions([], selfplay=[path])
