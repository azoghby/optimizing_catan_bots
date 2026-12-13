from dataclasses import replace
import unittest

from catanatron.models.enums import ActionType as T
from bots.army_draw import point_draw_chance
from bots.bot import choose
from .test_trades import opening, set_hand
from bots.trade_policy import PublicSeat, TradeTable


class ArmyPurchases(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.color, self.rival, *others = self.game.state.colors
        self.seats = [
            PublicSeat(self.color, 6, 7, knights=2),
            PublicSeat(self.rival, 7, 3, knights=2, race_bonus=1.5),
            *(PublicSeat(c, 5, 5) for c in others),
        ]
        self.pool = (9, 4, 0, 1, 1)

    def action(self, hand, points=6, held=0):
        set_hand(self.game, self.color, hand)
        table = TradeTable(tuple(self.seats), self.color, own_points=points, bank=(14,)*5,
                           own_knights_in_hand=held, unseen_development=self.pool)
        return choose(self.color, list(hand), self.game.state.board, self.game.playable_actions,
                      True, table).action_type

    def test_pacing_army_can_outweigh_city_but_reserve_and_played_count_matter(self):
        hand = (0, 0, 2, 2, 3)
        self.assertEqual(self.action(hand), T.BUY_DEVELOPMENT_CARD)
        self.assertEqual(self.action(hand, held=1), T.BUILD_CITY)
        self.seats[0] = replace(self.seats[0], knights=1)
        self.assertEqual(self.action(hand), T.BUILD_CITY)

    def test_holder_buys_cover_only_if_a_rival_can_overtake(self):
        hand = (0, 0, 1, 2, 2)
        self.pool = (7, 2, 0, 0, 0)
        self.seats[0] = replace(self.seats[0], has_army=True, knights=3)
        self.seats[1] = replace(self.seats[1], knights=1, dev_count=2)
        self.assertEqual(self.action(hand), T.END_TURN)
        self.seats[1] = replace(self.seats[1], knights=3)
        self.assertEqual(self.action(hand), T.BUY_DEVELOPMENT_CARD)

    def test_many_knights_removed_increases_value_of_vp_draw(self):
        hand = (0, 0, 1, 3, 3)
        self.seats[0] = replace(self.seats[0], points=8, has_army=True, knights=4)
        self.seats[1] = replace(self.seats[1], points=8, knights=0)
        self.pool = (9, 4, 0, 0, 0)
        self.assertEqual(self.action(hand, points=8), T.BUILD_CITY)
        self.pool = (1, 4, 0, 0, 0)
        self.assertEqual(self.action(hand, points=8), T.BUY_DEVELOPMENT_CARD)
        self.assertEqual(self.action(hand, points=9), T.BUILD_CITY)

    def test_hidden_vp_held_by_ongoing_rivals_bounds_draws(self):
        self.seats[1] = replace(self.seats[1], points=9, dev_count=1)
        table = TradeTable(tuple(self.seats), self.color)
        pool = (2, 2, 0, 0, 0)
        self.assertAlmostEqual(point_draw_chance(table, self.color, pool), 2/3)
        self.assertAlmostEqual(point_draw_chance(table, self.color, pool, 2, 2), 1/3)
        self.seats[1] = replace(self.seats[1], points=8)
        table = replace(table, seats=tuple(self.seats))
        self.assertAlmostEqual(point_draw_chance(table, self.color, pool), 1/2)
        self.assertAlmostEqual(point_draw_chance(table, self.color, pool, 2, 2), 1/6)
