from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T
from bots.v20_1 import Fast, Fast21, economy, fit_opening


class OpeningTests(unittest.TestCase):
    def test_both_picks_use_the_same_income_but_only_second_grants_cards(self):
        terrain = Game([Fast(c) for c in Color], seed=32).state.board.map
        nodes = sorted(terrain.land_nodes, key=lambda n: len(terrain.adjacent_tiles[n]))
        a, b = nodes[0], nodes[-1]
        forward, reverse = economy(terrain, a, b), economy(terrain, b, a)
        self.assertEqual(len(forward), len(Fast21.weights))
        self.assertEqual(forward[:10], reverse[:10])
        self.assertEqual(forward[15:], reverse[15:])
        for row, site in ((forward, b), (reverse, a)):
            self.assertEqual(sum(row[10:15]), sum(bool(t.resource) for t in terrain.adjacent_tiles[site]))

    def test_prediction_can_change_first_pick_without_using_future_dice(self):
        game = Game([Fast21(c) for c in Color], seed=9)
        bot = game.state.current_player()
        chosen = bot.decide(game, game.playable_actions)
        self.assertNotEqual(chosen, Fast(bot.color).decide(game, game.playable_actions))
        game.random.seed(987)
        self.assertEqual(chosen, bot.decide(game, game.playable_actions))

    def test_legal_draft_and_fallback(self):
        game = Game([Fast21(c) for c in Color], seed=4242)
        while game.state.is_initial_build_phase:
            bot = game.state.current_player()
            rng = game.random.getstate()
            action = bot.decide(game, game.playable_actions)
            self.assertIn(action, game.playable_actions)
            self.assertEqual(rng, game.random.getstate())
            if action.action_type == T.BUILD_SETTLEMENT:
                bot.blend = 0
                self.assertEqual(bot.decide(game, game.playable_actions),
                                 Fast(bot.color).decide(game, game.playable_actions))
                bot.blend = Fast21.blend
            game.execute(action)
        bot = game.state.current_player()
        self.assertEqual(bot.decide(game, game.playable_actions),
                         Fast(bot.color).decide(game, game.playable_actions))

    def test_training_skips_non_simulator_sources(self):
        with TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / "local-1.json.gz").touch()
            with self.assertRaisesRegex(ValueError, "Missing archived"):
                fit_opening(cache)
