"""Bounded bids and actual confirmations from a public OpenHex rival."""
import unittest

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionRecord, ActionType as T

from evaluations.goal_opposition import Rival, bid, history
from .test_trades import opening, set_hand, set_public_points


WOOD = (1, 0, 0, 0, 0)
BRICK = (0, 1, 0, 0, 0)
SHEEP = (0, 0, 1, 0, 0)
ORE = (0, 0, 0, 0, 1)
EMPTY = (0,) * 5


class OppositionTests(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.s = self.game.state
        self.hero, self.seller, self.other, last = self.s.colors
        for c in self.s.colors:
            set_hand(self.game, c, EMPTY)
        set_hand(self.game, self.hero, (1, 1, 0, 2, 2))
        set_hand(self.game, self.seller, ORE)
        self.worlds = {self.seller: (ORE,)}

    def respond(self, accepted):
        while self.s.current_color() != self.hero:
            kind = T.ACCEPT_TRADE if self.s.current_color() in accepted else T.REJECT_TRADE
            self.game.execute(next(a for a in self.game.playable_actions if a.action_type == kind))

    def test_second_price_after_decline(self):
        first = bid(self.game, self.hero, self.worlds, False)
        self.assertIn(first.value, (WOOD + ORE, BRICK + ORE))
        self.assertTrue(is_valid_action(self.game.playable_actions, self.s, first))
        self.game.execute(first)
        self.respond([])
        retry = bid(self.game, self.hero, self.worlds, False)
        self.assertNotEqual(first, retry)
        self.assertIn(retry.value, (WOOD + ORE, BRICK + ORE))

    def test_no_bids_with_empty_supply_or_bank_contradiction(self):
        self.assertIsNone(bid(self.game, self.hero, {}, True))
        set_hand(self.game, self.seller, EMPTY)
        self.assertIsNone(bid(self.game, self.hero, self.worlds, True))

    def test_cannot_combine_two_sellers(self):
        set_hand(self.game, self.other, ORE)
        self.worlds[self.other] = (ORE,)
        move = bid(self.game, self.hero, self.worlds, True)
        self.assertEqual(move.value[5:], ORE)

    def test_unique_bids_are_bounded_and_reset_on_roll(self):
        for n in range(12):
            p, q = divmod(n, 4)
            terms = tuple(int(j == p) for j in range(5)) + tuple(
                int(j == (p + q + 1) % 5) for j in range(5))
            self.s.action_records.append(ActionRecord(Action(self.hero, T.OFFER_TRADE, terms), None))
        self.assertIsNone(bid(self.game, self.hero, self.worlds, True))
        self.s.action_records.append(ActionRecord(Action(self.hero, T.ROLL, (1, 2)), (1, 2)))
        self.assertFalse(history(self.s, self.hero))
        self.assertIsNotNone(bid(self.game, self.hero, self.worlds, True))

    def test_swap_of_unobserved_hands_cannot_change_bid(self):
        set_hand(self.game, self.other, SHEEP)
        first = bid(self.game, self.hero, self.worlds, True)
        set_hand(self.game, self.seller, SHEEP)
        set_hand(self.game, self.other, ORE)
        self.assertEqual(first, bid(self.game, self.hero, self.worlds, True))

    def test_close_with_trailing_supplier_and_build(self):
        set_hand(self.game, self.other, ORE)
        set_public_points(self.game, self.seller, 9)
        self.game.execute(Action(self.hero, T.OFFER_TRADE, WOOD + ORE))
        self.respond([self.seller, self.other])
        answer = Rival(self.hero).decide(self.game, self.game.playable_actions)
        self.assertEqual(answer.action_type, T.CONFIRM_TRADE)
        self.assertEqual(answer.value[-1], self.other)
        self.game.execute(answer)
        self.assertTrue(any(a.action_type == T.BUILD_CITY for a in self.game.playable_actions))

    def test_decline_deal_that_breaks_our_city_payment(self):
        set_hand(self.game, self.hero, (0, 0, 0, 2, 3))
        set_hand(self.game, self.seller, WOOD)
        self.game.execute(Action(self.hero, T.OFFER_TRADE, ORE + WOOD))
        self.respond([self.seller])
        answer = Rival(self.hero).decide(self.game, self.game.playable_actions)
        self.assertEqual(answer.action_type, T.CANCEL_TRADE)

    def test_counter_cannot_repeat_on_a_revised_bid(self):
        from unittest.mock import patch
        from bots.practice import Normal
        counter = Action(self.other, T.COUNTER_TRADE, WOOD + ORE)
        self.s.action_records.append(ActionRecord(counter, None))
        set_hand(self.game, self.other, ORE)
        self.game.execute(Action(self.hero, T.OFFER_TRADE, BRICK + ORE))
        self.game.execute(next(a for a in self.game.playable_actions if a.action_type == T.REJECT_TRADE))
        self.assertEqual(self.s.current_color(), self.other)
        with patch.object(Normal, "decide", return_value=counter), \
                patch("evaluations.goal_opposition.close", return_value=None):
            answer = Rival(self.other).decide(self.game, self.game.playable_actions)
        self.assertEqual(answer.action_type, T.REJECT_TRADE)
