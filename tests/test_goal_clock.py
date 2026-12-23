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

    @patch("evaluations.hexbridge.ladder.time.sleep")
    @patch("evaluations.hexbridge.ladder.match")
    def test_transient_poll_failure_does_not_rejoin(self, match_game, sleep):
        from urllib.error import URLError
        from evaluations.hexbridge.ladder import play
        from tempfile import TemporaryDirectory
        from pathlib import Path

        api = Mock(side_effect=[[], {"queued":{"4p":True}}, URLError("timeout"), [{"id":"active"}]])
        match_game.return_value = {"id":"active","status":"completed"}
        with TemporaryDirectory() as folder, patch("evaluations.hexbridge.ladder.HOME",Path(folder)):
            result = play(api, "expert")
        self.assertEqual(result["id"], "active")
        self.assertEqual([c.args[0] for c in api.call_args_list],
                         ["games?status=active","queue/status","games?status=active","games?status=active"])
