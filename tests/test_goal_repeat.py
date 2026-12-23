"""Reconstruct turn 19 of OpenHex replay 8b326fc091684644, including both swaps."""

import unittest

from catanatron import Color
from catanatron.models.board import Board
from catanatron.models.enums import Action, ActionRecord, ActionType as T
from catanatron.models.map import CatanMap, build_map

from bots.bot import choose
from bots.trade_policy import PublicSeat, TradeTable
from bots.v23 import ReviewedTable
from evaluations.goal_repeat import purchase, sequence_cost, transfers

RED, BLUE, ORANGE, WHITE = Color.RED, Color.BLUE, Color.ORANGE, Color.WHITE
ORE = (0, 0, 0, 0, 1)
BRICK = (0, 1, 0, 0, 0)
SHEEP = (0, 0, 1, 0, 0)
TWO_BRICK = (0, 2, 0, 0, 0)
FIRST = ActionRecord(Action(BLUE, T.CONFIRM_TRADE, BRICK + ORE + (RED,)), None)
SECOND = ActionRecord(Action(BLUE, T.CONFIRM_TRADE, SHEEP + ORE + (RED,)), None)


def board19():
    # Coordinates projected through the OpenHex bridge. Use the recorded
    # topology rather than the map generator's random terrain and ports.
    tiles = build_map("BASE")
    for (x, y), item, number in (
        ((0, 0), "ORE", 11), ((1, 0), "WOOD", 3), ((1, -1), None, None),
        ((0, -1), "ORE", 9), ((-1, 0), "BRICK", 4), ((-1, 1), "SHEEP", 5),
        ((0, 1), "SHEEP", 6), ((2, 0), "WHEAT", 11), ((2, -1), "WHEAT", 4),
        ((2, -2), "BRICK", 8), ((1, -2), "BRICK", 10), ((0, -2), "ORE", 5),
        ((-1, -1), "WOOD", 2), ((-2, 0), "WOOD", 6), ((-2, 1), "WHEAT", 3),
        ((-2, 2), "SHEEP", 8), ((-1, 2), "WOOD", 10), ((0, 2), "WHEAT", 9),
        ((1, 1), "SHEEP", 12),
    ):
        tile = tiles.land_tiles[x, y, -x-y]
        tile.resource, tile.number = item, number
    layout = CatanMap.from_tiles(tiles.tiles)
    layout.port_nodes = {None: {48, 49, 32, 33, 35, 36, 40, 44}, "ORE": {52, 53},
                         "SHEEP": {25, 26}, "WHEAT": {28, 29}, "BRICK": {38, 39},
                         "WOOD": {45, 47}}
    board = Board(layout)
    board.robber_coordinate = (0, 1, -1)
    for c, a, b in ((ORANGE, 10, 9), (RED, 3, 2), (BLUE, 21, 43), (WHITE, 17, 18),
                    (WHITE, 14, 13), (BLUE, 7, 24), (RED, 23, 22), (ORANGE, 0, 20)):
        board.build_settlement(c, a, True)
        board.build_road(c, (a, b))
    for c, a, b in ((BLUE, 43, 44), (BLUE, 44, 40), (WHITE, 18, 40), (RED, 22, 49)):
        board.build_road(c, (a, b))
    board.build_settlement(BLUE, 40)
    board.build_city(ORANGE, 0)
    return board


class RepeatDeals(unittest.TestCase):
    def setUp(self):
        self.board = board19()
        self.red = PublicSeat(RED, 2, 6)
        self.blue = PublicSeat(BLUE, 3, 9)
        self.table = TradeTable((PublicSeat(ORANGE, 3, 4), self.red, self.blue,
                                 PublicSeat(WHITE, 2, 2, dev_count=2)),
                                BLUE, own_points=2, bank=(17, 15, 14, 14, 14))
        self.hand = (1, 1, 1, 1, 2)
        self.net = transfers([FIRST, SECOND], BLUE, RED)
        # Single hypothetical world equal to the revealed replay. Live
        # decisions instead receive public posterior samples.
        self.samples = ((0, 2, 3, 2, 2),)

    def test_turn_only_counts_completed_deals_with_us(self):
        other = ActionRecord(Action(BLUE, T.CONFIRM_TRADE, SHEEP + ORE + (ORANGE,)), None)
        pending = ActionRecord(Action(BLUE, T.OFFER_TRADE, TWO_BRICK + ORE), None)
        self.assertEqual(transfers([FIRST, other, SECOND, pending], BLUE, RED), (0, -1, -1, 0, 2))
        for k in (T.END_TURN, T.BUILD_CITY, T.MARITIME_TRADE):
            reset = ActionRecord(Action(BLUE, k, None), None)
            self.assertEqual(transfers([FIRST, reset, SECOND], BLUE, RED), (0, 0, -1, 0, 1))

    def test_turn_19_city_already_funded_by_generic_port(self):
        self.assertIn(None, self.board.get_player_port_resources(BLUE))
        theirs = purchase(self.board, self.blue, self.table, True)
        self.assertEqual(theirs((0, 2, 3, 2, 2)), theirs((0, 0, 3, 2, 3)))
        review = sequence_cost(self.board, RED, self.hand, self.table, self.net,
                               self.samples, True, TWO_BRICK + ORE)
        self.assertEqual(review(BLUE, ORE, TWO_BRICK), 0.)

    def test_without_port_last_ore_matters_but_competing_yes_reduces_cost(self):
        self.board.player_port_resources_cache[BLUE] = set()
        def cost(competing):
            review = sequence_cost(self.board, RED, self.hand, self.table, self.net,
                                   self.samples, True, competing)
            return review(BLUE, ORE, TWO_BRICK)
        self.assertGreater(cost(()), 0.)
        self.assertGreater(cost(TWO_BRICK + ORE), 0.)
        self.assertLess(cost(TWO_BRICK + ORE), cost(()))

    def test_response_changes_only_when_refusal_could_matter(self):
        actions = [Action(RED, kind, TWO_BRICK + ORE + (2,))
                   for kind in (T.REJECT_TRADE, T.ACCEPT_TRADE)]

        def response(competing):
            review = sequence_cost(self.board, RED, self.hand, self.table, self.net,
                                   self.samples, True, competing)
            table = ReviewedTable(**vars(self.table), review=review)
            return choose(RED, self.hand, self.board, actions, False, table).action_type

        self.assertEqual(response(TWO_BRICK + ORE), T.ACCEPT_TRADE)
        self.board.player_port_resources_cache[BLUE] = set()
        self.assertEqual(response(()), T.COUNTER_TRADE)
        self.assertEqual(response(TWO_BRICK + ORE), T.ACCEPT_TRADE)

    def test_counter_23_funds_our_own_settlement(self):
        hand = (1, 1, 0, 1, 3)
        samples = ((0, 2, 4, 2, 1),)
        net = transfers([FIRST], BLUE, RED)
        review = sequence_cost(self.board, RED, hand, self.table, net, samples, True, ())
        self.assertEqual(review(BLUE, ORE, SHEEP), 0.)
