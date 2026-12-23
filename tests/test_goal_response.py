"""Public input and price-label invariants for the OpenHex trade model."""
import unittest

from evaluations.goal_response import _availability, _load, _predict, examples, partition, score
from .test_trades import opening, set_hand


WOOD = (1, 0, 0, 0, 0)
BRICK = (0, 1, 0, 0, 0)
ORE = (0, 0, 0, 0, 1)
EMPTY = (0,) * 5


def game(gid="fixture", bot="bot"):
    return dict(gameId=gid, status="completed", players=[
        dict(color=c, name=c, botId=bot + c) for c in "abcd"
    ], events=[
        dict(type="setupSettlementPlaced", player=c) for c in "abcd" for _ in range(2)
    ] + [
        dict(type="resourcesProduced", production={"a":{"wood":1},"b":{"brick":1},"c":{"ore":1}}),
        dict(type="tradeProposed", tradeId=1, player="a", offering={"wood":1}, requesting={"brick":1}),
    ])


class Response(unittest.TestCase):
    def setUp(self):
        self.g = opening()
        self.a, self.b, self.c, self.d = self.g.state.colors
        for seat, hand in zip(self.g.state.colors, (WOOD, BRICK, ORE, EMPTY)):
            set_hand(self.g, seat, hand)

    def test_training_matches_seat_view(self):
        _, x, *_ = next(examples(game()))
        self.assertAlmostEqual(score(self.g.state, self.a, WOOD + BRICK),
                               _predict(_load(), x, "executed"))

    def test_hidden_cards_cannot_change_prediction(self):
        before = score(self.g.state, self.a, WOOD + BRICK)
        set_hand(self.g, self.b, ORE)
        set_hand(self.g, self.c, BRICK)
        self.assertGreater(before, 0)
        self.assertEqual(score(self.g.state, self.a, WOOD + BRICK), before)
        self.assertLess(before, score(self.g.state, self.a, WOOD + BRICK, outcome="accepted"))

    def test_suppliers_cannot_pool_hands(self):
        self.assertEqual(score(self.g.state, self.a, WOOD + (0, 1, 0, 0, 1)), 0)
        self.assertEqual(score(self.g.state, self.a, WOOD + (0, 0, 1, 0, 0)), 0)
        self.assertEqual(score(self.g.state, self.a, BRICK + ORE), 0)

    def test_availability(self):
        self.assertAlmostEqual(_availability((2, 1, 1, 0, 0), (1, 1, 0, 0, 0), 2), 2/6)
        self.assertAlmostEqual(_availability((2, 1, 1, 0, 0), (1, 1, 0, 0, 0), 3), 3/4)

    def test_counter_is_not_a_direct_deal(self):
        g = game()
        g["events"].extend([
            dict(type="tradeAccepted", player="b", tradeId=1),
            dict(type="tradeProposed", tradeId=2, player="c", counterTo=1,
                 offering={"ore":1}, requesting={"wood":1}),
            dict(type="tradeExecuted", tradeId=2, player="c", partner="a",
                 offering={"ore":1}, requesting={"wood":1}),
        ])
        rows = list(examples(g))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][2:], (1, 0))
        self.assertEqual(rows[0][1], next(examples(game()))[1])

    def test_same_price_confirmed(self):
        g = game()
        g["events"].extend([
            dict(type="tradeAccepted", player="b", tradeId=1),
            dict(type="tradeExecuted", tradeId=1, player="a", partner="b",
                 offering={"wood":1}, requesting={"brick":1}),
        ])
        self.assertEqual(next(examples(g))[2:], (1, 1))

    def test_games_and_bot_ids_held_out(self):
        a, b, c = game("1","x"), game("2","y"), game("3","y")
        self.assertEqual(partition([a,a,b,c],[c]), ([a],[b],[c]))
