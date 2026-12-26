from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from catanatron import Color, Game
from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.models.player import Player

from evaluations.goal_v3open import Candidate, Frozen, draft_scores, exposure, pair_cost


class OpeningTests(TestCase):
    def test_excess_only_and_matching_port(self):
        income = dict(zip(RESOURCES, (6, 2, 0, 14, 0)))
        self.assertEqual(exposure(income, (4,)*5), ("WHEAT", 1.5))
        self.assertEqual(exposure(income, (4, 4, 4, 2, 4)), ("WHEAT", 0))
        self.assertAlmostEqual(exposure(income, (3,)*5)[1], 1.)
        self.assertEqual(exposure(income, (2, 4, 4, 4, 4))[1], 1.5)
        income["WHEAT"] = 8
        self.assertEqual(exposure(income, (4,)*5)[1], 0.)

    def test_access_depends_on_route_cost_and_race(self):
        ports = np.full((3, 5), 4)
        ports[2, 0] = 2
        economy = SimpleNamespace(port_rates=ports,
            expansion_chance=lambda first, rolls, roads: [0., .5 if roads else 1.])
        draft = SimpleNamespace(economy=economy, rival_expansions=[],
                                expansion_routes=lambda n: (set(), {2}))
        terrain = SimpleNamespace(node_production=[{"WOOD": .4}, {"ORE": .2}])
        land = SimpleNamespace(draft=draft, board=SimpleNamespace(map=terrain))
        cost = pair_cost(land, 0, 1, returning=False)
        self.assertAlmostEqual(cost, .05)
        self.assertAlmostEqual(pair_cost(land, 0, 1, returning=True), .5 * cost)
        draft.rival_expansions = [{2: 1.}]
        self.assertAlmostEqual(pair_cost(land, 0, 1, returning=True), .75 * cost)
        draft.expansion_routes = lambda n: (set(), set())
        self.assertAlmostEqual(pair_cost(land, 0, 1, returning=True), cost)

    def test_legal_setup_and_incumbent_score(self):
        game = Game([Player(c) for c in Color], seed=913)
        for _ in range(16):
            actor = game.state.current_color()
            actions = game.playable_actions
            expected = Frozen(actor).decide(game, actions)
            actual = Candidate(actor).decide(game, actions)
            self.assertIn(actual, actions)
            if actual.action_type == T.BUILD_SETTLEMENT:
                scores = list(draft_scores(game.state, actor, actions))
                self.assertEqual(max(scores, key=lambda r: r[1])[0], expected)
                self.assertEqual(max(scores, key=lambda r: r[1] - r[2])[0], actual)
                self.assertTrue(all(r[2] >= 0 for r in scores))
            else:
                self.assertEqual(actual, expected)
            game.execute(actual)
        with patch.object(Frozen, "decide", return_value=game.playable_actions[0]) as decide:
            Candidate(game.state.current_color()).decide(game, game.playable_actions)
            decide.assert_called_once()
