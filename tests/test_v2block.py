"""Early and middle game robber counterfactuals on a fixed public board."""
import unittest
from unittest.mock import patch

import numpy as np
from catanatron import Color, Game, state_functions as sf
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionPrompt, ActionType as T
from catanatron.models.player import HumanPlayer

from bots.card_memory import HandMemory
from evaluations.goal_v2block import Auction, Candidate, can_hold, evaluate, payouts, reserve
from .test_trades import set_hand, set_public_points

B, O, R, W = Color.BLUE, Color.ORANGE, Color.RED, Color.WHITE
WHEAT, ORE = (2, 0, -2), (1, 0, -1)
EMPTY = (0,) * 5


def position(target=(0, 0, 0, 3, 2), owners=((O, 22), (R, 14), (B, 31), (W, 46)),
             hero=EMPTY, red=EMPTY, blocked=None):
    game = Game([HumanPlayer(c) for c in Color], seed=1)
    s, board = game.state, game.state.board
    for c, n in owners:
        board.build_settlement(c, n, True)
        sf.build_settlement(s, c, n, True)
    if blocked:
        board.robber_coordinate = blocked
    s.is_initial_build_phase = False
    s.current_prompt = ActionPrompt.MOVE_ROBBER
    s.current_turn_index = s.current_player_index = s.colors.index(B)
    s.player_state[sf.player_key(s, B) + "_HAS_ROLLED"] = True
    world = {B: hero, O: target, R: red, W: EMPTY}
    for c, hand in world.items():
        set_hand(game, c, hand)
        set_public_points(game, c, 5 if c == O else 2)
        board.player_port_resources_cache[c] = set()
    memory = HandMemory(game, B)
    memory.worlds = [world]
    return game, memory


def strong_block():
    # Orange needs one wheat to upgrade. Its only site touches the blocked six.
    return position((0, 0, 0, 1, 3), owners=((O, 51), (B, 31), (R, 38), (W, 46)),
                    red=(0, 1, 0, 0, 0), blocked=WHEAT)


class Block(unittest.TestCase):
    def test_switches_to_missing_input(self):
        for hand, desired, other in (((0, 0, 0, 3, 2), ORE, WHEAT), ((0, 0, 0, 1, 4), WHEAT, ORE)):
            game, memory = position(hand)
            self.assertEqual(game.state.board.map.land_tiles[WHEAT].number, 6)
            self.assertEqual(game.state.board.map.land_tiles[ORE].number, 9)
            fallback = Action(B, T.MOVE_ROBBER, (other, O))
            bot = Candidate(B)
            bot._hand_memory = memory
            with patch.object(Auction, "decide", return_value=fallback):
                move = bot.decide(game, game.playable_actions)
            self.assertIn(move, game.playable_actions)
            self.assertEqual(move.value, (desired, O))

    def test_stronger_owner_on_shared_hex(self):
        cards = (0, 0, 0, 2, 3)
        game, memory = position(cards, owners=((O, 22), (R, 50), (B, 31), (W, 46)), red=cards)
        for leader in (R, O):
            for c in (R, O):
                set_public_points(game, c, 5 if c == leader else 2)
            options = [a for a in game.playable_actions if a.value[0] == WHEAT]
            scores = evaluate(game, B, options, memory)
            self.assertEqual(max(options, key=scores.get).value[1], leader)

    def test_counterfactual_preserves_block(self):
        game, memory = strong_block()
        self.assertTrue(reserve(game.state, B, evaluate(game, B, game.playable_actions, memory)))
        s = game.state
        s.current_prompt = ActionPrompt.PLAY_TURN
        key = sf.player_key(s, B) + "_"
        s.player_state[key + "KNIGHT_IN_HAND"] = 1
        s.player_state[key + "KNIGHT_OWNED_AT_START"] = True
        game.playable_actions = generate_playable_actions(s)
        bot = Candidate(B)
        bot._hand_memory = memory
        knight = Action(B, T.PLAY_KNIGHT_CARD, None)
        self.assertIn(knight, game.playable_actions)
        with patch.object(Auction, "decide", side_effect=lambda g, actions: (
                knight if knight in actions else next(a for a in actions if a.action_type == T.END_TURN))):
            self.assertEqual(bot.decide(game, game.playable_actions).action_type, T.END_TURN)
            s.player_state[key + "PLAYED_KNIGHT"] = 2
            self.assertEqual(bot.decide(game, game.playable_actions), knight)

    def test_army_defense_and_unblocking_self(self):
        game, _ = strong_block()
        s = game.state
        for c in (B, R):
            s.player_state[sf.player_key(s, c) + "_PLAYED_KNIGHT"] = 5
        s.player_state[sf.player_key(s, B) + "_HAS_ARMY"] = True
        s.player_state[sf.player_key(s, R) + "_KNIGHT_IN_HAND"] = 2
        self.assertFalse(can_hold(s, B))
        game, _ = position(owners=((B, 51), (O, 22)), blocked=WHEAT)
        self.assertFalse(can_hold(game.state, B))

    def test_seven_is_mandatory_even_when_keeping_is_better(self):
        game, memory = position(EMPTY, owners=((O, 51), (B, 31)), blocked=WHEAT)
        scores = evaluate(game, B, game.playable_actions, memory)
        self.assertIsNone(max(scores, key=scores.get))
        bot = Candidate(B)
        bot._hand_memory = memory
        self.assertIn(bot.decide(game, game.playable_actions), game.playable_actions)

    def test_scarce_bank_partial_only_for_sole_claimant(self):
        claims = np.array([[[2, 1], [0, 1]], [[1, 1], [1, 0]]])
        stock = np.ones((2, 2), dtype=int)
        np.testing.assert_array_equal(payouts(claims, stock), [[[1, 0], [0, 0]], [[0, 1], [0, 0]]])

    def test_no_leak_and_no_stale_inference(self):
        game, memory = position(red=(0, 0, 0, 0, 1))
        s = game.state
        key = sf.player_key(s, O) + "_"
        s.player_state[key + "KNIGHT_IN_HAND"] = 1
        before = evaluate(game, B, game.playable_actions, memory)
        self.assertTrue(before)
        s.player_state[key + "KNIGHT_IN_HAND"] = 0
        s.player_state[key + "VICTORY_POINT_IN_HAND"] = 1
        s.player_state[key + "ACTUAL_VICTORY_POINTS"] += 1
        s.development_listdeck.reverse()
        set_hand(game, O, (0, 0, 0, 2, 3))
        set_hand(game, R, (0, 0, 0, 1, 0))
        self.assertEqual(evaluate(game, B, game.playable_actions, memory), before)
        self.assertFalse(evaluate(game, B, game.playable_actions, None))
        other, _ = position()
        self.assertFalse(evaluate(other, B, other.playable_actions, memory))

    def test_defer_endgame(self):
        game, memory = position()
        set_public_points(game, O, 7)
        bot = Candidate(B)
        bot._hand_memory = memory
        with patch("evaluations.goal_v2block.evaluate", side_effect=AssertionError):
            self.assertIn(bot.decide(game, game.playable_actions), game.playable_actions)
