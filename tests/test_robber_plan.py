import unittest
from types import SimpleNamespace

from catanatron import Color

from bots.intelligence import BuildForecast
from bots.robber_plan import block_adjustments, gap
from bots.trade_policy import PublicSeat, TradeTable

CITY = (0, 0, 0, 2, 3)


class BlockPlans(unittest.TestCase):
    def compare(self, hand, bank=(19,) * 5, same=False):
        # One settlement receives ore on 6 and wheat on 9.
        rival = Color.BLUE
        board = SimpleNamespace(
            map=SimpleNamespace(
                land_tiles={
                    "ore": SimpleNamespace(resource="ORE", number=6, nodes={"a": 1}),
                    "wheat": SimpleNamespace(
                        resource="WHEAT", number=6 if same else 9, nodes={"a": 1}
                    ),
                }
            ),
            buildings={1: (rival, "SETTLEMENT")},
            roads={},
            buildable_node_ids=lambda c: [],
            buildable_edges=lambda c: [],
        )
        forecast = BuildForecast(((CITY, 1),), (0.0,) * 5, (4,) * 5, hand)
        seat = PublicSeat(rival, 7, sum(hand), forecast=forecast, hand_worlds=(hand,))
        scores = block_adjustments(
            board, TradeTable((seat,), Color.RED, bank=bank), Color.RED
        )
        return scores["ore", rival][1], scores["wheat", rival][1]

    def test_missing_card_flips_target(self):
        ore, wheat = self.compare((0, 0, 0, 1, 3))
        self.assertGreater(wheat, ore)
        ore, wheat = self.compare((0, 0, 0, 2, 2))
        self.assertGreater(ore, wheat)

    def test_already_funded_and_shortage(self):
        self.assertEqual(self.compare(CITY), (0, 0))
        self.assertEqual(self.compare((0, 0, 0, 1, 3), bank=(19, 19, 19, 0, 19))[1], 0)

    def test_shared_number_funds_both(self):
        ore, wheat = self.compare((0, 0, 0, 1, 2), same=True)
        self.assertAlmostEqual(ore, 0.48)
        self.assertEqual(ore, wheat)

    def test_port_requires_whole_exchange_and_stock(self):
        cards = (2, 0, 0, 1, 3)
        self.assertEqual(gap(cards, CITY, (2, 4, 4, 4, 4), (19,) * 5), 0)
        self.assertEqual(gap(cards, CITY, (3,) * 5, (19,) * 5), 1)
        self.assertEqual(gap(cards, CITY, (2,) * 5, (19, 19, 19, 0, 19)), 1)
