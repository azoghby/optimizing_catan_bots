"""OpenHex robber reports from synthetic replay events."""

import unittest

from evaluations.hexbridge.replay import summarize


ORE = {"x": 0, "y": 0, "z": 0}
OTHER = {"x": 2, "y": -2, "z": 0}
ROLL = {"type": "diceRolled", "player": "blue", "die1": 3, "die2": 3}
SETTLE = {
    "type": "setupSettlementPlaced", "player": "red",
    "vertex": {"x": 1, "y": 0, "z": 0},
}
CITY = dict(SETTLE, type="cityBuilt")


def report(events, board=True):
    replay = {
        "gameId": "test", "status": "completed", "events": events,
        "players": [{"color": c, "name": c, "botId": c} for c in ("red", "blue")],
    }
    if board:
        replay["board"] = {
            "tiles": [
                {"location": ORE, "terrain": "mountains", "number": 6},
                {"location": OTHER, "terrain": "mountains", "number": 6},
            ],
            "robber": ORE,
        }
    return summarize(replay)["players"]


class RobberReport(unittest.TestCase):
    def test_no_board_still_counts_successful_theft(self):
        red, blue = report([
            {"type": "resourceStolen", "player": "blue", "target": "red"},
            {"type": "nothingToSteal", "player": "blue", "target": "red"},
        ], board=False)
        self.assertEqual((red["stolen_from"], blue["stolen_by"]), (1, 1))
        self.assertEqual((red["stolen_by"], blue["stolen_from"]), (0, 0))
        self.assertIsNone(red["missed_production"])
        self.assertIsNone(red["missed_total"])

    def test_city_and_both_kinds_of_move(self):
        red, blue = report([
            SETTLE, ROLL, CITY, ROLL,
            {"type": "knightPlayed", "player": "red", "location": OTHER}, ROLL,
            {"type": "robberMoved", "player": "blue", "hex": ORE}, ROLL,
            {"type": "playerLeft", "player": "red"}, ROLL,
        ])
        self.assertEqual(red["missed_production"], {"ore": 5})
        self.assertEqual(red["missed_total"], 5)
        self.assertEqual(blue["missed_total"], 0)

    def test_stock_returns_and_single_claimant_partial_payment(self):
        red, _ = report([
            SETTLE, CITY,
            {"type": "resourcesProduced", "production": {"red": {"ore": 19}}},
            {"type": "yearOfPlentyPlayed", "player": "blue", "resources": ["ore", "ore"]},
            ROLL,
            {"type": "bankTradeExecuted", "player": "blue",
             "offering": {"wood": 4}, "requesting": {"ore": 1}},
            ROLL,
            {"type": "resourcesDiscarded", "player": "red", "resources": {"ore": 2}},
            ROLL,
        ])
        self.assertEqual(red["missed_total"], 1 + 0 + 2)

    def test_two_claimants_exhaust_stock_even_on_different_hexes(self):
        red, blue = report([
            SETTLE,
            dict(SETTLE, player="blue", vertex={"x": 3, "y": -2, "z": 0}),
            {"type": "resourcesProduced", "production": {"blue": {"ore": 18}}},
            ROLL,
        ])
        self.assertEqual((red["missed_total"], blue["missed_total"]), (0, 0))
