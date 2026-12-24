from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import json

from evaluations.r_cycle import cycle, snapshot


def pair(seed):
    return dict(seed=seed, x_a=dict(pips=17), x_b=dict(pips=20), winner_a=0, winner_b=1,
                max_ms_a=1, max_ms_b=2)


class LearningCycle(TestCase):
    def test_runtime_independent_digest(self):
        prior = dict(schema=1, weights=dict(pips=0.))
        start = snapshot([], prior)
        updated = snapshot([pair(1)], prior)
        self.assertGreater(updated["weights"]["pips"], start["weights"]["pips"])
        self.assertEqual(updated, snapshot([dict(pair(1), max_ms_a=90)], prior))
        with self.assertRaises(ValueError):
            snapshot([pair(1), pair(1)], prior)

    def test_next_batch_is_never_in_own_fit(self):
        model = dict(schema=1, weights=dict(pips=0.), training_sha256="prior")
        with TemporaryDirectory() as d, patch("evaluations.r_cycle.intervention", pair), \
                patch("evaluations.r_cycle.print"), patch.object(Path, "read_text", autospec=True,
                side_effect=self.reader(Path.read_text, model)):
            folder = Path(d)
            cycle(folder, 480, 16, 2, 1)
            metrics = json.loads((folder / "metrics.json").read_text())
            self.assertEqual([m["train"] for m in metrics], [0, 16])
            self.assertEqual([m["learned"]["switches"] for m in metrics], [0, 16])
            cycle(folder, 480, 16, 2, 1)
            self.assertEqual(metrics, json.loads((folder / "metrics.json").read_text()))

    @staticmethod
    def reader(read, model):
        return lambda path: json.dumps(model) if path.name == "r_opening_1.json" else read(path)
