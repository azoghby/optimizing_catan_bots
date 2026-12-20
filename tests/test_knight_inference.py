from types import SimpleNamespace
import unittest

from catanatron.models.enums import ActionType as T
from bots.knight_inference import KnightEvidence, knight_chance


class KnightInferenceTests(unittest.TestCase):
    def setUp(self):
        self.memory = KnightEvidence(["red", "blue"])
        self.tile = SimpleNamespace(nodes={0: 7}, number=8)
        self.buildings = {7: ("red", 1)}
        self.turn(T.ROLL, T.BUY_DEVELOPMENT_CARD, T.END_TURN)
        self.assertEqual(self.turn(T.ROLL, T.END_TURN), 1)
        self.turn(T.PLAY_KNIGHT_CARD, T.MOVE_ROBBER, T.ROLL, T.END_TURN)
        self.turn(T.ROLL, T.BUY_DEVELOPMENT_CARD, T.END_TURN)

    def turn(self, *actions):
        for action in actions:
            self.memory.observe("red", action, self.tile, self.buildings)
        return self.memory.odds["red"]

    def test_fresh_card_and_unfinished_turn_are_neutral(self):
        self.assertEqual(self.turn(T.ROLL), 1)
        self.assertLess(self.turn(T.END_TURN), 1)
        self.assertEqual(self.memory.odds["blue"], 1)
        self.assertEqual(self.turn(T.ROLL, T.BUY_DEVELOPMENT_CARD, T.END_TURN), 1)

    def test_relocation_and_other_dev_plays_are_not_skips(self):
        self.assertEqual(self.turn(T.ROLL, T.MOVE_ROBBER, T.END_TURN), 1)
        self.assertEqual(self.turn(T.PLAY_KNIGHT_CARD, T.MOVE_ROBBER, T.ROLL, T.END_TURN), 1)
        self.assertEqual(self.turn(T.ROLL, T.END_TURN), 1)
        self.turn(T.ROLL, T.BUY_DEVELOPMENT_CARD, T.BUY_DEVELOPMENT_CARD, T.END_TURN)
        self.assertEqual(self.turn(T.ROLL, T.PLAY_MONOPOLY, T.END_TURN), 1)

    def test_historical_city_and_repeat_skips(self):
        self.tile.number = 3
        self.buildings[7] = ("blue", 2)
        self.assertEqual(self.turn(T.ROLL, T.END_TURN), 1)
        self.buildings[7] = ("red", 1)
        self.turn(T.ROLL)
        self.buildings[7] = ("red", 2)
        weak = self.turn(T.END_TURN)
        strong = self.turn(T.ROLL, T.END_TURN)
        self.assertLess(strong, weak * weak)
        self.assertLess(self.turn(T.ROLL, T.END_TURN), strong)
        for _ in range(10):
            self.turn(T.ROLL, T.END_TURN)
        self.assertGreater(self.memory.odds["red"], 0)

    def test_deck_constraints_override_behavior(self):
        self.assertEqual(knight_chance(0, 12, 2, .2), 0)
        self.assertEqual(knight_chance(10, 12, 3, .2), 1)
        self.assertEqual(knight_chance(0, 0, 0), 0)
        self.assertAlmostEqual(knight_chance(14, 25, 1), .56)
        self.assertLess(knight_chance(14, 25, 1, .35), .44)
