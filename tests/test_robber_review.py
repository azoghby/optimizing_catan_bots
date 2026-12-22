"""Robber losses are paid thefts and foregone production on actual rolls."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from catanatron import Color

from browser.review import analyze, blocked_cards


class RobberReview(unittest.TestCase):
    def setUp(self):
        red = Color.RED
        self.board = SimpleNamespace(
            robber_coordinate=(0, 0, 0),
            buildings={
                1: (red, "CITY"),
                2: (red, "SETTLEMENT"),
                3: (Color.BLUE, "CITY"),
                4: (red, "SETTLEMENT"),
            },
            map=SimpleNamespace(
                land_tiles={
                    (0, 0, 0): SimpleNamespace(
                        resource="WHEAT", number=8, nodes=dict(a=1, b=2, c=3)
                    ),
                    (1, 0, -1): SimpleNamespace(
                        resource="WHEAT", number=8, nodes=dict(a=4)
                    ),
                }
            ),
        )

    def test_same_roll_and_shortage(self):
        board = self.board
        self.assertEqual(blocked_cards(board, [19] * 5, 8), [0, 0, 0, 3, 0])
        self.assertEqual(blocked_cards(board, [19] * 5, 6), [0] * 5)
        self.assertEqual(blocked_cards(board, [5] * 5, 8), [0] * 5)
        self.assertEqual(board.robber_coordinate, (0, 0, 0))

    def test_red_only_and_no_discard(self):
        game = Mock()
        game.state.board = self.board
        game.state.resource_freqdeck = [19] * 5
        records = [
            [["BLUE", "MOVE_ROBBER", [[0, 0, 0], "RED"]], "BRICK"],
            [["ORANGE", "MOVE_ROBBER", [[0, 0, 0], "BLUE"]], "ORE"],
            [["BLUE", "MOVE_ROBBER", [[0, 0, 0], None]], None],
            [["RED", "DISCARD_RESOURCE", "SHEEP"], "SHEEP"],
            [["WHITE", "ROLL", [4, 4]], [4, 4]],
        ]
        result = analyze(game, records)
        self.assertEqual(result["stolen"], [0, 1, 0, 0, 0])
        self.assertEqual(result["blocked"], [0, 0, 0, 3, 0])
        self.assertEqual(result["actual"], [0, 0, 0, 1, 0])
