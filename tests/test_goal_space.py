"""Replay the starting draft from OpenHex game 5453c2fea56e41d7."""

from unittest import TestCase

from catanatron import Color, Game
from catanatron.models.map import CatanMap, build_map

from bots.practice import Expert
from evaluations.goal_space import Candidate, open_sites, preserve_site, reachable


def setup():
    base = build_map("BASE")
    terrain = [
        ("WOOD", 11), ("BRICK", 9), ("WHEAT", 4), ("SHEEP", 5),
        ("WHEAT", 6), ("SHEEP", 3), (None, None), ("ORE", 5),
        ("SHEEP", 2), ("SHEEP", 6), ("ORE", 3), ("WHEAT", 8),
        ("ORE", 10), ("BRICK", 9), ("BRICK", 12), ("WOOD", 11),
        ("WOOD", 4), ("WOOD", 8), ("WHEAT", 10),
    ]
    for tile, pair in zip(base.land_tiles.values(), terrain, strict=True):
        tile.resource, tile.number = pair
    layout = CatanMap.from_tiles(base.tiles)
    layout.port_nodes = {
        None: {35, 36, 45, 47, 48, 49, 28, 29},
        "BRICK": {52, 53}, "SHEEP": {25, 26}, "WOOD": {32, 33},
        "ORE": {38, 39}, "WHEAT": {40, 44},
    }
    game = Game([Candidate(c) for c in Color], seed=1, catan_map=layout)
    for value in (7, (7, 24), 15, (14, 15), 11, (10, 11), 13, (12, 13),
                  2, (1, 2), 18, (17, 18)):
        game.execute(next(a for a in game.playable_actions if a.value == value))
    return game


class ExpansionSpace(TestCase):
    def test_takes_ore_port_without_covering_only_open_site(self):
        game = setup()
        s = game.state
        hero = s.current_color()
        self.assertEqual(open_sites(s, hero) & reachable(s.board, hero), {37})
        self.assertEqual(Expert(hero).decide(game, game.playable_actions).value, 37)
        for expected in (39, (38, 39)):
            a = Candidate(hero).decide(game, game.playable_actions)
            self.assertEqual(a.value, expected)
            game.execute(a)
        # Complete the recorded draft. A rival now cannot take the ore port.
        for value in (49, (22, 49)):
            game.execute(next(a for a in game.playable_actions if a.value == value))
        self.assertEqual(s.board.get_player_port_resources(hero), {"ORE"})
        self.assertEqual(open_sites(s, hero) & reachable(s.board, hero), {37})

    def test_do_not_override_an_unblocked_return_or_sacrifice_clear_income(self):
        game = setup()
        moves = {a.value: a for a in game.playable_actions}
        self.assertEqual(preserve_site(game.state, game.playable_actions, moves[49]), moves[49])
        subset = [moves[37], moves[26]]
        self.assertEqual(preserve_site(game.state, subset, moves[37]), moves[37])

    def test_second_road_can_avoid_a_known_race(self):
        game = setup()
        s = game.state
        hero = s.current_color()
        game.execute(next(a for a in game.playable_actions if a.value == 37))
        # The original start pointed to port 39, one road from a rival.
        self.assertEqual(Expert(hero).decide(game, game.playable_actions).value, (37, 38))
        road = Candidate(hero).decide(game, game.playable_actions)
        game.execute(road)
        self.assertEqual(open_sites(s, hero) & reachable(s.board, hero), {35})
