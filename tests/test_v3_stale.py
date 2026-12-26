"""Simulate stale trade races using the local request loop and a scripted API."""
from unittest import TestCase
from unittest.mock import Mock, patch

from evaluations.hexbridge import ladder


def view(tid, *, proposer="blue", counter=None, turn=19):
    trade = dict(tradeId=tid, proposer=proposer, counterTo=counter, accepting=[],
                 rejected=[], offering={"ore": 1}, requesting={"wood": 1})
    active = "red" if counter is not None else proposer
    state = dict(currentPlayer=active, trades=[trade], turnNumber=turn, board={"tiles": []})
    return dict(state=state, game={"status": "active"}, your_color="red")


def events(start, *items):
    return dict(events=[dict(seq=i, event=e) for i, e in enumerate(items, start)])


def completed(doc):
    return dict(doc, game=dict(status="completed", players=[]))


class StaleTradeTests(TestCase):
    def run_script(self, calls, decisions, remaining=60):
        api = Mock(side_effect=calls)
        decide = Mock(side_effect=decisions)
        with (patch.object(ladder, "Seat") as seat,
              patch.object(ladder.time, "sleep"),
              patch.object(ladder, "remaining", return_value=remaining),
              patch("sys.stderr")):
            seat.return_value.decide = decide
            result = ladder.match(api, "fixture", "expert")
        paths = [call.args[0].split("/")[-1] for call in api.call_args_list]
        sent = [call.args[1]["action"] for call in api.call_args_list if len(call.args) == 2]
        return result, decide, paths, sent

    def test_trade_changed_during_events_fetch_skips_old_decision(self):
        old, fresh = view(8), view(9)
        original = dict(type="tradeProposed", tradeId=8)
        replacement = dict(type="tradeProposed", tradeId=9)
        action = dict(type="acceptTrade", tradeId=9)
        result, decide, paths, sent = self.run_script(
            [old, events(0, original), fresh, fresh, events(1, replacement),
             fresh, {"success": True}, completed(fresh)], [action])
        self.assertEqual(sent, [action])
        self.assertEqual(result["moves"], 1)
        decide.assert_called_once_with(fresh["state"], "red", [original, replacement], allow_offers=True)
        self.assertEqual(paths.count("events?after=0"), 1)

    def test_refused_acceptance_refreshes_and_never_reposts_old_id(self):
        old, fresh = view(8), view(11, proposer="white", turn=20)
        accept = dict(type="acceptTrade", tradeId=8)
        reject = dict(type="rejectTrade", tradeId=11)
        result, decide, paths, sent = self.run_script(
            [old, events(0), old, {"success": False, "error": "Trade not found"},
             fresh, events(0), fresh, {"success": True}, completed(fresh)], [accept, reject])
        self.assertEqual(sent, [accept, reject])
        self.assertEqual(paths[paths.index("actions") + 1], "state")
        self.assertEqual(decide.call_args.args[0], fresh["state"])
        self.assertEqual(result["moves"], 1)

    def test_auto_closed_original_leaves_a_live_counter(self):
        old, fresh = view(8, proposer="red"), view(9, counter=8)
        cancel = dict(type="cancelTrade", tradeId=8)
        confirm = dict(type="confirmTrade", tradeId=9)
        result, decide, _, sent = self.run_script(
            [old, events(0), old, {"success": False, "error": "Trade not found"},
             fresh, events(0), fresh, {"success": True}, completed(fresh)], [cancel, confirm],
            remaining=10)
        self.assertEqual(sent, [cancel, confirm])
        self.assertFalse(decide.call_args.kwargs["allow_offers"])
        self.assertEqual(result["moves"], 1)

    def test_roll_phase_refusal_is_not_a_successful_rejection(self):
        old = view(3)
        result, _, paths, sent = self.run_script(
            [old, events(0), old, {"success": False, "error": "Must roll dice first"},
             completed(old)], [dict(type="rejectTrade", tradeId=3)])
        self.assertEqual(paths[-2:], ["actions", "state"])
        self.assertEqual(len(sent), 1)
        self.assertEqual(result["moves"], 0)
