import unittest
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T

from bots.practice import Normal
from evaluations.v2field import Auction, Dealer, Skeptic, field_for
from tests.test_trades import opening, set_hand, set_public_points

WOOD = (1, 0, 0, 0, 0)
TWO_WOOD = (2, 0, 0, 0, 0)
WHEAT = (0, 0, 0, 1, 0)


def offer(hand=TWO_WOOD, pay=WOOD):
    game = opening()
    active, responder = game.state.colors[:2]
    set_hand(game, active, hand)
    set_hand(game, responder, WHEAT)
    game.execute(Action(active, T.OFFER_TRADE, pay + WHEAT))
    return game, active, responder


class TransferTests(unittest.TestCase):
    def test_rotation(self):
        for i in range(4):
            draw = field_for(930, i)
            self.assertIsNone(draw[i])
            self.assertCountEqual(draw, [None, Auction, Dealer, Skeptic])
            self.assertEqual(draw, field_for(930, i))
        self.assertEqual(len({field_for(i, 0) for i in range(100)}), 6)

    def test_wheat_premium_uses_the_responding_seat(self):
        # Exercise the super() proxy used at the table. It has no color field.
        game, active, responder = offer()
        accept = next(a for a in game.playable_actions if a.action_type == T.ACCEPT_TRADE)
        with patch.object(Normal, "decide", return_value=accept):
            move = Skeptic(responder).decide(game, game.playable_actions)
        self.assertEqual(move, Action(responder, T.COUNTER_TRADE, TWO_WOOD + WHEAT))
        game.execute(move)
        while game.state.current_color() != active:
            game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
        self.assertIn(Action(active, T.CONFIRM_TRADE, TWO_WOOD + WHEAT + (responder,)),
                      game.playable_actions)

    def test_wheat_premium_respects_hand_size_and_a_paid_premium(self):
        for hand, price, expected in ((WOOD, WOOD, T.REJECT_TRADE),
                                      (TWO_WOOD, TWO_WOOD, T.ACCEPT_TRADE)):
            with self.subTest(hand=hand):
                game, _, responder = offer(hand, price)
                accept = next(a for a in game.playable_actions if a.action_type == T.ACCEPT_TRADE)
                with patch.object(Normal, "decide", return_value=accept):
                    move = Skeptic(responder).decide(game, game.playable_actions)
                self.assertEqual(move.action_type, expected)
                game.execute(move)

    def test_dealer_can_counter_where_auction_declines(self):
        game, active, responder = offer()
        set_public_points(game, active, 9)
        counter = Action(responder, T.COUNTER_TRADE, TWO_WOOD + WHEAT)
        with patch.object(Normal, "decide", return_value=counter):
            self.assertEqual(Auction(responder).decide(game, game.playable_actions).action_type,
                             T.REJECT_TRADE)
            move = Dealer(responder).decide(game, game.playable_actions)
        self.assertEqual(move, counter)
        game.execute(move)
