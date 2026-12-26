"""Fixed-victim blockade and pre-roll Knight timing safeguards."""
import unittest
from unittest.mock import patch

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import state_to_json

from evaluations.goal_v3block import Candidate, Champion, scores, theft, wait_for_roll
from tests.test_trades import set_hand, set_public_points
from tests.test_v2block import B, O, R, W, WHEAT, ORE, position


class Block(unittest.TestCase):
    def test_physical_theft(self):
        distribution = theft([(0, 0, 0, 1, 3)] * 2)
        self.assertEqual(distribution[(0, 0, 0, 0, 3)], .5)
        self.assertEqual(distribution[(0, 0, 0, 1, 2)], 1.5)
        self.assertEqual(sum(distribution.values()), 2.)

    def test_after_ore_block_wheat_and_reverse(self):
        for hand, desired, other in (((0, 0, 0, 3, 2), ORE, WHEAT),
                                     ((0, 0, 0, 1, 4), WHEAT, ORE)):
            game, memory = position(hand)
            original = Action(B, T.MOVE_ROBBER, (other, O))
            bot = Candidate(B)
            bot._hand_memory = memory
            before = state_to_json(game)
            with patch.object(Champion, 'decide', return_value=original):
                move = bot.decide(game, game.playable_actions)
            self.assertIn(move, game.playable_actions)
            self.assertEqual(move.value, (desired, O))
            self.assertEqual(state_to_json(game), before)

    def test_hidden_swaps_do_not_change_scores(self):
        game, memory = position(red=(0, 0, 1, 0, 0))
        original = Action(B, T.MOVE_ROBBER, (ORE, O))
        before = scores(game, original, game.playable_actions, memory)
        self.assertTrue(before)
        set_hand(game, R, (0, 0, 0, 1, 0))
        set_hand(game, O, (0, 0, 1, 2, 2))
        self.assertEqual(before, scores(game, original, game.playable_actions, memory))
        self.assertTrue(all(a.value[1] == O for a in before))

    def test_missing_memory_and_late_threat(self):
        game, memory = position()
        original = Action(B, T.MOVE_ROBBER, (WHEAT, O))
        self.assertEqual(scores(game, original, game.playable_actions, None), {})
        bot = Candidate(B)
        bot._hand_memory = memory
        set_public_points(game, R, 7)
        self.assertEqual(bot.adjust(game, game.playable_actions, original), original)

    def test_preserve_own_production_and_army(self):
        game, _ = position(hero=(1, 1, 2, 1, 2))
        s = game.state
        self.assertTrue(wait_for_roll(s, B))
        bot = Candidate(B)
        knight, roll = Action(B, T.PLAY_KNIGHT_CARD, None), Action(B, T.ROLL, None)
        self.assertEqual(bot.adjust(game, [roll, knight], knight), roll)
        self.assertEqual(bot.adjust(game, [knight], knight), knight)
        key = sf.player_key(s, B)
        s.player_state[key + '_PLAYED_KNIGHT'] = 2
        self.assertFalse(wait_for_roll(s, B))
        s.player_state[key + '_PLAYED_KNIGHT'] = 3
        s.player_state[key + '_HAS_ARMY'] = True
        s.player_state[sf.player_key(s, W) + '_PLAYED_KNIGHT'] = 3
        self.assertFalse(wait_for_roll(s, B))
        game, _ = position(hero=(1, 1, 2, 1, 2), owners=((B, 51), (O, 22)), blocked=WHEAT)
        self.assertFalse(wait_for_roll(game.state, B))
