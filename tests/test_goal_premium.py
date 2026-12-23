"""Narrow 2-for-1 pricing decisions on the normal and ladder entry points."""
import unittest

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionRecord, ActionType as T
from bots.practice import Expert
from evaluations.goal_guarded import Candidate as Guard
from evaluations.goal_premium import Candidate, reprice
from .test_trades import opening, set_hand, set_public_points


WOOD = (1, 0, 0, 0, 0)
BRICK = (0, 1, 0, 0, 0)
WHEAT = (0, 0, 0, 1, 0)
PAIR = (0, 2, 0, 0, 0)


class Combined(Candidate, Guard):
    pass


class Premium(unittest.TestCase):
    def setUp(self):
        self.g = opening()
        self.p, self.h = self.g.state.colors[:2]

    def offer(self, hand, give=PAIR, get=WHEAT):
        set_hand(self.g, self.p, get)
        set_hand(self.g, self.h, hand)
        self.g.execute(Action(self.p, T.OFFER_TRADE, get + give))
        return next(a for a in self.g.playable_actions if a.action_type == T.ACCEPT_TRADE)

    def test_decline_two_for_one_without_nearby_purchase(self):
        take = self.offer(PAIR)
        actions = self.g.playable_actions
        self.assertEqual(Expert(self.h).decide(self.g, actions), take)
        for cls in (Candidate, Combined):
            move = cls(self.h).decide(self.g, actions)
            self.assertEqual(move.action_type, T.REJECT_TRADE)
            self.assertIn(move, actions)

    def test_keep_premium_for_immediate_city(self):
        take = self.offer((0, 2, 0, 1, 3))
        self.assertEqual(reprice(self.g, self.g.playable_actions, take), take)

    def test_keep_offturn_price_one_card_from_development(self):
        take = self.offer((0, 2, 1, 0, 0))
        self.assertEqual(reprice(self.g, self.g.playable_actions, take), take)

    def test_keep_late_game_decisions(self):
        take = self.offer(PAIR)
        set_public_points(self.g, self.h, 8)
        self.assertEqual(reprice(self.g, self.g.playable_actions, take), take)

    def test_other_prices_unchanged(self):
        take = self.offer((1, 1, 0, 0, 0), give=(1, 1, 0, 0, 0))
        self.assertEqual(reprice(self.g, self.g.playable_actions, take), take)

    def test_first_bid_then_concession_in_game_twenty(self):
        # Roll 34. Expert had four brick and wanted wheat.
        set_hand(self.g, self.p, (0, 4, 0, 0, 0))
        set_hand(self.g, self.h, WHEAT)
        bid = Action(self.p, T.OFFER_TRADE, PAIR + WHEAT)
        even = reprice(self.g, self.g.playable_actions, bid)
        self.assertEqual(even.value, BRICK + WHEAT)
        self.assertTrue(is_valid_action(self.g.playable_actions, self.g.state, even))
        self.g.state.action_records.append(ActionRecord(even, None))
        self.assertEqual(reprice(self.g, self.g.playable_actions, bid), bid)

    def test_preserve_paid_road(self):
        set_hand(self.g, self.p, (0, 3, 0, 0, 0))
        bid = Action(self.p, T.OFFER_TRADE, PAIR + WOOD)
        self.assertEqual(reprice(self.g, self.g.playable_actions, bid), bid)

    def test_preserve_discard_protection(self):
        set_hand(self.g, self.p, (0, 8, 0, 0, 0))
        bid = Action(self.p, T.OFFER_TRADE, PAIR + WHEAT)
        self.assertEqual(reprice(self.g, self.g.playable_actions, bid), bid)
