"""A ranked prompt comparison must be both historical and actor-filtered."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from evaluations import hexbridge, r_ranked_audit as audit


def fixture():
    return dict(gameId="test", status="completed", players=[dict(botId=audit.EXPERT, color="red")],
                events=[dict(type="diceRolled", player="blue"), dict(type="resourcesProduced"),
                        dict(type="diceRolled", player="red"), dict(type="robberMoved"),
                        dict(type="diceRolled", player="red"), dict(type="resourcesProduced"),
                        dict(type="playerLeft", player="orange"),
                        dict(type="diceRolled", player="red"), dict(type="resourcesProduced")])


def stub():
    ref = Mock()
    ref.convert_state_field_names.return_value = dict(
        board={}, players=[dict(color="red", hand={"wood": 1}, devCards={}),
                           dict(color="blue", hand={}, devCards={})])
    ref.Seat.return_value.decide.return_value = {"type": "endTurn"}
    return ref


class FilteredComparison(unittest.TestCase):
    def test_only_hero_production_prefix_before_departure(self):
        doc, ref = fixture(), stub()
        known = [{"type": "diceRolled", "player": "red"}]
        with patch.object(hexbridge, "local", ref, create=True), \
                patch.object(audit, "post_production") as restore, \
                patch.object(audit, "histories", return_value={"red": known}) as histories:
            result, = audit.compare(doc)
        restore.assert_called_once_with(doc, 6)
        histories.assert_called_once_with(doc, 6)
        ref.filter_state_for_player.assert_called_once_with(ref.to_json.return_value, "red")
        self.assertEqual(result["turn"], 3)
        self.assertFalse(result["changed"])
        self.assertEqual(ref.Seat.call_count, 2)
        for call in ref.Seat.return_value.decide.call_args_list:
            self.assertEqual(call.args, (ref.convert_state_field_names.return_value, "red", known))

    def test_active_replay_and_unmasked_rival_fail_before_decision(self):
        for field in ("hand", "devCards", "active"):
            with self.subTest(field=field):
                doc, ref = fixture(), stub()
                if field == "active":
                    doc["status"] = "active"
                else:
                    ref.convert_state_field_names.return_value["players"][1][field] = {"hidden": 1}
                with patch.object(hexbridge, "local", ref, create=True), \
                        patch.object(audit, "post_production"), self.assertRaises(ValueError):
                    list(audit.compare(doc))
                ref.Seat.assert_not_called()


class ArchivedDivergences(unittest.TestCase):
    def check_case(self, game, count, turn, choices):
        path = Path(__file__).resolve().parents[1] / ".local/ladder/live2/replays" / (game + ".json")
        if not path.exists():
            self.skipTest("Optional completed OpenHex replay missing")
        try:
            from evaluations.hexbridge import local  # noqa: F401
        except ModuleNotFoundError as exc:
            if exc.name == "openhex":
                self.skipTest("Optional OpenHex simulator unavailable")
            raise
        # The archived V2 planner iterates hash-ordered collections. Pin the
        # interpreter seed used for ranked trials even when the suite does not.
        code = """
import json, sys
from pathlib import Path
from evaluations.r_ranked_audit import compare
print(json.dumps(list(compare(json.loads(Path(sys.argv[1]).read_text())))))
"""
        env = dict(os.environ, PYTHONHASHSEED="0", PYTHONPATH=os.pathsep.join(sys.path))
        rows = json.loads(subprocess.check_output(
            [sys.executable, "-c", code, str(path)], env=env, text=True, timeout=90))
        self.assertEqual(len(rows), count)
        difference, = [row for row in rows if row["changed"]]
        self.assertEqual(difference, dict(game=game, turn=turn, choices=choices, changed=True))

    def test_year_of_plenty(self):
        self.check_case("d311262fb9cc49f1", 15, 76, [
            dict(type="playYearOfPlenty", resources=["ore", "ore"]),
            dict(type="playYearOfPlenty", resources=["wheat", "ore"])])

    def test_bank_exchange_begins_a_winning_road_sequence(self):
        self.check_case("50d9fb311a5e4e31", 10, 44, [
            dict(type="proposeTrade", offering={"wood": 1}, requesting={"wheat": 1}),
            dict(type="tradeWithBank", offering={"sheep": 3}, requesting={"brick": 1})])
        from evaluations.goal_rproof import finish
        from evaluations.hexbridge import local
        from evaluations.r_convert_audit import route
        from evaluations.r_position import histories, post_production, sample_prefix

        path = Path(__file__).resolve().parents[1] / ".local/ladder/live2/replays/50d9fb311a5e4e31.json"
        doc = json.loads(path.read_text())
        stop = [i for i, e in enumerate(doc["events"]) if e["type"] == "diceRolled"][43] + 2
        observed = doc["events"][stop:stop+5]
        for seed, short in ((22, False), (33, True)):
            prefix = sample_prefix(doc, stop, seed)
            state = post_production(prefix, stop)
            board = local.convert_state_field_names(local.to_json(state))["board"]
            result, actions = route(board, state, histories(prefix, stop)["red"],
                                    audit.Proof, short=short, finder=finish)
            self.assertEqual(result, "won")
            self.assertEqual([tag for tag, _ in actions], ["new"] * 5)
            for (_, move), event in zip(actions, observed, strict=True):
                if event["type"] == "bankTradeExecuted":
                    self.assertEqual(move, dict(type="tradeWithBank", offering=event["offering"],
                                                requesting=event["requesting"]))
                else:
                    self.assertEqual(move["type"], "buildRoad")
                    self.assertCountEqual(move["edge"], event["vertices"])
