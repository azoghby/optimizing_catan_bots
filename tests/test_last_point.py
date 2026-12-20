from dataclasses import replace
import unittest

from catanatron.models.enums import ActionType as T

from bots.last_point import LastPoint, Fast211, draw_option
from bots.trade_policy import PublicSeat, TradeTable
from .test_trades import opening, set_hand, set_public_points


class LastPointTests(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.color = self.game.state.current_color()
        set_public_points(self.game, self.color, 9)
        for rival in self.game.state.colors[1:]:
            set_hand(self.game, rival, (0,)*5)
        self.hand = (0,0,5,3,0)
        set_hand(self.game, self.color, self.hand)

    def decide(self, policy):
        return policy(self.color).decide(self.game, self.game.playable_actions)

    def test_port_then_draw_without_reading_the_deck(self):
        self.assertEqual(self.decide(Fast211).action_type, T.END_TURN)
        move = self.decide(LastPoint)
        self.assertEqual(move.action_type, T.MARITIME_TRADE)
        self.assertEqual(move.value, ("SHEEP",)*4 + ("ORE",))
        self.game.state.development_listdeck.reverse()
        self.assertEqual(self.decide(LastPoint), move)
        self.game.execute(move)
        self.assertEqual(self.decide(LastPoint).action_type, T.BUY_DEVELOPMENT_CARD)

    def test_unchanged_at_eight_or_with_winning_city(self):
        set_public_points(self.game, self.color, 8)
        self.assertEqual(self.decide(LastPoint), self.decide(Fast211))
        set_public_points(self.game, self.color, 9)
        set_hand(self.game, self.color, (4,0,0,2,3))
        self.assertEqual(self.decide(LastPoint).action_type, T.BUILD_CITY)

    def test_no_point_no_stock_or_no_deck(self):
        rival = self.game.state.colors[1]
        table = TradeTable((PublicSeat(self.color,9,8), PublicSeat(rival,6,0)),
                           self.color, own_points=9, bank=(12,)*5, unseen_development=(1,1,0,0,0))

        def option(t):
            return draw_option(self.color,self.hand,self.game.state.board,self.game.playable_actions,t)

        self.assertEqual(option(table)[1], .5)
        self.assertIsNone(option(replace(table, unseen_development=(2,0,0,0,0))))
        self.assertIsNone(option(replace(table, bank=(12,12,12,12,0))))
        self.assertIsNone(option(replace(table, seats=(table.seats[0],PublicSeat(rival,6,0,dev_count=2)))))
