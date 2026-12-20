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
