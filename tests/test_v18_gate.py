import unittest
from collections import Counter

from evaluations.v18_gate import V17, latency, pair, schedule, summarize


class PilotTests(unittest.TestCase):
    def test_schedule(self):
        self.assertEqual(len({schedule(i)[:2] for i in range(12)}), 12)
        self.assertEqual(len({schedule(i)[2] for i in (1, 13, 25)}), 3)

    def test_paired_interval_and_missing_games(self):
        def result(a, b):
            return dict(actor="RED", v17_winner=a, v18_winner=b)
        rows = [result("RED", "RED"), result("WHITE", "RED"), result("BLUE", "ORANGE")]
        self.assertEqual(summarize(rows)["paired_difference"], 1/3)
        self.assertEqual(summarize(rows)["gained"], 1)
        self.assertEqual(summarize(rows)["lost"], 0)
        self.assertLess(summarize(rows[:1])["hoeffding_95"][0], 0)
        self.assertIsNone(summarize(rows+[result(None, "RED")])["paired_difference"])

    def test_tail_latency(self):
        self.assertEqual(latency(Counter({25:19, 150:1})), dict(calls=20,p95_ms_upper=2.5))

    def test_same_policy_paired_replica(self):
        row, a, b = pair(2, 18_499_999, V17)
        self.assertIsNotNone(row["v17_winner"])
        self.assertEqual(row["v17_winner"], row["v18_winner"])
        self.assertEqual(sum(a.values()), sum(b.values()))
