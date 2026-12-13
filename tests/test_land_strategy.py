"""Reproducible expansion and award decisions on the seed-one board."""
import unittest
from collections import Counter
from dataclasses import replace

from catanatron.models.enums import Action, ActionType as T

from bots.land_strategy import LandPlan
from .test_trades import opening
from bots.trade_policy import PublicSeat, TradeTable


class LandPositions(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.board = self.game.state.board
        self.player, self.rival = self.game.state.colors[:2]

    def plan(self, points=5, hand=(1, 1, 1, 1, 0)):
        production = Counter()
        for node, (owner, kind) in self.board.buildings.items():
            if owner == self.player:
                production.update(self.board.map.node_production[node])
                if kind == "CITY":
                    production.update(self.board.map.node_production[node])
        seats = tuple(PublicSeat(c, 2, 4) for c in self.game.state.colors)
        table = TradeTable(seats, self.player, own_points=points)
        return LandPlan(self.player, hand, self.board, table, production)

    def test_one_rival_road_changes_which_settlement_to_build(self):
        for edge in [(0, 5), (13, 34), (33, 34)]:
            self.board.build_road(self.player, edge)
        self.board.build_road(self.rival, (11, 12))
        def choice():
            plan = self.plan()
            return max(plan.sites, key=lambda n: plan.score(Action(self.player, T.BUILD_SETTLEMENT, n)))
        self.assertEqual(choice(), 34)
        self.board.build_road(self.rival, (11, 32))
        self.assertEqual(choice(), 33)

    def test_blocked_production_changes_city_upgrade(self):
        def city():
            plan = self.plan()
            return max(plan.own, key=lambda n: plan.score(Action(self.player, T.BUILD_CITY, n)))
        self.assertEqual(city(), 0)
        self.board.robber_coordinate = (1, 0, -1)  # Blue's ore 9 is blocked.
        self.assertEqual(city(), 14)

    def test_two_road_finish_and_counterplay(self):
        for edge in [(0, 5), (5, 16)]:
            self.board.build_road(self.player, edge)
        first = (16, 21)
        plan = self.plan(points=8, hand=(2, 2, 0, 0, 0))
        self.assertEqual(plan.road_distance(first), 1)
        self.assertGreaterEqual(plan.score(Action(self.player, T.BUILD_ROAD, first)), 10)
        self.board.build_road(self.player, first)
        plan = self.plan(points=8)
        last = (21, 43)
        self.assertEqual(plan.road_distance(last), 0)
        self.assertGreaterEqual(plan.score(Action(self.player, T.BUILD_ROAD, last)), 100)
        self.board.build_road(self.player, last)
        self.assertEqual(self.board.road_color, self.player)

    def test_public_deck_count_removes_impossible_purchase_goal(self):
        plan = self.plan()
        plan.table = replace(plan.table, unseen_development=(0, 1, 0, 0, 0),
                             seats=tuple(replace(s, dev_count=int(s.color == self.rival))
                                         for s in plan.table.seats))
        self.assertNotIn((0, 0, 1, 1, 1), dict(plan.goals))
        self.assertIn((0, 0, 0, 2, 3), dict(plan.goals))

    def test_specialized_port_rewards_matching_surplus(self):
        plan = self.plan()
        node = next(iter(self.board.map.port_nodes["WOOD"]))
        plan.production["WOOD"] = 0.
        poor = plan.port_gain(node)
        plan.production["WOOD"] = .5
        self.assertGreater(plan.port_gain(node), poor + .08)

    def test_opening_roads_prefer_a_reachable_second_step(self):
        plan = self.plan()
        scores = {edge: plan.road_value(edge) for edge in self.board.buildable_edges(self.player)}
        self.assertEqual(scores[(1, 2)], 0)  # runs into the orange settlement
        self.assertGreater(scores[(13, 34)], 0)
