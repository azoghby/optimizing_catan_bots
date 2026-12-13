from dataclasses import replace
import unittest

from catanatron.models.enums import ActionType as T

from bots.bot import choose
from .test_trades import opening, set_hand
from bots.trade_policy import PublicSeat, TradeTable


class PortCityPurchases(unittest.TestCase):
    def test_compare_buying_before_spending_four_sheep_for_ore(self):
        game = opening()
        color, rival, *others = game.state.colors
        hand = [0, 0, 5, 2, 2]
        set_hand(game, color, hand)
        seats = (PublicSeat(color, 6, 9, knights=2),
                 PublicSeat(rival, 7, 3, knights=2, race_bonus=1.5),
                 *(PublicSeat(c, 5, 5) for c in others))
        table = TradeTable(seats, color, own_points=6, bank=(14,)*5,
                           unseen_development=(9,4,0,1,1))

        def move(view):
            return choose(color, hand, game.state.board, game.playable_actions, True, view)

        incumbent = move(table)
        self.assertEqual(incumbent.action_type, T.MARITIME_TRADE)
        self.assertEqual(incumbent.value, ('SHEEP',) * 4 + ('ORE',))
        experiment = replace(table, compare_port_city=True)
        self.assertEqual(move(experiment).action_type, T.BUY_DEVELOPMENT_CARD)
        self.assertEqual(move(replace(experiment, own_knights_in_hand=1)), incumbent)
        self.assertEqual(move(replace(experiment, own_points=9)), incumbent)


if __name__ == '__main__':
    unittest.main()
