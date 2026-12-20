import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from catanatron import Game, Color
from catanatron.serialization import state_to_json
from bots.v20 import Advanced, Expert, Fast, candidates, search, select
from bots.v20_trade import probabilities
from browser import engine
from evaluations.v20_teacher import distill, training_rows
from evaluations.v18_corpus import split_for_seed


class SearchTests(unittest.TestCase):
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
        raise AssertionError("Missing test fork")

    def test_practice_expert_fallback_and_search_isolation(self):
        game = self.game.copy()
        color = game.state.current_color()
        normal = engine.Normal(color).decide(game, game.playable_actions)
        expert = engine.Expert(color)
        expert.budget = 0
        self.assertEqual(expert.decide(game, game.playable_actions), normal)
        players = list(game.state.players)
        from bots.practice import tactical_rollout
        scores = search(game, self.choices, 2, 1, float("inf"), rollout=tactical_rollout)
        self.assertEqual(len(scores[0]), 2)
        self.assertEqual(game.state.players, players)

    def test_hidden_deck_and_live_randomness(self):
        game = self.game.copy()
        rng = game.random.getstate()
        before = json.dumps(state_to_json(game), sort_keys=True)
        scores = search(game, self.choices, 2, 1, float("inf"))
        self.assertEqual(len(scores[0]), 2)
        self.assertEqual(game.random.getstate(), rng)
        self.assertEqual(json.dumps(state_to_json(game), sort_keys=True), before)
        game.state.development_listdeck = list(reversed(game.state.development_listdeck))
        self.assertEqual(search(game, self.choices, 2, 1, float("inf")), scores)

    def test_only_complete_pairs_and_fallback(self):
        count = len(self.choices)
        with patch("bots.v20.simulate", side_effect=[1.]*count + [1., None]):
            samples = search(self.game, self.choices, 2, 1, float("inf"))
        self.assertEqual(samples, [[0.]]*count)
        self.assertEqual(select(samples), 0)
        with patch.object(Expert, "budget", 0):
            player = Expert(self.game.state.current_color())
            self.assertEqual(player.decide(self.game, self.game.playable_actions), self.choices[0][0])
        self.assertEqual(select([[0]*4, [1]*4, [3, 4]]), 1)
        self.assertEqual(select([[0]*3, [-1, -1, 10]]), 0)

    def test_portable_tree_order_and_normalization(self):
        tree = dict(trees=[([[0, .5], [1, 1]], [0., 0., 0., 0., 1., 0., 0., 0., 1., 1., 0., 0.])],
                    scale_bias=[1., [0., 0., 0.]])
        p = probabilities([[0., 1.], [1., 1.], [0., 2.], [1., 2.]], tree)
        np.testing.assert_allclose(p.sum(axis=1), 1.)
        self.assertEqual(p.argmax(axis=1).tolist(), [0, 1, 2, 0])

    def test_teacher_prior_is_bounded_and_preserves_outcomes(self):
        row = dict(samples=4, options=[dict(wins=2) for _ in range(3)],
                   search_samples=[[0]*10, [1]*10, [-1]*2])
        result = distill(row)
        self.assertEqual(result["samples"], 5)
        base, good, bad = [option["wins"] for option in result["options"]]
        self.assertEqual(base, 2.5)
        self.assertTrue(2.5 < good < 3)
        self.assertTrue(2.4 < bad < 2.5)
        self.assertEqual([o["wins"] for o in row["options"]], [2]*3)

    def test_teacher_uses_only_unused_simulator_training_boards(self):
        rows = [dict(seed=i, source=s, points=6) for i in range(50) for s in ("mixed", "human")]
        selected = list(training_rows(rows, set(range(10))))
        self.assertTrue(selected)
        self.assertTrue(all(r["seed"] >= 10 and split_for_seed(r["seed"]) == "train"
                            and r["source"] == "mixed" for r in selected))


class ModeTests(unittest.TestCase):
    def test_saved_opponents_and_legacy_default(self):
        with TemporaryDirectory() as tmp, patch.object(engine, "SAVES", Path(tmp)):
            for cls in (engine.Normal, engine.Expert):
                status, res = engine.create(dict(players=["HUMAN"]+[cls.LABEL.upper()]*3))
                self.assertEqual(status, 200)
                doc = engine.load(res["game_id"])
                for index in ("latest", "0"):
                    game = engine.restore(doc, index)
                    self.assertEqual([type(p) for p in game.state.players if p.is_bot], [cls]*3)
            for mode, cls in [(None, engine.Normal), ("FAST", engine.Normal),
                              ("V_17", engine.Normal), ("ADVANCED", engine.Expert)]:
                doc.pop("mode", None)
                if mode:
                    doc["mode"] = mode
                for index in ("latest", "0"):
                    game = engine.restore(doc, index)
                    self.assertEqual([type(p) for p in game.state.players if p.is_bot], [cls]*3)
                self.assertEqual(engine.saved_mode(doc), cls.LABEL.upper())
