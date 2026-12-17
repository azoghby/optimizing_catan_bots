import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evaluations.v20_report import reports, results


def board(seed, winner, candidate, change):
    return dict(seed=seed, actor="RED", seat=seed % 4, table=seed % 3,
                winners={"fast": winner, "policy": candidate}, changes={"policy": change})


class ReportTests(unittest.TestCase):
    def test_breakdowns_partition_boards_and_preserve_same_kind_changes(self):
        rows = [board(0, "BLUE", "RED", ["MOVE_ROBBER", "MOVE_ROBBER"]),
                board(1, "RED", "BLUE", ["END_TURN", "BUILD_ROAD"]),
                board(4, "RED", "RED", None)]
        report = results(rows)
        for key in ("tables", "seats", "first_changes"):
            for field in ("pairs", "gained", "lost", "changes"):
                self.assertEqual(sum(group[field] for group in report[key].values()),
                                 report["overall"][field])
        self.assertEqual(report["first_changes"]["MOVE_ROBBER -> MOVE_ROBBER"]["gained"], 1)
        self.assertEqual(report["seats"][1]["lost"], 1)
        self.assertEqual(report["lineups"][0], ("normal",)*3)

    def test_fast_table(self):
        row = board(0, "BLUE", "BLUE", None)
        row["table"] = 3
        self.assertEqual(results([row])["lineups"][3], ("fast25",)*3)

    def test_inconsistent_replay_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unchanged"):
            results([board(0, "RED", "BLUE", None)])

    def test_split_candidates_and_prevent_double_counting(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "trial.jsonl"
            row = board(0, "BLUE", "RED", ["END_TURN", "BUILD_ROAD"])
            row["winners"]["other"] = "BLUE"
            row["changes"]["other"] = None
            path.write_text(json.dumps(row))
            summary = dict(baseline="fast", results={n: dict(pairs=1) for n in row["changes"]})
            path.with_suffix(".json").write_text(json.dumps(summary))
            self.assertEqual([r["overall"]["gained"] for r in reports([path])], [1, 0])
            with self.assertRaisesRegex(ValueError, "Overlapping"):
                reports([path, path])
            path.write_text("")
            with self.assertRaisesRegex(ValueError, "count mismatch"):
                reports([path])
