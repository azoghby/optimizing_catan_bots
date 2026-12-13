"""Keep public board changes and the acting seat's hand separate in plan-switch tests."""
from collections import Counter
import unittest

from catanatron import Color, Game
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionType as T
from bots.bot import choose
from bots.land_strategy import LandPlan
from bots.player import BotPlayer
from .test_trades import set_hand
from bots.trade_policy import PublicSeat, TradeTable


class PlanPivotTests(unittest.TestCase):
    def test_purchase_pivots_when_only_nearby_site_is_taken(self):
        game = Game([BotPlayer(c) for c in Color], seed=4)
        while game.state.is_initial_build_phase:
            game.execute(game.playable_actions[0])
        hero, rival, *_ = game.state.colors
        game.execute(Action(hero, T.ROLL, None))
        board = game.state.board
        for edge in ((11, 12), (11, 32), (32, 33)):
            board.build_road(rival, edge)
        hand = (2, 1, 1, 1, 1)
        set_hand(game, hero, hand)
        seats = tuple(PublicSeat(c, 4, 0) for c in game.state.colors)
        table = TradeTable(seats, hero, own_points=4, bank=(15,) * 5)

        def decide():
            return choose(hero, list(hand), board, generate_playable_actions(game.state), True, table)

        self.assertEqual(decide(), Action(hero, T.BUILD_ROAD, (13, 34)))
        board.build_settlement(rival, 33)
        self.assertEqual(decide().action_type, T.BUY_DEVELOPMENT_CARD)

    def test_award_goal_disappears_when_holder_adds_one_road(self):
        board = Game([BotPlayer(c) for c in Color], seed=1).state.board
        hero, rival, *_ = Color
        rival_path = (0, 5, 4, 3, 12, 11, 32)
        own_path = (6, 1, 2, 9, 10)
        for color, path in ((hero, own_path), (rival, rival_path[:-1])):
            board.build_settlement(color, path[0], initial_build_phase=True)
            for a, b in zip(path, path[1:]):
                board.build_road(color, (a, b))
        table = TradeTable(tuple(PublicSeat(c, 6, 2) for c in Color), hero, own_points=8)
        def plan():
            return LandPlan(hero, (1, 1, 0, 1, 1), board, table, Counter())

        self.assertEqual(plan().award_cost, (2, 2, 0, 0, 0))
        self.assertIn(plan().award_cost, dict(plan().goals))
        board.build_road(rival, (11, 32))
        self.assertIsNone(plan().award_cost)
        self.assertNotIn((2, 2, 0, 0, 0), dict(plan().goals))
