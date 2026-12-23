"""Public setup checks for the early-build experiment."""

from unittest import TestCase

import numpy as np
from catanatron import Color, Game
from catanatron.models.map import CatanMap, build_map

from evaluations.goal_tempo import Candidate, build_value, forecasts, funded


def third_seat():
    # Public board from reference seed 310022, in base spiral order.
    base = build_map("BASE")
    terrain = [
        ("SHEEP", 11), ("ORE", 5), ("WHEAT", 6), ("SHEEP", 3),
        ("BRICK", 9), ("WOOD", 4), (None, None), ("WOOD", 9),
        ("BRICK", 12), ("WHEAT", 11), ("BRICK", 4), ("ORE", 8),
        ("WHEAT", 10), ("ORE", 5), ("SHEEP", 2), ("WHEAT", 6),
        ("WOOD", 3), ("SHEEP", 8), ("WOOD", 10),
    ]
    for tile, pair in zip(base.land_tiles.values(), terrain, strict=True):
        tile.resource, tile.number = pair
    layout = CatanMap.from_tiles(base.tiles)
    layout.port_nodes = {
        "WOOD": {48, 49}, None: {38, 39, 52, 53, 25, 26, 28, 29},
        "ORE": {32, 33}, "BRICK": {35, 36}, "WHEAT": {40, 44}, "SHEEP": {45, 47},
    }
    return Game([Candidate(c) for c in Color], seed=71, catan_map=layout)


class BuildTempo(TestCase):
    def test_city_can_beat_closed_expansion(self):
        self.assertGreater(build_value(.75, 0., 0., 0), build_value(.1, 1., .9, 0))
        self.assertGreater(build_value(.1, 1., .9, 8), build_value(.75, 0., 0., 0))
        self.assertEqual(build_value(.5, 0., 0., 12), build_value(.5, 0., 0., 0))

    def test_whole_exchanges_reserve_the_road_and_house(self):
        hands = np.array([[3, 2, 1, 0, 0], [4, 2, 1, 0, 0]])
        cost = (2, 2, 1, 1, 0)
        self.assertEqual(funded(hands, cost, (2, 4, 4, 4, 4)).tolist(), [False, True])
        self.assertFalse(funded(hands, cost, (4,) * 5).any())

    def test_starting_cards_only_on_return_pick(self):
        layout = third_seat().state.board.map
        income, with_setup, rates = forecasts(layout, 2)
        for node in layout.land_nodes:
            cards = sum(t.resource is not None for t in layout.adjacent_tiles[node])
            self.assertTrue(np.all((with_setup[node] - income[node]).sum(axis=1) == cards))
        self.assertEqual(rates[48].tolist(), [2, 4, 4, 4, 4])
        self.assertEqual(rates[38].tolist(), [3] * 5)

    def test_road_fallback_survives_both_cutoffs(self):
        game = third_seat()
        hero = game.state.colors[2]
        for value in (2, (2, 3), 17, (17, 18), 14, (14, 37), 7, (6, 7),
                      12, (11, 12), 5, (0, 5), 19, (19, 20), 34, (33, 34)):
            if game.state.current_color() == hero:
                self.assertEqual(Candidate(hero).decide(game, game.playable_actions).value, value)
            game.execute(next(a for a in game.playable_actions if a.value == value))
        board = game.state.board
        sites = {n for edge in board.buildable_edges(hero)
                 for n in edge if n in board.board_buildable_ids}
        self.assertEqual(sites, {36, 38})
