import unittest
from dataclasses import replace
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T
from evaluations.goal_savings import before_bank
from . import test_goal_payment as fixtures


class Savings(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.PaymentTests()
        self.f.deal((4,0,0,2,2))
        self.move = Action(self.f.hero, T.MARITIME_TRADE, ("WOOD",)*4+("ORE",))

    def bid(self, predict=lambda *x: .5):
        return before_bank(self.f.game, self.move, self.f.table, self.f.memory, predict)

    @patch("evaluations.goal_savings.choose", side_effect=lambda *a:a[3][-1])
    def test_price_and_no_repeat(self, _):
        self.assertEqual(self.bid().value, fixtures.WOOD + fixtures.ORE)
        bid = self.bid(lambda s,h,v: .7 if v[0] == 2 else .2)
        self.assertEqual(bid.value[0], 2)
        self.f.respond(bid)
        self.assertIsNone(self.bid())

    def test_no_credible_supplier(self):
        self.f.deal((4,0,0,2,2), fixtures.BRICK)
        self.assertIsNone(self.bid())

    def test_protect_close(self):
        self.f.table = replace(self.f.table, own_points=7)
        self.assertIsNone(self.bid())

    def test_no_low_probability_bids(self):
        self.assertIsNone(self.bid(lambda *x: .01))
