"""Contrasting midgame choices from the fixed seed-one board and public seat views."""
from dataclasses import replace
import unittest

from catanatron import Color, Game
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionType as T

from bots.bot import choose
from bots.land_strategy import LandPlan
from bots.player import BotPlayer
from .test_trades import opening, set_hand
from bots.trade_policy import PublicSeat, TradeTable
from bots.turn_search import contested_plenty_expansion


class MidgameChoices(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.board = self.game.state.board
        self.color, self.rival, *_ = self.game.state.colors
        self.seats = tuple(PublicSeat(c, 4, 4, holdings=(0, 1, 1, 1, 1))
                           for c in self.game.state.colors)
        self.table = TradeTable(self.seats, self.color, own_points=5, bank=(15,) * 5)

    def move(self, hand, actions=None):
        set_hand(self.game, self.color, hand)
        if actions is None:
            actions = generate_playable_actions(self.game.state)
        # Already offered this turn; compare builds, buys and holding directly.
        return choose(self.color, list(hand), self.board, actions, True, self.table)

    def set_rival(self, **fields):
        seats = tuple(replace(s, **fields) if s.color == self.rival else s for s in self.table.seats)
        self.table = replace(self.table, seats=seats)

    def test_city_then_an_open_site_or_secure_the_contested_port_now(self):
        for edge in ((0, 5), (13, 34), (33, 34)):
            self.board.build_road(self.color, edge)
        self.board.build_road(self.rival, (11, 12))
        hand = (1, 1, 1, 2, 3)
        self.assertEqual(self.move(hand), Action(self.color, T.BUILD_CITY, 14))
        self.board.build_road(self.rival, (11, 32))
        self.assertEqual(self.move(hand), Action(self.color, T.BUILD_SETTLEMENT, 33))

    def test_award_reply_changes_build_except_for_a_winning_road(self):
        for edge in ((0, 5), (5, 16), (16, 21)):
            self.board.build_road(self.color, edge)
        for edge in ((1, 2), (3, 12)):
            self.board.build_road(self.rival, edge)
        hand = (1, 1, 0, 2, 3)
        self.set_rival(holdings=(0, 0, 2, 2, 0))
        self.assertEqual(self.move(hand).action_type, T.BUILD_ROAD)
        self.set_rival(holdings=(2, 2, 0, 0, 0))
        self.assertEqual(self.move(hand).action_type, T.BUILD_CITY)
        self.table = replace(self.table, own_points=8)
        self.assertEqual(self.move(hand).action_type, T.BUILD_ROAD)

    def test_disconnected_road_components_can_retake_in_a_single_move(self):
        board = Game([BotPlayer(c) for c in Color], seed=1).state.board
        rival_path = (0, 5, 4, 3, 12, 11, 32, 31)
        own_path = (6, 1, 2, 9, 10, 29, 30)
        board.build_settlement(self.color, own_path[0], initial_build_phase=True)
        for node in (rival_path[0], rival_path[-1]):
            board.build_settlement(self.rival, node, initial_build_phase=True)
        edges = list(zip(rival_path, rival_path[1:]))
        missing = edges[3]
        for edge in edges[:3] + edges[:3:-1]:
            board.build_road(self.rival, edge)
        for edge in zip(own_path, own_path[1:]):
            board.build_road(self.color, edge)
        self.assertEqual((board.road_length, board.road_lengths[self.rival]), (6, 3))
        self.set_rival(hand_size=2, holdings=(1, 1, 0, 0, 0))
        plan = LandPlan(self.color, (0,) * 5, board, self.table, {})
        self.assertEqual(plan.road_retake(board), 1.)
        board.build_road(self.rival, missing)
        self.assertEqual((board.road_color, board.road_length), (self.rival, 7))

    def test_road_and_plenty_need_to_pay_for_the_whole_contested_house(self):
        hand = (1, 1, 1, 1, 0)
        set_hand(self.game, self.color, hand)
        for edge in ((11, 12), (11, 32), (32, 33)):
            self.board.build_road(self.rival, edge)
        legal = generate_playable_actions(self.game.state)
        plan = LandPlan(self.color, hand, self.board, self.table,
                        dict.fromkeys(("WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"), .1))
        only_wood = Action(self.color, T.PLAY_YEAR_OF_PLENTY, ("WOOD", "WOOD"))
        both = Action(self.color, T.PLAY_YEAR_OF_PLENTY, ("WOOD", "BRICK"))
        self.assertIsNone(contested_plenty_expansion(plan, [*legal, only_wood]))
        self.assertEqual(contested_plenty_expansion(plan, [*legal, both]),
                         Action(self.color, T.BUILD_ROAD, (13, 34)))

    def test_one_knight_defends_city_or_keeps_up_in_army_race(self):
        self.board.build_city(self.color, 0)
        self.table = replace(self.table, own_knights_in_hand=1)
        knight = Action(self.color, T.PLAY_KNIGHT_CARD, None)
        roll = Action(self.color, T.ROLL, None)
        end = Action(self.color, T.END_TURN, None)
        hand = (0,) * 5
        self.board.robber_coordinate = (1, 0, -1)  # City's nine ore.
        self.assertEqual(self.move(hand, [knight, roll]), knight)
        self.board.robber_coordinate = (-2, 0, 2)  # Settlement's twelve wheat.
        self.assertEqual(self.move(hand, [knight, roll]), roll)
        self.assertEqual(self.move(hand, [knight, end]), end)
        self.set_rival(knights=2, dev_count=1)
        self.assertEqual(self.move(hand, [knight, end]), knight)

    def test_vp_draws_when_the_city_may_arrive_too_late(self):
        self.table = replace(self.table, own_points=8, unseen_development=(14, 5, 2, 2, 2))
        hand = (0, 1, 3, 2, 2)
        self.assertEqual(self.move(hand).action_type, T.END_TURN)
        self.set_rival(points=9, race_bonus=.9)
        self.assertEqual(self.move(hand).action_type, T.BUY_DEVELOPMENT_CARD)
