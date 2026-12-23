"""Regression checks for the low-output opening in game 8b326fc091684644."""

from unittest import TestCase

from catanatron import Color, Game
from catanatron.models.map import CatanMap, build_map

from evaluations.goal_output import Candidate, Output


def setup():
    base = build_map("BASE")
    terrain = [
        ("ORE", 11), (None, None), ("ORE", 9), ("BRICK", 4),
        ("SHEEP", 5), ("SHEEP", 6), ("WOOD", 3), ("BRICK", 8),
        ("BRICK", 10), ("ORE", 5), ("WOOD", 2), ("WOOD", 6),
        ("WHEAT", 3), ("SHEEP", 8), ("WOOD", 10), ("WHEAT", 9),
        ("SHEEP", 12), ("WHEAT", 11), ("WHEAT", 4),
    ]
    for tile, pair in zip(base.land_tiles.values(), terrain, strict=True):
        tile.resource, tile.number = pair
    layout = CatanMap.from_tiles(base.tiles)
    layout.port_nodes = {
        None: {32, 33, 35, 36, 40, 44, 48, 49},
        "ORE": {52, 53}, "SHEEP": {25, 26}, "WHEAT": {28, 29},
        "BRICK": {38, 39}, "WOOD": {45, 47},
    }
    return Game([Candidate(c) for c in Color], seed=1, catan_map=layout)


def play(game, *moves):
    for n in moves:
        game.execute(next(a for a in game.playable_actions if a.value == n))


def income(draft, first, second):
    raw = draft.total[first] + draft.total[second]
    outcomes = sum(6 - abs(7 - n) for n in draft.numbers[first] | draft.numbers[second])
    return raw, outcomes


class OutputTest(TestCase):
    def test_correlated_return_replaced_with_generic_port(self):
        game = setup()
        play(game, 10, (9, 10), 3, (2, 3), 21, (21, 43), 17, (17, 18),
             14, (13, 14), 7, (7, 24))
        hero = game.state.current_color()
        draft = Output(game.state, hero)
        self.assertEqual(income(draft, 3, 23), (16, 11))
        pick = Candidate(hero).decide(game, game.playable_actions)
        self.assertIn(pick.value, game.state.board.map.port_nodes[None])
        self.assertEqual(income(draft, 3, pick.value), (17, 17))

    def test_earlier_claim_changes_rival_setup(self):
        game = setup()
        play(game, 10, (9, 10))
        hero = game.state.current_color()
        first = Candidate(hero).decide(game, game.playable_actions)
        self.assertEqual(first.value, 21)
        game.execute(first)
        game.execute(Candidate(hero).decide(game, game.playable_actions))
        # Recorded Blue settlement 21 is taken. Expert's legal alternative
        # was 3 toward 2. Preserve the other recorded opponents' picks.
        play(game, 3, (2, 3), 17, (17, 18), 14, (13, 14), 7, (7, 24))
        second = Candidate(hero).decide(game, game.playable_actions)
        self.assertEqual(income(Output(game.state, hero), first.value, second.value), (20, 17))
        game.execute(second)

    def test_same_hex_more_exposed_than_two_independent_hexes(self):
        game = setup()
        first, second = 3, 5
        draft = Output(game.state, game.state.current_color())
        independent = Output(game.state, game.state.current_color())
        independent.tiles[second] = {str(k): v for k, v in draft.tiles[second].items()}
        self.assertGreater(independent.pair(first, second), draft.pair(first, second))
