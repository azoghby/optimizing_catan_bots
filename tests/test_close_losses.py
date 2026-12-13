"""A funded fourth road changes a public eight-point decision on seed one."""

import unittest

from catanatron.models.enums import ActionType as T
from .test_trades import decide, opening, set_hand, set_public_points


class RoadFinish(unittest.TestCase):
    def test_bank_for_four_roads_before_making_an_offer(self):
        game = opening()
        color = game.state.current_color()
        set_public_points(game, color, 8)
        set_hand(game, color, (4, 3, 4, 0, 0))
        moves = []
        for _ in range(5):
            move = decide(game)
            moves.append(move.action_type)
            game.execute(move)
        self.assertEqual(moves.count(T.MARITIME_TRADE), 1)
        self.assertEqual(moves.count(T.BUILD_ROAD), 4)
        self.assertEqual(game.winning_color(), color)

    def test_three_roads_are_short_of_award(self):
        game = opening()
        color = game.state.current_color()
        set_public_points(game, color, 8)
        set_hand(game, color, (3, 3, 0, 0, 0))
        self.assertEqual(decide(game).action_type, T.OFFER_TRADE)
