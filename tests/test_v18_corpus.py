import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evaluations.v18_corpus import sample, split_for_seed, SPLITS


def decision(seed, move, kind="BUILD_CITY", points=3, source="mixed"):
    base = ["BLUE", kind, 12]
    return dict(source=source, board=f"{source}-{seed}", seed=seed, move=move, seat="BLUE",
                points=points, bookmarked=False, observed_actor_win=1,
                recorded_action=json.dumps(base), baseline_action=json.dumps(base),
                available_representatives=json.dumps([base, ["BLUE", "END_TURN", None]]))


class CorpusTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "index.csv"
        self.seeds = {s: next(i for i in range(100) if split_for_seed(i) == s) for s in SPLITS}

    def write(self, records):
        with self.path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)

    def test_same_seed_always_grouped_and_private_rows_opt_in(self):
        records = [decision(seed, 1, source=source) for seed in self.seeds.values()
                   for source in ("v_15", "mixed", "private.sqlite")]
        self.write(records)
        rows, audit = sample(self.path, 100)
        self.assertEqual((len(rows), audit["excluded"]), (6, 3))
        self.assertEqual(len(sample(self.path, 100, include_local=True)[0]), 9)
        for split, seed in self.seeds.items():
            self.assertEqual({r["seed"] for r in rows if r["split"] == split}, {seed})

    def test_training_balances_action_and_stage_and_ignores_results(self):
        seed = self.seeds["train"]
        records = [decision(seed, i) for i in range(1, 21)]
        records += [decision(seed, 21, points=7), decision(seed, 22, kind="BUILD_SETTLEMENT")]
        self.write(records)
        rows, _ = sample(self.path, 3)
        self.assertEqual(len({(r["points"], r["baseline_action"][1]) for r in rows}), 3)
        self.write([dict(r, observed_actor_win=0) for r in reversed(records)])
        other, _ = sample(self.path, 3)
        self.assertEqual([r["move"] for r in rows], [r["move"] for r in other])

    def test_reject_duplicate_or_conflicting_board(self):
        row = decision(1, 1)
        for invalid in (row, dict(row, seed=2, move=2)):
            self.write([row, invalid])
            with self.assertRaises(ValueError):
                sample(self.path, 10)
