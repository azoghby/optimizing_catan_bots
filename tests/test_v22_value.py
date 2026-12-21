import unittest
from unittest.mock import patch

import numpy as np
from catanatron import Color, Game
from catanatron.models.player import Player
from catanatron.serialization import state_to_json
from catanatron.state_functions import player_key

from bots.v22_value import design, probabilities, ready, weights
from evaluations.v22_value import arrays


class PositionValueTests(unittest.TestCase):
    def setUp(self):
        self.game = Game([Player(c) for c in Color], seed=531)
        for _ in range(16):
            self.game.execute(self.game.playable_actions[0])

    def test_normalized_and_side_effect_free(self):
        before = state_to_json(self.game)
        rng = self.game.random.getstate()
        for observer in Color:
            values = probabilities(self.game, observer)
            self.assertEqual(set(values), set(Color))
            self.assertAlmostEqual(sum(values.values()), 1.0)
            self.assertTrue(all(0 < p < 1 for p in values.values()))
            self.assertTrue(
                all(len(x) == len(weights()) for x in design(self.game.state, observer))
            )
        self.assertEqual(before, state_to_json(self.game))
        self.assertEqual(rng, self.game.random.getstate())

    def test_hidden_reallocations_do_not_change_rival_estimates(self):
        game = self.game
        s = game.state
        left, right = Color.BLUE, Color.WHITE
        hero = Color.RED
        a, b = (player_key(s, c) for c in (left, right))
        # Swap one development and one resource, preserving resource stock,
        # visible scores, public hand counts and played cards.
        for key, card, resource in ((a, "KNIGHT", "WOOD"), (b, "VICTORY_POINT", "ORE")):
            s.player_state[f"{key}_{card}_IN_HAND"] += 1
            s.player_state[f"{key}_{resource}_IN_HAND"] += 1
            s.development_listdeck.remove(card)
        s.player_state[f"{b}_ACTUAL_VICTORY_POINTS"] += 1
        s.resource_freqdeck[0] -= 1
        s.resource_freqdeck[4] -= 1
        public = probabilities(game, hero)
        private = probabilities(game, left)
        for key, sign in ((a, 1), (b, -1)):
            s.player_state[f"{key}_KNIGHT_IN_HAND"] -= sign
            s.player_state[f"{key}_VICTORY_POINT_IN_HAND"] += sign
            s.player_state[f"{key}_ACTUAL_VICTORY_POINTS"] += sign
            s.player_state[f"{key}_WOOD_IN_HAND"] -= sign
            s.player_state[f"{key}_ORE_IN_HAND"] += sign
        s.development_listdeck.reverse()
        self.assertEqual(public, probabilities(game, hero))
        self.assertNotEqual(private, probabilities(game, left))

    def test_port_supply_and_no_nonstandard_game(self):
        hand = (3, 0, 0, 0, 0)
        cost = (1, 1, 0, 0, 0)
        self.assertEqual(ready(hand, cost, (2,) * 5, (1,) * 5), 1.0)
        self.assertLess(ready(hand, cost, (2,) * 5, (0,) * 5), 1.0)
        self.assertLess(ready(hand, cost, (4,) * 5, (1,) * 5), 1.0)
        self.game.vps_to_win = 12
        with self.assertRaises(ValueError):
            probabilities(self.game, Color.RED)

    def test_fold_isolation_and_equal_weight_per_game(self):
        data = [
            (0, 2, [np.ones((4, 2))] * 2),
            (1, 1, [np.zeros((4, 2))]),
            (2, 0, [np.ones((4, 2))] * 7),
        ]
        with patch(
            "evaluations.v22_value.split_for_seed",
            side_effect=lambda seed: "train" if seed < 2 else "test",
        ):
            x, y, mass, lengths = arrays(data, "train")
        self.assertEqual(x.shape, (3, 4, 2))
        self.assertEqual(lengths.tolist(), [2, 1])
        self.assertEqual(y.argmax(axis=1).tolist(), [2, 2, 1])
        self.assertEqual(mass.tolist(), [0.5, 0.5, 1.0])
