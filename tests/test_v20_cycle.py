from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bots.v20_4 import trust
from evaluations.v20_fit import train, vector
from evaluations.v20_cycle import summarize
from evaluations.v20_seeds import reserve


def sample(seed, result):
    return dict(seed=seed, forks=[dict(base="OFFER_TRADE", alternative="BUILD_CITY",
                                      points=6, deltas=[1.] * 10, outcomes=[result])])


class CycleTests(unittest.TestCase):
    def test_validation_cannot_change_policy(self):
        rows = [sample(i, (0, 1)) for i in range(6)]
        first = train(rows, 1)
        rows[-1] = sample(5, (1, 0))
        second = train(rows, 1)
        self.assertEqual(first["weights"], second["weights"])
        self.assertEqual(first["validation"]["gated"], 1)
        self.assertEqual(second["validation"]["gated"], 0)
        self.assertFalse(trust([], vector(rows[0]["forks"][0])))

    def test_negative_evidence_preserves_fast(self):
        model = train([sample(i, (1, 0)) for i in range(6)], 2)
        self.assertEqual(model["validation"]["gated"], 2)
        self.assertEqual(model["validation"]["accepted"], 0)

    def test_duplicate_board_rejected(self):
        with self.assertRaises(ValueError):
            train([sample(1, (0, 1))]*2, 1)

    def test_reserved_ranges_survive_incomplete_runs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "v20"
            with reserve(root, "forks", 100, 10):
                with self.assertRaises(ValueError):
                    with reserve(root, "cycle", 109, 2):
                        pass
            with reserve(root, "cycle", 110, 2):
                pass

    def test_only_discordant_wins_count(self):
        win = dict(actor="RED", winners={"a": "BLUE", "b": "RED"}, changes={"b": ["A", "B"]})
        tie = dict(actor="RED", winners={"a": "RED", "b": "RED"}, changes={"b": None})
        self.assertEqual(summarize([win]*5 + [tie]*5, "a", "b")["sign_p"], 1/32)
