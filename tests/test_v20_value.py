import unittest
from unittest.mock import patch

import numpy as np
from catanatron import Color, Game
from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.state_functions import player_key

from bots.v20 import Fast, candidates, search
from bots.v20_6 import Expert26
from bots.v20_7 import pressure
from bots.v20_8 import preserve
from bots.v20_public import design
from bots.v20_value import probabilities, leaf
from evaluations.v20_value_fit import arrays, fit, predict


class WinnerModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        game = Game([Fast(c) for c in Color], seed=421)
        while not game.winning_color():
            action = game.state.current_player().decide(game, game.playable_actions)
            choices = candidates(game, action)
            if choices:
                cls.game, cls.choices = game, choices
                return
            game.execute(action)
        raise AssertionError("Expected a strategic choice")

    def test_win_probabilities_and_terminal_scale(self):
        game = self.game.copy()
        p = probabilities(game.state)
        self.assertAlmostEqual(sum(p.values()), 1.)
        for color in game.state.colors:
            self.assertTrue(-10 < leaf(game, color) < 10)
        hero = game.state.current_color()
        key = player_key(game.state, hero)
        game.state.player_state[key+"_ACTUAL_VICTORY_POINTS"] += 1
        self.assertGreater(probabilities(game.state)[hero], p[hero])

    def test_public_model_does_not_see_hidden_card_identities(self):
        state = self.game.copy().state
        hero = state.current_color()
        rival = next(c for c in state.colors if c != hero)
        key = player_key(state, rival)
        ps = state.player_state
        ps[key+"_KNIGHT_IN_HAND"] += 1
        ps[key+"_WOOD_IN_HAND"] += 1
        original = design(state), pressure(state, hero)
        ps[key+"_KNIGHT_IN_HAND"] -= 1
        ps[key+"_VICTORY_POINT_IN_HAND"] += 1
        ps[key+"_ACTUAL_VICTORY_POINTS"] += 1
        ps[key+"_WOOD_IN_HAND"] -= 1
        ps[key+"_ORE_IN_HAND"] += 1
        self.assertEqual(original, (design(state), pressure(state, hero)))
        self.assertNotIn(hero, original[1])

    def test_search_uses_sampled_deck(self):
        game = self.game.copy()
        rng = game.random.getstate()
        def run():
            return search(game, self.choices, 2, 1, float("inf"), Expert26.evaluator)
        deltas = run()
        self.assertEqual(len(deltas[0]), 2)
        game.state.development_listdeck.reverse()
        self.assertEqual(run(), deltas)
        self.assertEqual(game.random.getstate(), rng)

    def test_each_game_has_one_vote_and_test_data_are_excluded(self):
        row = ([[1.], [0.], [0.], [0.]], [1, 0, 0, 0])
        games = [("train", 0, [row]*4), ("train", 1, [row]), ("test", 0, [row])]
        x, _, y, weights = arrays(games, "train")
        self.assertEqual(weights.tolist(), [.25]*4+[1.])
        self.assertEqual(predict(x @ fit(x, y, weights)).shape, (5, 4))

    def test_discard_preserves_funded_city(self):
        from types import SimpleNamespace
        colors = list(Color)
        table = SimpleNamespace(seats=[SimpleNamespace(color=c) for c in colors], turn_color=colors[0])
        land = SimpleNamespace(table=table, color=colors[1], hand=(1, 0, 0, 2, 3), own={},
                               ports=set(), goals=[((0, 0, 0, 2, 3), 2.5)])
        moves = [Action(land.color, T.DISCARD_RESOURCE, r) for r in RESOURCES if r in ("WOOD", "ORE")]
        with patch("bots.v20_8.choose_discard", return_value=moves[-1]):
            self.assertEqual(preserve(land, moves, 1).value, "WOOD")

    def test_combined_policy_preserves_parent_on_regular_turn(self):
        from bots.v20_5 import Fast25
        from bots.v20_9 import Fast29
        game = self.game.copy()
        hero = game.state.current_color()
        self.assertEqual(Fast29(hero).decide(game, game.playable_actions),
                         Fast25(hero).decide(game, game.playable_actions))

    def test_repeated_seed_cannot_inflate_results(self):
        from evaluations.v20_report import results
        row = dict(seed=1, actor="RED", table=1, winners={"a": "BLUE", "b": "RED"},
                   changes={"b": ["A", "B"]})
        with self.assertRaises(ValueError):
            results([row, row])
        self.assertEqual(results([row])["overall"]["gained"], 1)
