"""OpenHex 47648e42196a4056, turn 29 before confirming White's counter."""
import unittest

from catanatron import Color, Game, state_functions as sf
from catanatron.models.enums import Action, ActionPrompt, ActionType as T
from catanatron.models.map import CatanMap, build_map
from catanatron.models.player import HumanPlayer

from bots.practice import Expert
from evaluations.goal_port import Candidate, independent_line
from .test_trades import set_hand, set_public_points

B, W, R, O = Color.BLUE, Color.WHITE, Color.RED, Color.ORANGE
PRICE = (0, 0, 2, 0, 0, 0, 0, 0, 0, 1)


def turn29():
    """Recorded occupied nodes, roads, port rates, bank and hand sizes."""
    base = build_map("BASE")
    for xy, resource, roll in (
        ((0, 0), None, None), ((1, 0), "WOOD", 6), ((1, -1), "SHEEP", 3),
        ((0, -1), "ORE", 11), ((-1, 0), "WOOD", 9), ((-1, 1), "SHEEP", 4),
        ((0, 1), "BRICK", 5), ((2, 0), "WHEAT", 9), ((2, -1), "WHEAT", 12),
        ((2, -2), "WOOD", 11), ((1, -2), "SHEEP", 4), ((0, -2), "WHEAT", 8),
        ((-1, -1), "ORE", 10), ((-2, 0), "ORE", 5), ((-2, 1), "BRICK", 2),
        ((-2, 2), "SHEEP", 6), ((-1, 2), "WOOD", 3), ((0, 2), "BRICK", 8),
        ((1, 1), "WHEAT", 10),
    ):
        tile = base.land_tiles[(*xy, -sum(xy))]
        tile.resource, tile.number = resource, roll
    game = Game([HumanPlayer(c) for c in Color], seed=1, catan_map=CatanMap.from_tiles(base.tiles))
    s = game.state
    b = s.board
    b.robber_coordinate = (1, -2, 1)
    b.map.port_nodes = {"SHEEP": {48, 49}, "WOOD": {52, 53}, "WHEAT": {32, 33},
                        "BRICK": {35, 36}, "ORE": {45, 47},
                        None: {38, 39, 40, 44, 25, 26, 28, 29}}
    for c, nodes in ((B, [19, 6, 43, 40]), (W, [13, 29]), (R, [22, 0, 52]), (O, [16, 11])):
        for n in nodes:
            b.build_settlement(c, n, True)
            sf.build_settlement(s, c, n, True)
            if n in (13, 29, 0, 11, 16):
                b.build_city(c, n)
                sf.build_city(s, c, n)
    for c, edges in (
        (B, [(19, 21), (6, 23), (21, 43), (43, 44), (40, 44), (19, 46), (46, 48)]),
        (W, [(13, 34), (29, 30)]),
        (R, [(22, 23), (0, 1), (23, 52)]),
        (O, [(16, 18), (11, 12), (17, 18), (3, 12)]),
    ):
        for edge in edges:
            b.build_road(c, edge)
            sf.build_road(s, c, edge, True)
        s.player_state[sf.player_key(s, c) + "_LONGEST_ROAD_LENGTH"] = b.road_lengths[c]
    s.is_initial_build_phase = False
    s.current_turn_index = s.current_player_index = s.colors.index(B)
    s.current_prompt = ActionPrompt.PLAY_TURN
    s.player_state[sf.player_key(s, B) + "_HAS_ROLLED"] = True
    s.player_state[sf.player_key(s, B) + "_HAS_ROAD"] = True
    set_public_points(game, B, 6)
    s.resource_freqdeck = [19] * 5
    for c in s.colors:
        for resource in ("WHEAT", "ORE"):
            s.player_state[sf.player_key(s, c) + "_" + resource + "_IN_HAND"] = 0
    for c, counts in ((B, (5, 0, 3, 4, 0)), (W, (0, 0, 0, 3, 2)),
                      (R, (6, 0, 0, 0, 1)), (O, (2, 0, 1, 0, 0))):
        set_hand(game, c, counts)
    game.execute(Action(B, T.OFFER_TRADE, (1, 0, 1, 0, 0, 0, 0, 0, 0, 2)))
    while s.current_color() != B:
        if s.current_color() == W:
            game.execute(Action(W, T.COUNTER_TRADE, PRICE))
        else:
            game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
    return game


class PortTest(unittest.TestCase):
    def setUp(self):
        self.game = turn29()
        self.state = self.game.state
        self.cancel, self.confirm = self.game.playable_actions

    def decide(self, cls=Candidate):
        bot = cls(B)
        bot.budget = 0
        return bot.decide(self.game, self.game.playable_actions)

    def test_replay_proves_equivalent_line_without_partner(self):
        self.assertEqual(self.state.resource_freqdeck, [6, 19, 15, 12, 16])
        self.assertEqual(self.decide(Expert), self.confirm)
        line = independent_line(self.game, self.confirm)
        self.assertEqual(line[0].value, ("WOOD", "WOOD", "WOOD", None, "BRICK"))
        self.assertEqual(line[1], Action(B, T.BUILD_SETTLEMENT, 48))
        actual = self.game.copy()
        actual.execute(self.confirm)
        for move in line[:2]:
            actual.execute(move)
        self.assertEqual(self.decide(), self.cancel)
        self.game.execute(self.cancel)
        for move in line:
            self.assertIn(move, self.game.playable_actions)
            self.game.execute(move)
        self.assertEqual(sf.get_player_freqdeck(self.state, B), [1, 0, 0, 3, 1])
        self.assertEqual(sf.get_player_freqdeck(self.state, B), sf.get_player_freqdeck(actual.state, B))
        self.assertEqual(self.state.board.buildings, actual.state.board.buildings)
        self.assertEqual(sf.get_player_freqdeck(self.state, W), [0, 0, 0, 3, 2])

    def test_fresh_agents_can_still_fund_port(self):
        for kind in (T.CANCEL_TRADE, T.MARITIME_TRADE, T.BUILD_SETTLEMENT):
            move = self.decide()
            self.assertEqual(move.action_type, kind)
            self.game.execute(move)
        self.assertIn("SHEEP", self.state.board.get_player_port_resources(B))
        self.assertIn(Action(B, T.MARITIME_TRADE, ("SHEEP", "SHEEP", None, None, "ORE")),
                      self.game.playable_actions)

    def test_existing_general_port(self):
        move = Action(B, T.CONFIRM_TRADE, (3, 0, 0, 0, 0, 0, 0, 0, 0, 1, W))
        line = independent_line(self.game, move)
        self.game.execute(self.cancel)
        self.assertEqual(len(line), 1)
        self.game.execute(line[0])
        self.assertEqual(sf.get_player_freqdeck(self.state, B), [2, 0, 3, 4, 1])

    def test_preserves_premium_city_and_endgame_prices(self):
        premium = Action(B, T.CONFIRM_TRADE, PRICE[:9] + (2, W))
        self.assertIsNone(independent_line(self.game, premium))
        set_hand(self.game, B, (5, 0, 3, 4, 1))
        self.assertIsNone(independent_line(self.game, self.confirm))
        set_hand(self.game, B, (5, 0, 3, 4, 0))
        set_public_points(self.game, B, 8)
        self.assertIsNone(independent_line(self.game, self.confirm))

    def test_missing_site_stock_or_piece(self):
        self.state.resource_freqdeck[4] = 0
        self.assertIsNone(independent_line(self.game, self.confirm))
        self.state.resource_freqdeck[4] = 16
        self.state.resource_freqdeck[1] = 0
        self.assertIsNone(independent_line(self.game, self.confirm))
        self.state.resource_freqdeck[1] = 19
        self.state.board.board_buildable_ids.remove(48)
        self.assertIsNone(independent_line(self.game, self.confirm))
        self.state.board.board_buildable_ids.add(48)
        self.state.player_state[sf.player_key(self.state, B) + "_SETTLEMENTS_AVAILABLE"] = 0
        self.assertIsNone(independent_line(self.game, self.confirm))

    def test_settlement_cannot_spend_the_reserved_pair(self):
        set_hand(self.game, B, (2, 1, 2, 1, 0))
        self.assertIsNone(independent_line(self.game, self.confirm))

    def test_incoming_brick_would_fund_the_settlement(self):
        brick = Action(B, T.CONFIRM_TRADE, (0, 0, 2, 0, 0, 0, 1, 0, 0, 0, W))
        self.assertIsNone(independent_line(self.game, brick))

    def test_already_funded_port(self):
        set_hand(self.game, B, (1, 1, 3, 1, 0))
        line = independent_line(self.game, self.confirm)
        self.assertEqual(len(line), 2)
        self.game.execute(self.cancel)
        for move in line:
            self.game.execute(move)
        self.assertEqual(sf.get_player_freqdeck(self.state, B), [0, 0, 0, 0, 1])
