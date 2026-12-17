import unittest

from catanatron import Color, Game
from bots.v20 import Fast
from bots.v20_5 import PlanningBoard


class PlanningBoardTests(unittest.TestCase):
    def test_independent_nested_caches_and_connectivity(self):
        game = Game([Fast(c) for c in Color], seed=440)
        while game.state.is_initial_build_phase:
            game.execute(game.playable_actions[0])
        board = game.state.board
        color = game.state.current_color()
        board.buildable_edges(color)
        board.get_player_port_resources(color)
        expected = board.copy()
        trial = PlanningBoard.snapshot(board).copy()
        self.assertEqual(vars(expected), vars(trial))
        trial.connected_components[color][0].clear()
        trial.buildable_edges_cache[color].clear()
        trial.player_port_resources_cache[color].add("test")
        trial.roads.clear()
        self.assertEqual(vars(board), vars(expected))
