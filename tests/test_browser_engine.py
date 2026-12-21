"""Worker-level contracts against the same patched rules used by local practice."""
from pathlib import Path
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from browser import engine


class BrowserEngineTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        saves = patch.object(engine, "SAVES", Path(tmp.name))
        saves.start()
        self.addCleanup(saves.stop)
        code, created = engine.request("POST", "/api/games", {"players": engine.SEATS})
        self.assertEqual(code, 200)
        self.gid = created["game_id"]
        self.url = "/api/games/" + self.gid
        self.file = engine.SAVES / (self.gid + ".json")

    def call(self, method, resource, body=None, expected=200):
        status, payload = engine.request(method, self.url + "/" + resource, body)
        self.assertEqual(status, expected, payload.get("error") if isinstance(payload, dict) else payload)
        return json.loads(json.dumps(payload))

    def test_occupied_intersections_stay_protected_after_resume(self):
        from catanatron.models.board import STATIC_GRAPH
        from catanatron.state import ActionPrompt

        doc = engine.load(self.gid)
        game = engine.restore(doc)
        state = game.state
        red = engine.Color.RED
        # Advance to Red's second setup placement, regardless of seat order.
        while state.current_color() != red or len(state.action_records) < 8:
            game.execute(game.playable_actions[0])
        own = state.buildings_by_color[red]["SETTLEMENT"][0]
        occupied, building = next((n, b) for n, b in state.board.buildings.items() if b[0] != red)

        def check_forbidden():
            doc["head"] = engine.state_to_json(game)
            engine.save(doc)
            before = self.file.read_bytes()
            actions = self.call("GET", "states/latest")["current_playable_actions"]
            for node in (occupied, *STATIC_GRAPH.neighbors(occupied)):
                move = ["RED", "BUILD_SETTLEMENT", node]
                self.assertNotIn(move, actions)
                self.call("POST", "actions", move, 400)
            self.call("POST", "actions", ["RED", "BUILD_CITY", occupied], 400)
            self.assertEqual(self.file.read_bytes(), before)
            return actions

        actions = check_forbidden()
        self.assertTrue(any(a[1] == "BUILD_SETTLEMENT" for a in actions))
        while state.is_initial_build_phase:
            game.execute(game.playable_actions[0])
        state.current_player_index = state.current_turn_index = state.colors.index(red)
        state.current_prompt = ActionPrompt.PLAY_TURN
        key = engine.player_key(state, red)
        state.player_state[key+"_HAS_ROLLED"] = True
        for resource in ("WOOD", "BRICK", "SHEEP", "WHEAT", "ORE"):
            state.player_state[key+"_"+resource+"_IN_HAND"] = 3
        actions = check_forbidden()
        self.assertIn(["RED", "BUILD_CITY", own], actions)
        self.call("POST", "actions", ["RED", "BUILD_CITY", own])
        resumed = engine.restore(engine.load(self.gid))
        self.assertEqual(resumed.state.board.buildings[occupied], building)
        self.assertEqual(resumed.state.board.buildings[own], (red, "CITY"))

    def test_counter_check_keeps_blue_offer_open(self):
        from catanatron.state import ActionPrompt
        from catanatron.models.enums import ActionType as T

        doc = engine.load(self.gid)
        game = engine.restore(doc)
        state = game.state
        blue, red = engine.Color.BLUE, engine.Color.RED
        state.current_player_index = state.current_turn_index = state.colors.index(blue)
        state.is_initial_build_phase = False
        state.current_prompt = ActionPrompt.PLAY_TURN
        state.player_state[engine.player_key(state, blue)+"_HAS_ROLLED"] = True
        state.player_state[engine.player_key(state, blue)+"_WHEAT_IN_HAND"] = 1
        state.player_state[engine.player_key(state, red)+"_WOOD_IN_HAND"] = 2
        original = [0,0,0,1,0, 2,0,0,0,0]
        game.execute(engine.action_from_json(["BLUE","OFFER_TRADE",original]))
        while state.current_color() != red:
            game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
        doc["head"] = engine.state_to_json(game)
        engine.save(doc)
        before = self.file.read_bytes()
        request = dict(state_index=len(state.action_records), terms=[0,0,0,1,0, 1,0,0,0,0])
        for interested in (True, False):
            def choose(bot, current, choices):
                self.assertEqual(bot.color, blue)
                self.assertEqual(current.state.current_color(), blue)
                target = T.CONFIRM_TRADE if interested else T.CANCEL_TRADE
                return next(a for a in choices if a.action_type == target)
            with patch.object(engine.Normal, "decide", choose):
                self.assertEqual(self.call("POST", "counter-check", request), {"interested":interested})
        self.call("POST", "counter-check", dict(request, terms=original), 400)
        self.call("POST", "counter-check", dict(request, terms=[0,0,0,1,0, 3,0,0,0,0]), 400)
        self.assertEqual(self.file.read_bytes(), before)
        resumed = self.call("GET", "states/latest")
        accept = next(a for a in resumed["current_playable_actions"] if a[1]=="ACCEPT_TRADE")
        self.assertEqual(accept[2][:10], original)
        self.call("POST", "actions", accept)
        self.call("POST", "counter-check", request, 409)

    def test_stale_bot_step_and_seat_change_cannot_advance_game(self):
        doc = engine.load(self.gid)
        game = engine.restore(doc)
        while game.state.current_color() == engine.Color.RED:
            game.execute(game.playable_actions[0])
        doc["head"] = engine.state_to_json(game)
        engine.save(doc)
        cursor = dict(state_index=len(game.state.action_records), revision=0)
        self.call("PUT", "controller", dict(cursor, controller="v_17"))
        self.call("PUT", "controller", dict(cursor, revision=1, controller="human"))
        self.assertTrue(self.call("POST", "actions", dict(cursor, action=None), 409)["stale"])
        step = dict(cursor, revision=2, action=None)
        self.assertEqual(self.call("POST", "actions", step)["state_index"], cursor["state_index"] + 1)
        before = self.file.read_bytes()
        self.assertTrue(self.call("POST", "actions", step, 409)["stale"])
        self.assertEqual(before, self.file.read_bytes())

    def test_second_card_survives_knight_play_and_resume(self):
        from catanatron.state import ActionPrompt
        from catanatron.state_functions import player_clean_turn

        doc = engine.load(self.gid)
        game = engine.restore(doc)
        state = game.state
        seat = state.colors.index(engine.Color.RED)
        state.current_player_index = state.current_turn_index = seat
        state.is_initial_build_phase = False
        state.current_prompt = ActionPrompt.PLAY_TURN
        key = f"P{seat}_"
        state.player_state[key+"HAS_ROLLED"] = True
        for resource in ("SHEEP", "WHEAT", "ORE"):
            state.player_state[key+resource+"_IN_HAND"] = 2
        for card in ("KNIGHT", "KNIGHT"):
            state.development_listdeck.remove(card)
        state.development_listdeck.extend(["KNIGHT", "KNIGHT"])
        doc["head"] = engine.state_to_json(game)
        engine.save(doc)
        for count in (1, 2):
            buy = dict(state_index=count - 1, revision=0, action=["RED", "BUY_DEVELOPMENT_CARD", None])
            result = self.call("POST", "actions", buy)
            # A second tab could afford this purchase too. Only a fresh click should spend it.
            self.assertTrue(self.call("POST", "actions", buy, 409)["stale"])
            self.assertEqual(result["player_state"][key+"KNIGHT_IN_HAND"], count)
        def next_turn():
            doc = engine.load(self.gid)
            game = engine.restore(doc)
            player_clean_turn(game.state, engine.Color.RED)
            doc["head"] = engine.state_to_json(game)
            engine.save(doc)
        next_turn()
        result = self.call("POST", "actions", ["RED", "PLAY_KNIGHT_CARD", None])
        move = next(a for a in result["current_playable_actions"] if a[1] == "MOVE_ROBBER")
        self.call("POST", "actions", move)
        resumed = self.call("GET", "states/latest")
        self.assertEqual(resumed["player_state"][key+"KNIGHT_IN_HAND"], 1)
        self.assertEqual(resumed["player_state"][key+"PLAYED_KNIGHT"], 1)
        knight = ["RED", "PLAY_KNIGHT_CARD", None]
        self.assertNotIn(knight, resumed["current_playable_actions"])
        next_turn()
        self.assertIn(knight, self.call("GET", "states/latest")["current_playable_actions"])

    def test_only_steals_involving_red_reveal_resource(self):
        doc = engine.load(self.gid)
        game = engine.restore(doc)
        for thief, victim in [("BLUE","RED"), ("BLUE","WHITE"), ("RED","ORANGE")]:
            game.state.action_records.append(engine.action_record_from_json(
                [[thief, "MOVE_ROBBER", [[0,0,0], victim]], "ORE"]))
        _, data = engine.view(game, doc)
        self.assertEqual([r[1] for r in data["action_records"]], ["ORE", None, "ORE"])

    def test_port_corners_match_bank_trade_access(self):
        view = self.call("GET", "states/latest")
        board = engine.restore(engine.load(self.gid)).state.board
        ports = [e["tile"] for e in view["tiles"] if e["tile"]["type"] == "PORT"]
        self.assertEqual(len(ports), 9)
        corners = set()
        for tile in ports:
            self.assertEqual(len(set(tile["port_nodes"])), 2)
            for node in tile["port_nodes"]:
                self.assertIn(str(node), view["nodes"])
                self.assertIn(node, board.map.port_nodes[tile["resource"]])
                corners.add(node)
        self.assertEqual(len(corners), 18)

    def test_registry_validation_and_isolation(self):
        code, entries = engine.request("GET", "/api/players")
        self.assertEqual(code, 200)
        self.assertEqual([p["key"] for p in entries], ["HUMAN", "NORMAL", "EXPERT"])
        for invalid in ({"players": ["V_17"] * 4}, {"players": engine.SEATS, "discard_limit": True},
                        {"players": engine.SEATS, "map_template": "UNKNOWN"}):
            self.assertEqual(engine.request("POST", "/api/games", invalid)[0], 400)
        self.assertEqual(engine.request("GET", "/api/games/../controller")[0], 404)
        self.assertEqual(len(list(engine.SAVES.iterdir())), 1)
        self.call("GET", "states/-1", expected=400)
        self.call("GET", "states/1", expected=404)
        self.call("GET", "states/latest?as=RED&as=WHITE", expected=403)
        self.call("GET", "states/0?as=BLUE", expected=403)
        self.call("POST", "actions?as=ORANGE", expected=403)

    def test_handback_stale_cursors_and_player_action(self):
        pending = dict(revision=0, state_index=0)
        self.call("POST", "controller/step", pending, 409)
        self.call("PUT", "controller", dict(pending, revision=False, controller="v_17"), 400)
        self.call("PUT", "controller", dict(pending, controller="v_17"))
        self.call("PUT", "controller", dict(pending, controller="human"), 409)
        self.call("POST", "actions", {}, 409)
        pending["revision"] = 1
        view = self.call("GET", "states/latest")
        self.assertEqual(view["current_playable_actions"], [])
        step = self.call("POST", "controller/step", pending)
        self.assertEqual(step["state_index"], 1)
        self.call("POST", "controller/step", pending, 409)
        pending["state_index"] = 1
        self.call("PUT", "controller", dict(pending, controller="human"))
        self.call("POST", "controller/step", pending, 409)
        view = self.call("GET", "states/latest")
        while view["current_color"] != "RED":
            self.assertEqual(view["current_playable_actions"], [])
            view = self.call("POST", "actions")
        self.call("POST", "actions", {}, 409)
        self.call("POST", "actions", ["BLUE", "ROLL", None], 409)
        self.call("POST", "actions", ["RED", "BAD", None], 400)
        move = view["current_playable_actions"][0]
        updated = self.call("POST", "actions", move)
        self.assertEqual(updated["state_index"], view["state_index"] + 1)
        self.assertEqual(updated["seat_control"]["revision"], 2)
        self.assertEqual(self.call("GET", "states/latest?as=RED"), updated)

    def test_only_delegated_red_actions_mark_assistance(self):
        cursor = self.call("PUT", "controller", dict(controller="v_17", revision=0, state_index=0))
        while cursor["current_color"] != "RED":
            self.assertEqual(cursor["assisted"], "no")
            cursor = self.call("POST", "controller/step", dict(revision=1, state_index=cursor["state_index"]))
        self.assertEqual(cursor["assisted"], "no")
        cursor = self.call("POST", "controller/step", dict(revision=1, state_index=cursor["state_index"]))
        self.assertEqual(cursor["assisted"], "yes")
        self.call("PUT", "controller", dict(controller="human", revision=1, state_index=cursor["state_index"]))
        self.assertEqual(self.call("GET", "states/latest")["seat_control"]["assisted"], "yes")

    def test_legacy_save_has_unknown_assistance(self):
        doc = json.loads(self.file.read_text())
        del doc["assisted"]
        self.file.write_text(json.dumps(doc))
        self.assertEqual(self.call("GET", "controller")["assisted"], "unknown")

    def test_notes_and_review_are_independent_of_live_cursor(self):
        self.call("PUT", "bookmarks/1", expected=404)
        self.call("PUT", "controller", dict(controller="v_17", revision=0, state_index=0))
        for i in range(3):
            self.call("POST", "controller/step", dict(revision=1, state_index=i))
        self.call("PUT", "bookmarks/2/note", {"note": "missing"}, 404)
        self.call("PUT", "bookmarks/2", expected=204)
        self.call("PUT", "bookmarks/2/note", {"note": 0}, 400)
        self.call("PUT", "bookmarks/2/note", {"note": "private, ✓"}, 204)
        self.call("PUT", "bookmarks/1", expected=204)
        self.call("PUT", "bookmarks/2", expected=204)
        self.assertEqual(self.call("GET", "bookmarks"), [1, 2])
        self.assertEqual(self.call("GET", "bookmarks?include=notes"),
                         [{"move": 1, "note": ""}, {"move": 2, "note": "private, ✓"}])
        before = self.file.read_bytes()
        prior = self.call("GET", "states/2")
        self.assertEqual(prior["state_index"], 2)
        self.assertNotIn("seat_control", prior)
        self.assertNotIn("winner_points", prior)
        self.assertNotIn("final_points", prior)
        self.assertEqual(prior["current_playable_actions"], [])
        self.assertNotIn("private", json.dumps(prior))
        self.assertEqual(self.call("GET", "controller")["state_index"], 3)
        self.assertEqual(self.file.read_bytes(), before)

    def test_review_requires_finished_game(self):
        self.call("GET", "analysis", expected=409)
        self.call("GET", "analysis/1", expected=409)

    def test_complete_game_history_and_hidden_information(self):
        self.call("PUT", "controller", dict(controller="v_17", revision=0, state_index=0))
        for i in range(2000):
            cursor = self.call("POST", "controller/step", dict(revision=1, state_index=i))
            if cursor["finished"]:
                break
        self.assertTrue(cursor["finished"])
        self.call("POST", "controller/step", dict(revision=1, state_index=i + 1), 409)
        latest = self.call("GET", "states/latest")
        historical = self.call("GET", "states/" + str(i + 1))
        self.assertIsNotNone(latest["winning_color"])
        self.assertGreaterEqual(latest["winner_points"], 10)
        self.assertEqual(set(latest["final_points"]), set(latest["colors"]))
        self.assertEqual(latest["final_points"][latest["winning_color"]], latest["winner_points"])
        self.assertEqual(latest["final_points"], historical["final_points"])
        self.assertEqual(latest["winner_points"], historical["winner_points"])
        self.assertEqual(latest["action_records"], historical["action_records"])
        self.assertEqual(latest["player_state"], historical["player_state"])
        rolls = {str(i): result for i, (action, result) in enumerate(latest["action_records"], 1)
                 if action[1] == "ROLL"}
        payouts = latest["roll_payouts"]
        before = self.file.read_bytes()
        review = self.call("GET", "analysis")
        self.call("GET", "analysis/0", expected=400)
        self.call("GET", "analysis/2", expected=404)  # opening road
        move = review["decisions"][0]["move"]
        result = self.call("GET", f"analysis/{move}")
        self.assertEqual(len(result["pairs"]), 8)
        for pair in result["pairs"]:
            self.assertEqual(len(pair), 2)
            for line in pair:
                self.assertEqual(set(line), {"points", "cards", "rolls"})
                self.assertLessEqual(line["rolls"], 8)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(review["actual"], [sum(p.get("RED", [0]*5)[j] for p in payouts.values()) for j in range(5)])
        self.assertGreater(sum(review["expected"]), 0)
        self.assertEqual(len([d for d in review["decisions"] if not d["turn"]]), 2)
        for d in review["decisions"]:
            self.assertEqual(latest["action_records"][d["move"]-1][0][0], "RED")
            if d["kind"] == "site":
                self.assertGreaterEqual(d["best"]["pips"], d["chosen"]["pips"])
        self.assertEqual(set(payouts), set(rolls))
        self.assertTrue(any(payouts.values()))
        self.assertEqual(payouts, historical["roll_payouts"])
        for move, dice in rolls.items():
            if sum(dice) == 7:
                self.assertEqual(payouts[move], {})
        first = next(iter(rolls))
        self.assertEqual(self.call("GET", "states/" + first)["roll_payouts"], {first: payouts[first]})
        legacy = json.loads(self.file.read_text())
        del legacy["payouts"]
        self.file.write_text(json.dumps(legacy))
        self.assertEqual(self.call("GET", "states/latest")["roll_payouts"], payouts)
        self.assertEqual(latest["winning_color"], historical["winning_color"])
        for view in (latest, historical):
            self.assertNotIn("random_state", view)
            self.assertNotIn("seed", view["game"])
            self.assertEqual(list(view["development_listdeck"]), ["UNKNOWN"])
            for index, color in enumerate(view["colors"]):
                for field in ("WOOD_IN_HAND", "VICTORY_POINT_IN_HAND", "ACTUAL_VICTORY_POINTS"):
                    self.assertEqual(f"P{index}_{field}" in view["player_state"], color == "RED")
            for (color, kind, value), outcome in view["action_records"]:
                if color != "RED" and kind in ("DISCARD_RESOURCE", "BUY_DEVELOPMENT_CARD"):
                    self.assertIsNone(value)
                    self.assertIsNone(outcome)
        saved = json.loads(self.file.read_text())
        self.assertFalse(saved["base"]["action_records"])
        self.assertEqual(len(saved["head"]["action_records"]), i + 1)


if __name__ == "__main__":
    unittest.main()
