"""End-turn defense fixtures with a six-road holder and a rival two roads away."""

import unittest
from dataclasses import replace
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.enums import Action, ActionPrompt, ActionType as T
from catanatron.models.player import HumanPlayer
from catanatron.state_functions import build_road, build_settlement, player_key

from bots.practice import Expert
from bots.trade_policy import PublicSeat, TradeTable
from evaluations.goal_race import Candidate, extension, road_win_weights
from .test_trades import set_hand, set_public_points


RED, WHITE = Color.RED, Color.WHITE


class TestRace(unittest.TestCase):
    def setUp(self):
        self.game = Game([HumanPlayer(c) for c in Color], seed=1)
        state = self.game.state
        board = state.board
        for color, path in ((WHITE, (49, 22, 23, 52, 53, 24, 25)),
                            (RED, (38, 39, 17, 18, 40, 44))):
            board.build_settlement(color, path[0], initial_build_phase=True)
            build_settlement(state, color, path[0], True)
            for edge in zip(path, path[1:]):
                board.build_road(color, edge)
                build_road(state, color, edge, True)
        self.edges = [Action(WHITE, T.BUILD_ROAD, e) for e in board.buildable_edges(WHITE)]
        self.red = PublicSeat(RED, 7, 0, dev_count=2, road_length=5)
        self.white = PublicSeat(WHITE, 6, 2, has_road=True, road_length=6)
        self.table = TradeTable((self.red, self.white), WHITE, bank=(18, 18, 19, 19, 19),
                                unseen_development=(0, 1, 1, 0, 0))

    def test_hidden_point_and_road_building_can_take_award(self):
        self.assertEqual(road_win_weights(self.red, self.table), (0., 1.))
        board = self.game.state.board
        move = extension(board, WHITE, self.edges, self.table, {})
        self.assertIn(move, self.edges)
        self.assertEqual(board.road_length, 6)
        board.build_road(WHITE, move.value)
        for edge in ((37, 38), (36, 37)):
            board.build_road(RED, edge)
        self.assertEqual(board.road_lengths[RED], 7)
        self.assertEqual(board.road_color, WHITE)

    def test_knight_and_road_building_cannot_both_be_played(self):
        red = replace(self.red, points=6, knights=2)
        table = replace(self.table, seats=(red, self.white), unseen_development=(1, 0, 1, 0, 0))
        self.assertEqual(road_win_weights(red, table), (1., 0.))
        self.assertIsNone(extension(self.game.state.board, WHITE, self.edges, table, {}))
        # When Army alone clinches the game, a defensive road cannot save us.
        self.assertEqual(road_win_weights(replace(red, points=8), table), (0., 0.))

    def test_one_card_cannot_be_both_road_and_point(self):
        red = replace(self.red, dev_count=1)
        self.assertEqual(road_win_weights(red, self.table), (.5, 0.))
        table = replace(self.table, seats=(red, self.white))
        self.assertIsNone(extension(self.game.state.board, WHITE, self.edges, table, {}))

    def test_same_action_for_hidden_identities_and_no_interruption_of_win(self):
        state = self.game.state
        state.current_player_index = state.current_turn_index = state.colors.index(WHITE)
        state.is_initial_build_phase = False
        state.current_prompt = ActionPrompt.PLAY_TURN
        for c in state.colors:
            state.player_state[player_key(state, c) + "_LONGEST_ROAD_LENGTH"] = state.board.road_lengths[c]
            set_public_points(self.game, c, 8 if c == RED else 6 if c == WHITE else 2)
        white = player_key(state, WHITE)
        state.player_state[white + "_HAS_ROAD"] = True
        state.player_state[white + "_HAS_ROLLED"] = True
        set_hand(self.game, WHITE, (1, 1, 0, 0, 0))
        decisions = []
        for card in ("ROAD_BUILDING", "KNIGHT"):
            key = f"{player_key(state, RED)}_{card}_IN_HAND"
            state.player_state[key] = 1
            state.development_listdeck.remove(card)
            with patch.object(Expert, "budget", 0):
                decisions.append(Candidate(WHITE).decide(self.game, self.game.playable_actions))
                self.assertIn(decisions[-1], self.edges)
            state.development_listdeck.append(card)
            state.player_state[key] = 0
        self.assertEqual(decisions[0], decisions[1])
        set_public_points(self.game, WHITE, 9)
        set_hand(self.game, WHITE, (1, 1, 0, 2, 3))
        self.assertEqual(Candidate(WHITE).decide(self.game, self.game.playable_actions).action_type,
                         T.BUILD_CITY)
