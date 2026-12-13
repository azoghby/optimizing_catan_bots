import unittest
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.game import is_valid_action
from catanatron.models.enums import ActionType as T

from experiments.midgame_world import sampled_game
from bots.midgame_policy import FEATURES, LearnedPlayer, options
from bots.player import BotPlayer


class MidgamePolicyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        game = Game([BotPlayer(c) for c in Color], seed=313)
        while not game.winning_color():
            actor = game.state.current_player()
            move = actor.decide(game, game.playable_actions)
            choices = options(game, move)
            if choices and any(a.action_type == T.OFFER_TRADE for a, _ in choices):
                cls.game, cls.baseline, cls.choices = game, move, choices
                return
            game.execute(move)
        raise AssertionError('expected a midgame domestic offer')

    def test_actions_and_features_only_use_seat_information(self):
        self.assertEqual(self.choices[0][0], self.baseline)
        self.assertEqual(len({a.action_type for a, _ in self.choices}), len(self.choices))
        for a, features in self.choices:
            self.assertTrue(is_valid_action(self.game.playable_actions, self.game.state, a))
            self.assertEqual(len(FEATURES), len(features))
        for sample in (4, 91):
            self.assertEqual(self.choices, options(sampled_game(self.game, sample), self.baseline))

    def test_learned_player_defers_when_estimates_tie(self):
        with patch('bots.midgame_weights.WEIGHTS', (0.,) * len(FEATURES)):
            actor = LearnedPlayer(self.game.state.current_color())
            self.assertEqual(self.baseline, actor.decide(self.game, self.game.playable_actions))

    def test_can_rank_a_real_alternative(self):
        action, _ = self.choices[-1]
        weights = tuple(float(name == action.action_type.name) for name in FEATURES)
        with patch('bots.midgame_weights.WEIGHTS', weights):
            actor = LearnedPlayer(self.game.state.current_color())
            self.assertEqual(action, actor.decide(self.game, self.game.playable_actions))
