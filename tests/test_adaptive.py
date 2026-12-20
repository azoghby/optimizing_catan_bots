"""Adaptive midgame switches use public information and protect certain builds."""
from dataclasses import replace
import unittest

from catanatron.models.enums import Action, ActionType as T, RESOURCES
from bots.adaptive import AdaptivePlan, Adaptive, Fast211
from bots.land_strategy import DEVELOPMENT, ROAD, LandPlan
from bots.trade_policy import PublicSeat, TradeTable
from .test_trades import opening, set_hand, set_public_points


class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.color, rival, *others = self.game.state.colors
        seats = (PublicSeat(self.color, 5, 5, knights=2), PublicSeat(rival, 5, 5),
                 *(PublicSeat(c, 4, 5) for c in others))
        self.table = TradeTable(seats, self.color, own_points=5, unseen_development=(10, 4, 2, 2, 2))
        self.income = dict.fromkeys(RESOURCES, .1)

    def plan(self, hand, table=None):
        return AdaptivePlan(self.color, hand, self.game.state.board, table or self.table, self.income)

    def bonus(self, hand, table=None):
        action = Action(self.color, T.BUY_DEVELOPMENT_CARD, None)
        scores = {action: 0.}
        self.plan(hand, table).adjust_purchases(scores)
        return scores[action]

    def test_switches_when_army_is_out_of_reach_or_knights_already_held(self):
        base = self.bonus(DEVELOPMENT)
        self.assertGreater(base, 0.)
        self.assertLess(self.bonus(DEVELOPMENT, replace(self.table, own_knights_in_hand=1)), base)
        own, rival, *rest = self.table.seats
        distant = replace(self.table, seats=(own, replace(rival, knights=6, has_army=True), *rest))
        self.assertLess(self.bonus(DEVELOPMENT, distant), base)

    def test_deck_and_opportunity_cost(self):
        rich = replace(self.table, unseen_development=(3, 5, 0, 1, 1))
        self.assertGreater(self.bonus(DEVELOPMENT, rich), self.bonus(DEVELOPMENT))
        self.assertEqual(self.bonus((0, 0, 1, 2, 2), rich), 0.)
        self.income["ORE"] = 0.
        self.assertGreater(self.bonus((0, 0, 1, 2, 2), rich), 0.)

    def test_paid_road_can_delay_a_settlement_but_free_roads_are_unchanged(self):
        plan = self.plan((1, 1, 1, 0, 0))
        plan.sites = {10}
        self.assertTrue(plan.displaces_build(ROAD))
        edge = next(iter(plan.board.buildable_edges(self.color)))
        action = Action(self.color, T.BUILD_ROAD, edge)
        self.assertEqual(plan.score(action, True), LandPlan.score(plan, action, True))
        self.assertLess(plan.score(action), LandPlan.score(plan, action))

    def test_endgame_delegates_to_fast(self):
        set_public_points(self.game, self.color, 9)
        set_hand(self.game, self.color, (1, 1, 1, 2, 3))
        legal = self.game.playable_actions
        self.assertEqual(Adaptive(self.color).decide(self.game, legal),
                         Fast211(self.color).decide(self.game, legal))

    def test_road_race_switches_to_city_when_rival_can_retake(self):
        board = self.game.state.board
        rival = self.game.state.colors[1]
        for edge in ((0, 5), (5, 16), (16, 21)):
            board.build_road(self.color, edge)
        for edge in ((1, 2), (3, 12)):
            board.build_road(rival, edge)
        hand = (1, 1, 0, 2, 3)
        set_hand(self.game, self.color, hand)
        actions = self.game.playable_actions

        def choose(holdings, points):
            seats = tuple(replace(s, hand_size=4, holdings=holdings) if s.color == rival else s
                          for s in self.table.seats)
            table = replace(self.table, seats=seats, own_points=points, bank=(15,) * 5)
            bot = Adaptive(self.color)
            bot.pressure = None
            move = bot.select_move(self.color, list(hand), board, actions, True, table)
            self.assertIn(move, actions)
            return move.action_type

        self.assertEqual(choose((0, 0, 2, 2, 0), 5), T.BUILD_ROAD)
        self.assertEqual(choose((2, 2, 0, 0, 0), 5), T.BUILD_CITY)
        self.assertEqual(choose((2, 2, 0, 0, 0), 8), T.BUILD_ROAD)

    def test_army_reserve_switches_real_purchase_back_to_expansion(self):
        hand = (2, 1, 1, 1, 2)
        set_hand(self.game, self.color, hand)
        actions = self.game.playable_actions

        def choose(policy, reserve):
            own, *others = self.table.seats
            table = replace(self.table, seats=(replace(own, dev_count=reserve), *others),
                            bank=(15,) * 5, own_knights_in_hand=reserve,
                            unseen_development=(12 - reserve, 5, 2, 2, 2))
            bot = policy(self.color)
            bot.pressure = None
            move = bot.select_move(self.color, list(hand), self.game.state.board, actions, True, table)
            self.assertIn(move, actions)
            return move.action_type

        self.assertEqual(choose(Fast211, 0), T.BUILD_ROAD)
        self.assertEqual(choose(Adaptive, 0), T.BUY_DEVELOPMENT_CARD)
        self.assertEqual(choose(Adaptive, 1), T.BUILD_ROAD)
