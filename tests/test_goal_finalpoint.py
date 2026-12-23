"""OpenHex 449bc8e38fdd4d5a, turn 76 after White's Knight."""

import unittest

from catanatron import Color, Game
from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionPrompt, ActionRecord, ActionType as T
from catanatron.models.player import HumanPlayer

from bots.card_memory import HandMemory
from evaluations.goal_finalpoint import Candidate, capture
from .test_trades import set_hand, set_public_points

W, B, O, R = Color.WHITE, Color.BLUE, Color.ORANGE, Color.RED
HANDS = {W: (1, 9, 5, 9, 0), B: (2, 4, 0, 1, 0), O: (0, 1, 4, 0, 0), R: (1, 5, 5, 0, 0)}
PRICE = (0, 0, 0, 2, 0, 1, 0, 1, 0, 0)


def turn76():
    """Recorded network, occupied intersections, points, hands and White port."""
    game = Game([HumanPlayer(c) for c in Color], seed=1)
    s = game.state
    board = s.board
    for c, nodes in ((W, [1, 18, 39, 42]), (B, [13, 11, 29, 37, 35]),
                     (O, [19, 8, 43, 45]), (R, [22, 4, 48])):
        for n in nodes:
            board.build_settlement(c, n, True)
            sf.build_settlement(s, c, n, True)
            if n in (1, 18, 19, 22, 4):
                board.build_city(c, n)
                sf.build_city(s, c, n)
    for c, edges in (
        (W, [(1, 2), (17, 18), (17, 39), (39, 41), (41, 42), (40, 42)]),
        (O, [(19, 21), (8, 27), (21, 43), (19, 46), (45, 46), (46, 48), (26, 27)]),
        (R, [(22, 49), (4, 15), (48, 49), (49, 50)]),
        (B, [(13, 14), (10, 11), (10, 29), (14, 37), (36, 37), (35, 36), (11, 12), (12, 13)]),
    ):
        for edge in edges:
            board.build_road(c, edge)
            sf.build_road(s, c, edge, True)
        s.player_state[sf.player_key(s, c) + "_LONGEST_ROAD_LENGTH"] = board.road_lengths[c]
    board.player_port_resources_cache[W] = {"SHEEP"}
    s.is_initial_build_phase = False
    s.current_turn_index = s.current_player_index = s.colors.index(W)
    s.current_prompt = ActionPrompt.PLAY_TURN
    s.development_listdeck.clear()
    s.player_state[sf.player_key(s, W) + "_HAS_ROLLED"] = True
    s.player_state[sf.player_key(s, W) + "_ACTUAL_VICTORY_POINTS"] = 7
    s.player_state[sf.player_key(s, W) + "_VICTORY_POINT_IN_HAND"] = 1
    s.player_state[sf.player_key(s, B) + "_HAS_ROAD"] = True
    set_public_points(game, B, 7)
    s.resource_freqdeck = [19] * 5
    for c, hand in HANDS.items():
        for r in ("WHEAT", "ORE"):
            s.player_state[sf.player_key(s, c) + "_" + r + "_IN_HAND"] = 0
        set_hand(game, c, hand)
    return game


class FinalPoint(unittest.TestCase):
    def setUp(self):
        self.game = turn76()
        self.state = self.game.state

    def play(self, kind):
        bot = Candidate(W)
        bot.budget = 0
        move = bot.decide(self.game, self.game.playable_actions)
        self.assertEqual(move.action_type, kind)
        self.game.execute(move)

    def test_shortest_join_and_no_immediate_settlement(self):
        self.assertFalse(self.state.board.buildable_node_ids(W))
        self.assertIsNone(capture(self.state.board, W, 3))
        self.assertEqual(capture(self.state.board, W, 4),
                         (10, ((0, 1), (0, 5), (5, 16), (16, 18))))

    def accept_winning_price(self):
        bot = Candidate(W)
        bot.budget = 0
        bot._hand_memory = HandMemory(self.game, W)
        # Exact posterior from the seat-filtered replay.
        bot._hand_memory.worlds = [{**HANDS, W: tuple(sf.get_player_freqdeck(self.state, W))}]
        offer = bot.decide(self.game, self.game.playable_actions)
        self.assertEqual(offer.value, PRICE)
        self.game.execute(offer)
        while self.state.current_color() != W:
            response = T.ACCEPT_TRADE if self.state.current_color() == R else T.REJECT_TRADE
            self.game.execute(next(a for a in self.game.playable_actions if a.action_type == response))
        self.play(T.CONFIRM_TRADE)

    def test_accepted_offer_buys_city_and_road_in_one_turn(self):
        self.accept_winning_price()
        for kind in [T.MARITIME_TRADE] * 5 + [T.BUILD_ROAD] * 4 + [T.BUILD_CITY]:
            self.play(kind)
        self.assertEqual(self.game.winning_color(), W)
        self.assertEqual(self.state.board.road_length, 10)

    def test_same_winning_price_after_the_first_city(self):
        set_hand(self.game, W, (1, 9, 1, 5, 3))
        self.game.execute(Action(W, T.BUILD_CITY, 39))
        self.accept_winning_price()
        for kind in [T.MARITIME_TRADE] * 2 + [T.BUILD_ROAD] * 4:
            self.play(kind)
        self.assertEqual(self.game.winning_color(), W)

    def test_no_partner_still_takes_road_and_keeps_city_access(self):
        self.state.action_records.append(ActionRecord(Action(W, T.OFFER_TRADE, PRICE), None))
        for kind in [T.MARITIME_TRADE] * 3 + [T.BUILD_ROAD] * 4:
            self.play(kind)
        self.assertEqual(sf.get_actual_victory_points(self.state, W), 9)
        self.assertEqual(sf.get_actual_victory_points(self.state, B), 5)
        self.assertEqual(sf.get_player_freqdeck(self.state, W), [0, 1, 5, 1, 0])
        # Conditional on losing a sheep and receiving the turn 79 ore payout.
        set_hand(self.game, W, (0, 1, 4, 1, 2))
        for kind in [T.MARITIME_TRADE] * 2 + [T.BUILD_CITY]:
            self.play(kind)
        self.assertEqual(self.game.winning_color(), W)

    def confirm_wood_for_wheat(self, wood):
        self.game.execute(Action(W, T.OFFER_TRADE, (0, 0, 0, 1, 0, wood, 0, 0, 0, 0)))
        while self.state.current_color() != W:
            response = T.ACCEPT_TRADE if self.state.current_color() == B else T.REJECT_TRADE
            self.game.execute(next(a for a in self.game.playable_actions if a.action_type == response))
        self.play(T.CONFIRM_TRADE)
        for _ in range(4):
            self.play(T.BUILD_ROAD)

    def test_confirmation_funds_roads_and_city(self):
        set_hand(self.game, W, (3, 4, 0, 3, 3))
        self.confirm_wood_for_wheat(1)
        self.play(T.BUILD_CITY)
        self.assertEqual(self.game.winning_color(), W)

    def test_confirmation_increases_affordable_road_count(self):
        set_hand(self.game, W, (2, 4, 0, 3, 3))
        self.game.execute(Action(W, T.BUILD_CITY, 39))
        self.confirm_wood_for_wheat(2)
        self.assertEqual(self.game.winning_color(), W)
