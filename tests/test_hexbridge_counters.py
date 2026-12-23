"""OpenHex may keep a counter alive after an original closes."""

import unittest
from unittest.mock import Mock, patch

from evaluations.hexbridge.agent import Expert, Seat
from evaluations.hexbridge.ladder import match

from .test_trades import opening, set_hand


class DetachedCounter(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.actor, self.rival = self.game.state.colors[:2]
        self.hero = self.actor.name.lower()
        set_hand(self.game, self.actor, (0, 1, 0, 1, 3))
        set_hand(self.game, self.rival, (0, 0, 0, 1, 0))
        self.seat = Seat.__new__(Seat)
        self.seat.geometry = Mock()
        self.seat.geometry.project.return_value = self.game
        self.seat.policy = Expert
        self.counter = {
            "tradeId": 15,
            "counterTo": 14,
            "proposer": self.rival.name.lower(),
            "offering": {"wheat": 1},
            "requesting": {"brick": 1},
            "accepting": [],
            "rejected": [],
        }
        self.state = {"currentPlayer": self.hero, "trades": [self.counter]}

    def test_counter_funds_city(self):
        self.assertEqual(
            self.seat.decide(self.state, self.hero, []),
            {"type": "confirmTrade", "tradeId": 15},
        )

    def test_missing_payment_rejects_only_the_counter_considered(self):
        self.state["trades"].insert(0, dict(self.counter, tradeId=13, requesting={"wood": 1}))
        self.assertEqual(
            self.seat.decide(self.state, self.hero, []),
            {"type": "rejectTrade", "tradeId": 13},
        )

    @patch("evaluations.hexbridge.ladder.time.sleep")
    @patch("evaluations.hexbridge.ladder.Seat")
    def test_no_wait_for_responses_to_closed_offer(self, seat, sleep):
        seat.return_value = self.seat
        self.state.update(board={"tiles": []}, turnNumber=4)
        active = {"state": self.state, "game": {"status": "active"}, "your_color": self.hero}
        done = dict(active, game={"status": "completed", "players": []})
        api = Mock(side_effect=[active, {"events": []}, active, {"success": True}, done])
        match(api, "test", "expert")
        sleep.assert_not_called()
        self.assertEqual(
            api.call_args_list[3].args[1]["action"],
            {"type": "confirmTrade", "tradeId": 15},
        )
