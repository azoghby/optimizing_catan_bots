import unittest

from evaluations.v24_fork_report import report
from evaluations.v24_forks import audit


class ForkTests(unittest.TestCase):
    def test_redirect_and_cancel(self):
        row = dict(seed=1, hero="RED", proposer="BLUE", rival=7,
                   counts={"ACCEPT_TRADE/REJECT_TRADE*": 1},
                   kinds=["ACCEPT_TRADE", "REJECT_TRADE"],
                   pairs=[[["RED", "RED", False], ["BLUE", "WHITE", True]],
                          [["WHITE", "RED", False], ["WHITE", None, False]]])
        result = report([row, dict(seed=2, counts={"REJECT_TRADE/REJECT_TRADE": 2})])
        self.assertEqual((result["responses"], result["changed"]), (3, 1))
        group = result["groups"]["all"]
        self.assertEqual(group["lost"], {"redirected": 1, "unfilled": 1})
        self.assertEqual(group["trial"]["immediate"], 1)
        self.assertIsNone(group["interval"])
        self.assertEqual(group["delta"], -0.5)
        with self.assertRaises(ValueError):
            report([row, row])

    def test_reproducible_branches(self):
        row = audit((74400000, 1))
        self.assertNotEqual(*row["actions"])
        self.assertEqual(row, audit((74400000, 1)))
