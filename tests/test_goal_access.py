"""Regressions for the public draft from OpenHex game 3218543055a24830."""

from unittest import TestCase

from catanatron import Color, Game
from catanatron.models.map import CatanMap, build_map
from catanatron.state_functions import get_player_freqdeck

from evaluations.goal_access import Access, Candidate


def fourth_pick():
    # Public terrain in the base map's spiral order. Only the first three
    # players' setup moves are loaded. No private hands or later events.
    base = build_map("BASE")
    terrain = [
        ("WOOD", 11), ("SHEEP", 5), ("WOOD", 6), ("BRICK", 3),
        ("WOOD", 10), ("BRICK", 9), ("WHEAT", 4), ("WHEAT", 10),
        ("ORE", 9), ("SHEEP", 12), ("WHEAT", 11), ("ORE", 4),
        ("SHEEP", 8), ("BRICK", 5), (None, None), ("WOOD", 2),
        ("ORE", 6), ("SHEEP", 3), ("WHEAT", 8),
    ]
    for tile, (resource, number) in zip(base.land_tiles.values(), terrain, strict=True):
        tile.resource, tile.number = resource, number
    layout = CatanMap.from_tiles(base.tiles)
    layout.port_nodes = {
        "SHEEP": {48, 49}, "BRICK": {52, 53}, "WOOD": {25, 26},
        None: {32, 33, 35, 36, 38, 39, 28, 29}, "ORE": {40, 44}, "WHEAT": {45, 47},
    }
    game = Game([Candidate(c) for c in Color], seed=71, catan_map=layout)
    for n in (20, (20, 22), 6, (6, 23), 8, (8, 27)):
        game.execute(next(a for a in game.playable_actions if a.value == n))
    return game


class AccessTest(TestCase):
    def test_actual_board_consecutive_pair(self):
        game = fourth_pick()
        color = game.state.current_color()
        draft = Access(game.state, color)
        for expected in (13, (13, 14), 17, (17, 39)):
            action = Candidate(color).decide(game, game.playable_actions)
            self.assertEqual(action.value, expected)
            game.execute(action)
        self.assertEqual(tuple(get_player_freqdeck(game.state, color)), (1, 1, 1, 0, 0))
        self.assertEqual(len(draft.numbers[13] | draft.numbers[17]), 6)
        self.assertEqual([x + y for x, y in zip(draft.rates[13], draft.rates[17])],
                         [3, 6, 5, 2, 3])

    def test_exact_pair_search_matches_unpruned(self):
        game = fourth_pick()
        draft = Access(game.state, game.state.current_color())
        exhaustive = []
        for first in draft.legal:
            remaining = draft.legal - draft.exclude[first]
            for second in remaining:
                sites = ((draft.routes(first) | draft.routes(second)) & remaining) - draft.exclude[second]
                gain = max((draft.destination(n, (first, second)) for n in sites), default=0.)
                self.assertLessEqual(gain, draft.max_gain)
                exhaustive.append((draft.pair(first, second) + .1 * gain, first, second))
        self.assertEqual(len(exhaustive), 1706)
        self.assertEqual(max(exhaustive)[1:], (13, 17))
        self.assertEqual(draft.settlement(game.playable_actions).value, 13)

    def test_snake_uses_only_legal_remaining_sites(self):
        game = Game([Candidate(c) for c in Color], seed=42)
        for _ in range(16):
            player = Candidate(game.state.current_color())
            move = player.decide(game, game.playable_actions)
            self.assertIn(move, game.playable_actions)
            game.execute(move)
        self.assertFalse(game.state.is_initial_build_phase)
