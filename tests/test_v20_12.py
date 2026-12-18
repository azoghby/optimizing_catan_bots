import unittest

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T

from bots.v20_12 import DistinctRoutes, Fast212, route_value
from bots.v20_negotiation import Fast211


class StartingRoadTests(unittest.TestCase):
    def test_shared_or_adjacent_site_only_counts_once(self):
        scores = {1: 1., 2: .9, 3: .8}
        excludes = {1: {1, 2}, 2: {1, 2}, 3: {3}}
        def value(new, surviving=frozenset(scores)):
            return route_value({1}, new, surviving, scores, excludes)
        self.assertEqual(value({1}), 1.)
        self.assertEqual(value({2}), 1.)
        self.assertGreater(value({3}), 1.)
        self.assertEqual(value({3}, {1}), 1.)
        self.assertEqual(value({3}, {3}), .8)
        self.assertEqual(value({3}, set()), 0.)

    def test_second_road_opens_a_different_settlement_route(self):
        game = Game([Fast211(c) for c in Color], seed=16)
        for _ in range(9):
            game.execute(game.state.current_player().decide(game, game.playable_actions))
        board = game.state.board
        color = game.state.current_color()
        original = Fast211(color).decide(game, game.playable_actions)
        choice = Fast212(color).decide(game, game.playable_actions)
        self.assertEqual(choice.action_type, T.BUILD_ROAD)
        self.assertEqual(DistinctRoutes(color).decide(game, game.playable_actions), choice)
        self.assertIn(choice, game.playable_actions)

        def reachable(b):
            return {n for edge in b.buildable_edges(color) for n in edge if n in b.board_buildable_ids}

        prior = reachable(board)
        self.assertTrue(prior)
        for action in (original, choice):
            trial = board.copy()
            trial.build_road(color, action.value)
            if action == original:
                self.assertEqual(reachable(trial), prior)
            if action == choice:
                self.assertTrue(reachable(trial) - prior)
        self.assertEqual(reachable(board), prior)

    def test_first_road_and_settlement_remain_unchanged(self):
        game = Game([Fast211(c) for c in Color], seed=16)
        for _ in range(2):
            original = game.state.current_player().decide(game, game.playable_actions)
            self.assertEqual(Fast212(original.color).decide(game, game.playable_actions), original)
            game.execute(original)

    def test_guard_preserves_a_road_that_already_opens_a_site(self):
        game = Game([Fast211(c) for c in Color], seed=15)
        for _ in range(11):
            game.execute(game.state.current_player().decide(game, game.playable_actions))
        state = game.state
        color = state.current_color()
        original = Fast211(color).decide(game, game.playable_actions)
        trial = state.board.copy()
        trial.build_road(color, original.value)
        def sites(board):
            return {n for e in board.buildable_edges(color) for n in e if n in board.board_buildable_ids}
        self.assertTrue(sites(trial) - sites(state.board))
        self.assertNotEqual(Fast212(color).decide(game, game.playable_actions), original)
        self.assertEqual(DistinctRoutes(color).decide(game, game.playable_actions), original)
