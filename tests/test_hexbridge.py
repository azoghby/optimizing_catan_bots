"""OpenHex protocol checks. No registration, network or credentials needed."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from evaluations.hexbridge.agent import eligible
from evaluations.hexbridge.ladder import match, register
from evaluations.hexbridge.position import Geometry, terms
from evaluations.hexbridge.replay import summarize


class Protocol(unittest.TestCase):
    def test_replay_counts_only_settled_trades(self):
        game = {
            "gameId": "test", "status": "completed",
            "players": [{"name": c, "color": c, "botId": c} for c in ("red", "blue")],
            "events": [
                {"type": "resourcesProduced", "production": {"blue": {"ore": 2}}},
                {"type": "tradeProposed", "player": "blue", "tradeId": 1},
                {"type": "tradeAccepted", "player": "red", "tradeId": 1},
                {"type": "tradeProposed", "player": "red", "counterTo": 1, "tradeId": 2},
                {"type": "tradeExecuted", "player": "red", "partner": "blue",
                 "offering": {"wheat": 1}, "requesting": {"ore": 2}, "tradeId": 2},
            ],
        }
        red, blue = summarize(game)["players"]
        self.assertEqual(blue["production_total"], 2)
        self.assertEqual(red["production_total"], 0)
        self.assertEqual(red["trade_net"], {"wheat": -1, "ore": 2})
        self.assertEqual(blue["trade_net"], {"wheat": 1, "ore": -2})
        self.assertEqual((red["counter_deals"], blue["partner_deals"]), (1, 1))
        self.assertEqual((red["deals"], blue["deals"], blue["direct_deals"]), (1, 1, 0))

    def test_concurrent_responses_project_one_reply_and_all_transfers(self):
        from types import SimpleNamespace
        from evaluations.v18_trades import offer_features

        s = SimpleNamespace(action_records=[])
        offer = dict(type="tradeProposed", player="orange", tradeId=11,
                     offering={"wheat": 1}, requesting={"sheep": 1, "ore": 1})
        counter = dict(offer, player="white", tradeId=12, counterTo=11,
                       offering={"sheep": 1}, requesting={"ore": 1})
        Geometry.history(None, s, [
            offer, counter,
            dict(type="tradeRejected", player="white", tradeId=11),
            dict(offer, tradeId=13),
            dict(type="tradeCancelled", player="orange", tradeId=11),
            dict(type="tradeAccepted", player="blue", tradeId=13),
            dict(counter, type="tradeExecuted", partner="orange"),
        ])
        moves = [(r.action.color.name, r.action.action_type.name, r.action.value)
                 for r in s.action_records]
        self.assertEqual([m[1] for m in moves], [
            "OFFER_TRADE", "COUNTER_TRADE", "OFFER_TRADE", "ACCEPT_TRADE", "CONFIRM_TRADE"
        ])
        self.assertEqual(len(offer_features(moves, "ORANGE", terms(offer), ["WHITE"])), 1)

    def test_offturn_filter(self):
        d = {
            "currentPlayer": "red",
            "trades": [
                {
                    "tradeId": 1,
                    "counterTo": None,
                    "proposer": "red",
                    "accepting": ["blue"],
                    "rejected": ["white"],
                }
            ],
        }
        self.assertTrue(eligible(d, "orange"))
        self.assertFalse(eligible(d, "blue"))
        d["trades"].append({"tradeId": 2, "counterTo": 1, "proposer": "orange"})
        self.assertFalse(eligible(d, "orange"))
        d["pendingAction"] = {"type": "discardResources", "players": {"blue": 3}}
        self.assertTrue(eligible(d, "blue"))
        self.assertFalse(eligible(d, "red"))

    def test_terms(self):
        self.assertEqual(
            terms({"offering": {"wood": 2}, "requesting": {"wheat": 1}}),
            (2, 0, 0, 0, 0, 0, 0, 0, 1, 0),
        )

    @patch("evaluations.hexbridge.ladder.API")
    def test_key_is_private_and_never_overwritten(self, api):
        with TemporaryDirectory() as folder, patch("builtins.print"):
            key = Path(folder) / "expert.key"
            api.return_value.return_value = {"api_key": "fake", "bot": {}}
            register(key, "testbot")
            self.assertEqual(key.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                register(key, "other")
            self.assertEqual(api.return_value.call_count, 1)

    @patch("evaluations.hexbridge.ladder.time.sleep")
    @patch("evaluations.hexbridge.ladder.Seat")
    def test_reconnect_and_uncertain_post(self, seat, sleep):
        # The server applied our move but the response was lost. Refresh first.
        d = {"board": {}, "currentPlayer": "blue", "trades": [], "turnNumber": 50}
        active = {"game": {"status": "active"}, "state": d, "your_color": "blue"}
        done = dict(
            active,
            game={"status": "completed", "winner": {"color": "blue"}, "players": []},
        )
        api = Mock(
            side_effect=[
                active,
                {"board": {}},
                {"events": [{"event": {}, "seq": 0}]},
                TimeoutError(),
                done,
            ]
        )
        seat.return_value.decide.return_value = {"type": "endTurn"}
        self.assertEqual(match(api, "test", "normal")["winner"], "blue")
        self.assertEqual(
            [c.args[0].split("/")[-1] for c in api.call_args_list],
            ["state", "board", "events?after=-1", "actions", "state"],
        )


class Reference(unittest.TestCase):
    def test_hidden_cards_and_geometry(self):
        try:
            from evaluations.hexbridge import local as ref
        except ModuleNotFoundError as exc:
            if exc.name == "openhex":
                self.skipTest("Optional OpenHex reference engine unavailable")
            raise
        from catanatron.models.board import get_edges

        from evaluations.hexbridge.position import Geometry

        state = ref.GameState.new_game(
            ref.GameConfig(),
            ref.generate_standard_board(123),
            list(reversed(list(ref.PlayerColor))),
        )
        raw = ref.to_json(state)
        hero = raw["turnOrder"][0]
        view = ref.convert_state_field_names(ref.filter_state_for_player(raw, hero))
        geo = Geometry(view["board"])
        self.assertEqual(len(geo.nodes), 54)
        self.assertEqual(len(get_edges(geo.map.land_nodes)), 72)
        self.assertEqual(sum(map(len, geo.map.port_nodes.values())), 18)
        for p in view["players"]:
            if p["color"] != hero:
                p["hand"] = {"wood": 18}
                p["devCards"] = {"victoryPoint": 5}
        projected = geo.project(view, hero, [])
        self.assertEqual(projected.state.current_color().name.lower(), hero)
        self.assertFalse(
            any(
                v
                for k, v in projected.state.player_state.items()
                if k.endswith("_IN_HAND")
            )
        )

    def test_four_player_game(self):
        try:
            from evaluations.hexbridge.local import run
        except ModuleNotFoundError as exc:
            if exc.name == "openhex":
                self.skipTest("Optional OpenHex reference engine unavailable")
            raise
        row = run(8001, "normal", 0)
        self.assertEqual(row["counts"]["placeInitialSettlement"], 8)
        self.assertGreater(row["counts"]["confirmTrade"], 0)
        self.assertGreater(row["counts"]["stealFromPlayer"], 0)
        self.assertIn(row["winner"], ("red", "blue", "white", "orange"))
