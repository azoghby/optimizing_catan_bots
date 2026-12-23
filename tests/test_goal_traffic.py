import unittest
from evaluations.hexbridge.traffic import activity


class Activity(unittest.TestCase):
    def test_counter_execution_and_acceptance_are_separate(self):
        a = activity([
            dict(type="diceRolled", player="a"),
            dict(type="tradeProposed", player="a"),
            dict(type="tradeAccepted", player="c"),
            dict(type="tradeProposed", player="b", counterTo=0),
            dict(type="tradeExecuted", player="b", partner="a", offering={"wood":1},
                 requesting={"sheep":2}),
        ], "abc")
        self.assertEqual(a["a"], dict(offers=1, own_turn=1, net_cards=-1))
        self.assertEqual(a["b"], dict(counters=1, other_turn=1, net_cards=1))
        self.assertEqual(a["c"], dict(acceptances=1))
