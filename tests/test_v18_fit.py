import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bots.v18 import choose_index, FEATURES
from evaluations.v18_corpus import split_for_seed
from evaluations.v18_fit import partitions, train
from evaluations.v18_outcomes import features


class V18Tests(unittest.TestCase):
    def test_no_outcome_identity_or_private_result_in_features(self):
        row = dict(points=4, move=95, recorded_action=["RED", "BUY_DEVELOPMENT_CARD", None],
                   available_representatives=[["RED", "END_TURN", None]])
        other = dict(row, observed_actor_win=1, seed=8735, source="mixed",
                     recorded_action=["RED", "BUY_DEVELOPMENT_CARD", "KNIGHT"])
        self.assertEqual(features(row), features(other))

    def test_margin_and_disagreement_preserve_champion(self):
        model = dict(margin=.035, weights=[[.3], [.3], [-.01], [-.01]])
        self.assertEqual(choose_index([[0], [1]], model), 0)
        model["weights"][2] = [.3]
        self.assertEqual(choose_index([[0], [1]], model), 1)
        self.assertEqual(choose_index([[0], [.1]], model), 0)

    def test_exclusions_replacement_and_pair_integrity(self):
        opts = [dict(features=[i]*len(FEATURES), wins=i) for i in (0, 1)]
        row = dict(move=1, source="mixed", options=opts, samples=1, paired=[[0, 1]])
        rows = [dict(row, seed=i) for i in range(40)]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "data"
            path.write_text("\n".join(map(json.dumps, rows + rows + [dict(row, seed=90, source="private")])))
            data = partitions([path])
            for split in ("train", "validation"):
                self.assertEqual([r["seed"] for r in data[split]],
                                 [i for i in range(40) if split_for_seed(i) == split])
            self.assertEqual(train(data["train"]), train(data["train"]))
            prefix = partitions([path], fresh_limit=3)
            self.assertEqual(sum(map(len, prefix.values())), 3)
            with self.assertRaisesRegex(ValueError, "fresh positions"):
                partitions([path], fresh_limit=100)
            path.write_text(json.dumps(dict(data["train"][0], paired=[[0, 0]])))
            with self.assertRaises(ValueError):
                partitions([path])
