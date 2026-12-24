from unittest import TestCase
from types import SimpleNamespace
from bots.land_strategy import ROAD_SETTLEMENT
from evaluations.goal_v2horizon import progress


class NextTurnTests(TestCase):
    def test_road_and_port(self):
        rates = [4] * 5
        f = SimpleNamespace(rates=rates, chance=lambda hand, cost: .25)
        routes = [(ROAD_SETTLEMENT, 1, 1)]
        def score(cards):
            return progress(cards, f, routes, (8,) * 5)
        self.assertEqual(score((1, 0, 0, 1, 0)), .25)
        self.assertGreater(score((1, 1, 0, 0, 0)), .25)
        self.assertEqual(score((1, 0, 0, 2, 0)), .25)
        rates[3] = 2
        self.assertGreater(score((1, 0, 0, 2, 0)), .25)
