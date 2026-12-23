import unittest
from unittest.mock import Mock, patch

from evaluations.hexbridge.ladder import match


class Deadline(unittest.TestCase):
    def run_match(self, seconds):
        state = dict(board={"tiles":[]}, currentPlayer="red", trades=[], turnNumber=12)
        active = dict(state=state, game={"status":"active"}, your_color="red")
        done = dict(active, game={"status":"completed","players":[]})
        api = Mock(side_effect=[active, {"events":[]}, {"success":True}, done])
        with patch("evaluations.hexbridge.ladder.Seat") as seat, patch(
                "evaluations.hexbridge.ladder.remaining", return_value=seconds):
            seat.return_value.decide.return_value = {"type":"tradeWithBank"}
            match(api, "fixture", "expert")
            self.assertEqual(api.call_args_list[2].args[1]["action"]["type"], "tradeWithBank")
            return seat.return_value.decide.call_args.kwargs["allow_offers"]

    def test_budget(self):
        self.assertFalse(self.run_match(14))
        self.assertTrue(self.run_match(20))
