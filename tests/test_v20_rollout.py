from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import RESOURCES
from catanatron.state_functions import player_key
from bots.v20 import Fast
from bots.v20_10 import context, COUNTS, Expert210, KINDS
from evaluations.v18_corpus import split_for_seed
from evaluations.v20_rollout import training_boards


class OpponentRolloutTests(TestCase):
    def test_only_training_simulator_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for i in range(30):
                for source in ("mixed", "human", "local"):
                    (root / f"{source}-{i}.json.gz").touch()
            keys = {b.key for b in training_boards(root)}
            self.assertEqual(keys, {f"mixed-{i}" for i in range(30) if split_for_seed(i) == "train"})

    def test_counts_respect_legal_families(self):
        self.assertTrue(COUNTS)
        # Serialized purchases include a private result and still count as draws.
        self.assertGreater(COUNTS[0, 4][2], 0)
        for (_, mask), weights in COUNTS.items():
            self.assertEqual(len(weights), len(KINDS))
            self.assertGreaterEqual(sum(weights), 30)
            for i, n in enumerate(weights[:-1]):
                if not mask & (1 << i):
                    self.assertEqual(n, 0)

    def test_opponent_sampling_is_legal_and_separate_from_game_rng(self):
        game = Game([Fast(c) for c in Color], seed=309)
        while game.state.is_initial_build_phase:
            game.execute(game.playable_actions[0])
        state = game.state
        key = player_key(state, state.current_color())
        state.player_state[key+"_HAS_ROLLED"] = True
        for resource, n in zip(RESOURCES, [1, 1, 0, 0, 0]):
            state.player_state[key+"_"+resource+"_IN_HAND"] = n
        game.playable_actions = generate_playable_actions(state)
        self.assertIn(context(game), COUNTS)
        before = game.random.getstate()
        rng = Random(0)
        for _ in range(64):
            self.assertIn(Expert210.rollout(game, None, [], rng), game.playable_actions)
        self.assertEqual(game.random.getstate(), before)
        with patch("bots.v20_10.followup") as fallback:
            Expert210.rollout(game, {}, [], rng)
            fallback.assert_called_once()
        state.player_state[key+"_ACTUAL_VICTORY_POINTS"] = 8
        self.assertIsNone(context(game))
