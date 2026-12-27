"""Synthetic compact screens. No engine, policy imports or local games."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evaluations import v3_scorecard as scores


def fixture():
    def arm(bits):
        return dict(actions="a"*64, offers=1, moves=100, latency_ms=[0, 1, 2, 3.5],
                    hero=dict.fromkeys(scores.COUNTERS, 0),
                    all_seats=dict.fromkeys(scores.COUNTERS, 0), outcomes=bits)
    source = dict(start=0, count=16, digest="f"*64, revision="0"*40,
                  fields=["mixed", "normal"], policies=["z", "a", "b"])
    arms = dict(a=arm("1111000010000000"), b=arm("0000000000000001"), z=arm("0000000000000001"))
    return {"sample": dict(source=source, arms=arms)}


class ScorecardTest(unittest.TestCase):
    def test_direction_grid_and_shared_control(self):
        report = scores.summarize(fixture())
        self.assertEqual((report["boards"], report["games"]), (16, 48))
        trials = report["screens"]["sample"]["trials"]
        a = trials["a"]
        self.assertEqual((a["control_wins"], a["wins"], a["gains"], a["losses"]), (1, 5, 5, 1))
        self.assertEqual((a["p"], a["delta_pp"]), (14/64, 25))
        self.assertEqual(a["fields"]["mixed"]["p"], 2/32)
        self.assertEqual(a["fields"]["normal"]["losses"], 1)
        self.assertEqual(a["seats"]["0"]["gains"], 2)
        self.assertEqual(a["seats"]["3"]["losses"], 1)
        self.assertEqual(trials["b"]["p"], 1)
        for group in ("fields", "seats"):
            for key in ("boards", "control_wins", "wins", "gains", "losses"):
                self.assertEqual(sum(cell[key] for cell in a[group].values()), a[key])

    def test_corrupt_or_missing_final_arm(self):
        for key, value in (("outcomes", "0"*15), ("outcomes", "0"*15+"2"),
                           ("outcomes", [0]*16), ("offers", 120), ("moves", True),
                           ("actions", "g"*64), ("latency_ms", [0, 1, 2, float("inf")]),
                           ("latency_ms", [1, 3, 2, 4]), ("hero", {}), ("all_seats", None)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                data = fixture()
                data["sample"]["arms"]["b"][key] = value
                scores.summarize(data)
        data = fixture()
        data["sample"]["arms"]["b"]["hero"]["forks"] = 2
        with self.assertRaises(ValueError):
            scores.summarize(data)
        del data["sample"]["arms"]["b"]
        with self.assertRaises(ValueError):
            scores.summarize(data)

    def test_grid_and_overlap(self):
        for key, value in (("fields", ["a", "a"]), ("fields", ["pressure"]),
                           ("policies", ["z", "a", "b", "b"]), ("count", 15),
                           ("start", True), ("digest", "a")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                data = fixture()
                data["sample"]["source"][key] = value
                scores.summarize(data)
        data = fixture()
        data["second"] = deepcopy(data["sample"])
        data["second"]["source"]["start"] = 15
        with self.assertRaises(ValueError):
            scores.summarize(data)
        data["second"]["source"]["start"] = 16
        self.assertEqual(scores.summarize(data)["games"], 96)

    def test_reject_duplicate_keys_and_truncation(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "scores.json"
            for text in ('{"x":1,"x":2}', '{"sample":', '{}'):
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    scores.read(path)


if __name__ == "__main__":
    unittest.main()
