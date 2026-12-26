import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from catanatron import Color, Game
from catanatron.models.enums import Action, ActionType
from catanatron.models.player import Player
from catanatron.state_functions import player_key

from bots.v22_value import probabilities as prior
from evaluations.r_valuelearn import Batch, predict
from evaluations.v3_value import COEF, matrix, paired_changes, probabilities
from evaluations.v3_value_fit import fit, score


class ValueTests(unittest.TestCase):
    def setUp(self):
        self.game = Game([Player(c) for c in Color], seed=531)
        for _ in range(16):
            self.game.execute(self.game.playable_actions[0])
        self.s = self.game.state
        self.hero = Color.RED
        self.s.player_state[player_key(self.s, self.hero) + "_VICTORY_POINTS"] = 6

    def test_market_accounting_and_fit_parity(self):
        s = self.s
        terms = (1,0,0,0,0,0,0,0,2,0,Color.BLUE)
        move = Action(self.hero, ActionType.CONFIRM_TRADE, terms)
        s.action_records.append(SimpleNamespace(action=move))
        x = matrix(s, self.hero)
        np.testing.assert_array_equal(x[s.colors.index(self.hero), -2:], [1,1])
        np.testing.assert_array_equal(x[s.colors.index(Color.BLUE), -2:], [1,-1])
        expected = predict(score(x[None], COEF))[0]
        got = probabilities(self.game, self.hero)
        np.testing.assert_allclose(list(got.values()), expected)
        self.assertAlmostEqual(sum(got.values()), 1)
        self.assertTrue(all(0 < p < 1 for p in got.values()))

    def test_cyclic_turn_rotation(self):
        s = self.s
        original = probabilities(self.game, self.hero)
        for _ in range(3):
            s.colors = s.colors[1:] + s.colors[:1]
            s.current_turn_index = (s.current_turn_index - 1) % 4
            rotated = probabilities(self.game, self.hero)
            for c in Color:
                self.assertAlmostEqual(rotated[c], original[c])

    def test_hidden_cards_and_deck_do_not_leak(self):
        s = self.s
        for c, resource, dev in ((Color.BLUE, "ORE", "KNIGHT"), (Color.WHITE, "WOOD", "VICTORY_POINT")):
            key = player_key(s, c)
            s.player_state[f"{key}_{resource}_IN_HAND"] += 1
            s.player_state[f"{key}_{dev}_IN_HAND"] += 1
            s.development_listdeck.remove(dev)
        s.resource_freqdeck[0] -= 1
        s.resource_freqdeck[4] -= 1
        before = probabilities(self.game, self.hero)
        own = probabilities(self.game, Color.BLUE)
        for c, sign in ((Color.BLUE, 1), (Color.WHITE, -1)):
            key = player_key(s, c)
            for card in ("ORE", "KNIGHT"):
                s.player_state[f"{key}_{card}_IN_HAND"] -= sign
            for card in ("WOOD", "VICTORY_POINT"):
                s.player_state[f"{key}_{card}_IN_HAND"] += sign
            s.player_state[key + "_ACTUAL_VICTORY_POINTS"] += sign
        s.development_listdeck.reverse()
        self.assertEqual(before, probabilities(self.game, self.hero))
        self.assertNotEqual(own, probabilities(self.game, Color.BLUE))

    def test_deadline_terminal_and_no_history(self):
        before = probabilities(self.game, self.hero)
        del self.s.action_records
        self.assertEqual(probabilities(self.game, self.hero), before)
        self.assertIsNone(probabilities(self.game, self.hero, deadline=0))
        with patch("evaluations.v3_value.monotonic", side_effect=[1, 3]):
            self.assertIsNone(probabilities(self.game, self.hero, deadline=2))
        for winner in Color:
            p = probabilities(self.game, self.hero, winner=winner, deadline=0)
            self.assertEqual(p[winner], 1)
            self.assertEqual(sum(p.values()), 1)
        self.s.player_state[player_key(self.s, self.hero) + "_VICTORY_POINTS"] = 9
        for c, p in prior(self.game, self.hero).items():
            self.assertAlmostEqual(p, probabilities(self.game, self.hero)[c])

    def test_matched_errors_and_partial_batch(self):
        p = dict.fromkeys(Color, .25)
        q = {**p, Color.RED: .45, Color.BLUE: .05}
        r = dict(reversed(list(q.items())))
        worlds = [[p, q], [r, q]]
        base, action = paired_changes(worlds, self.hero)
        self.assertEqual(base.worlds, 2)
        self.assertAlmostEqual(action.delta[self.hero], .1)
        self.assertAlmostEqual(action.standard_error[self.hero], .1)
        self.assertAlmostEqual(sum(action.delta.values()), 0)
        self.assertIsNone(paired_changes(worlds, self.hero, deadline=0))
        for partial in ([], [worlds[0]], [worlds[0], [p]], [worlds[0], [p, None]]):
            self.assertIsNone(paired_changes(partial, self.hero))
        with self.assertRaises(ValueError):
            paired_changes([worlds[0], [p, dict.fromkeys(Color, .5)]], self.hero)

    def test_calibration_can_soften_overconfidence(self):
        x = np.zeros((8,4,84))
        x[:,0,0] = 8
        x[:,1:,0] = 4
        y = np.eye(4)[[0,0,0,0,0,1,2,3]]
        d = Batch(x, y, np.ones(8), np.arange(8))
        coeff = fit(d, 1, 1)
        p = predict(score(x, coeff))
        self.assertLess(coeff[0], 0)
        self.assertGreater(p[0,0], .625)
        np.testing.assert_allclose(p.sum(axis=1), 1)
