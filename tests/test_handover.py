from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import unittest

from catanatron import Game
from catanatron.registry import REGISTRY
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import action_to_json, state_to_json
from catanatron.state_functions import player_key
from catanatron.web.models import get_game_state, upsert_game_state
from practice.turn import for_practice
from server import create_practice_app
from .test_trades import opening, set_hand, set_public_points


class HandoverTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config = {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{directory.name}/game.sqlite",
                       "TESTING": True}
        self.restart()

    def restart(self):
        self.app = create_practice_app(self.config)
        self.client = self.app.test_client()

    def save(self, position):
        game = for_practice(position, 73)
        self.game_id = game.id
        self.url = "/api/games/" + game.id
        self.control = self.url + "/controller"
        with self.app.app_context():
            upsert_game_state(game)
        return self.client.get(self.control).json

    def load(self):
        with self.app.app_context():
            return get_game_state(self.game_id)

    @staticmethod
    def cursor(status):
        return {k: status[k] for k in ("revision", "state_index")}

    def switch(self, status, target):
        result = self.client.put(self.control, json=dict(self.cursor(status), controller=target))
        self.assertEqual(result.status_code, 200)
        return result.json

    def step(self, status):
        result = self.client.post(self.control + "/step", json=self.cursor(status))
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["state_index"], status["state_index"] + 1)
        return result.json

    def test_saves_cursor_and_private_view_across_restart(self):
        status = self.save(opening())
        before = state_to_json(self.load())
        pending = self.switch(status, "v_17")
        self.restart()
        self.assertEqual(pending, self.client.get(self.control).json)
        self.assertEqual(state_to_json(self.load()), before)
        self.assertEqual(self.client.get(self.url + "/states/latest?as=BLUE").status_code, 403)
        view = self.client.get(self.url + "/states/latest").json
        self.assertEqual(view["seat_control"], pending)
        self.assertNotIn("RED", view["bot_colors"])
        self.assertNotIn("random_state", view)
        self.assertEqual(view["development_listdeck"], {"UNKNOWN": len(before["development_listdeck"])})
        self.assertEqual(view["current_playable_actions"], [])
        for i, color in enumerate(view["colors"]):
            self.assertEqual(f"P{i}_WOOD_IN_HAND" in view["player_state"], color == "RED")
        self.assertEqual(self.client.post(self.url + "/actions", json={}).status_code, 409)
        reclaimed = self.switch(pending, "human")
        self.assertEqual(state_to_json(self.load()), before)
        self.assertEqual(self.client.post(self.url + "/actions", json={}).status_code, 409)
        move = action_to_json(self.load().playable_actions[0])
        view = self.client.post(self.url + "/actions", json=move).json
        self.assertEqual(view["seat_control"]["revision"], reclaimed["revision"])
        self.assertEqual(view["state_index"], status["state_index"] + 1)

    def test_concurrent_steps_only_commit_once_and_reclaim_invalidates_old_tick(self):
        status = self.switch(self.save(opening()), "v_17")
        def submit(_):
            return self.app.test_client().post(self.control + "/step", json=self.cursor(status)).status_code
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(submit, range(2))), [200, 409])
        advanced = self.client.get(self.control).json
        self.assertEqual(advanced["state_index"], status["state_index"] + 1)
        self.switch(self.switch(advanced, "human"), "v_17")
        self.assertEqual(self.client.post(self.control + "/step", json=self.cursor(advanced)).status_code, 409)

    def test_trade_acceptance_does_not_transfer_before_confirmation(self):
        game = opening()
        seller, buyer = game.state.colors[:2]
        set_hand(game, seller, (0, 0, 0, 1, 0))
        set_hand(game, buyer, (0, 0, 3, 0, 0))
        game.execute(Action(seller, T.OFFER_TRADE, (0,0,0,1,0, 0,0,1,0,0)))
        status = self.save(game)
        before = self.load().state.player_state
        advanced = self.step(self.switch(status, "v_17"))
        self.switch(advanced, "human")
        actual = self.load().state
        self.assertEqual(actual.action_records[-1].action.action_type, T.ACCEPT_TRADE)
        self.assertTrue(actual.is_resolving_trade)
        self.assertEqual(actual.player_state, before)

    def test_mid_card_reclaim_keeps_prompts(self):
        for card, play, next_kind in (("KNIGHT", T.PLAY_KNIGHT_CARD, T.MOVE_ROBBER),
                                      ("ROAD_BUILDING", T.PLAY_ROAD_BUILDING, T.BUILD_ROAD)):
            with self.subTest(card=card):
                game = opening()
                state = game.state
                key = player_key(state, state.current_color())
                state.development_listdeck.remove(card)
                state.player_state[f"{key}_{card}_IN_HAND"] = 1
                state.player_state[f"{key}_{card}_OWNED_AT_START"] = True
                game.playable_actions = generate_playable_actions(state)
                game.execute(next(a for a in game.playable_actions if a.action_type == play))
                status = self.save(game)
                pending = self.switch(status, "v_17")
                self.assertEqual(self.load().playable_actions[0].action_type, next_kind)
                self.switch(self.step(pending), "human")
                result = self.load()
                self.assertEqual(result.state.action_records[-1].action.action_type, next_kind)
                if card == "ROAD_BUILDING":
                    self.assertEqual(result.state.free_roads_available, 1)
                    self.assertEqual(result.playable_actions[0].action_type, T.BUILD_ROAD)
                else:
                    self.assertFalse(result.state.is_moving_knight)

    def test_fails_closed_on_wrong_owner_finished_or_invalid_request(self):
        for players in (["HUMAN", "HUMAN"], ["v_17", "v_17"]):
            uid = self.client.post("/api/games", json={"players": players}).json["game_id"]
            self.assertEqual(self.client.get(f"/api/games/{uid}/controller").status_code, 409)
        game = opening()
        set_public_points(game, game.state.current_color(), 10)
        status = self.save(game)
        body = dict(self.cursor(status), controller="v_17")
        self.assertEqual(self.client.put(self.control, json=body).status_code, 409)
        self.assertEqual(self.client.put(self.control, json=dict(body, revision=False)).status_code, 400)
        self.assertEqual(self.client.put(self.control, json=body,
                                         headers={"Origin": "https://example.org"}).status_code, 403)

    def test_original_bot_steps_and_finish_persist_for_nonred_human(self):
        players = REGISTRY.build_all(["v_17", "HUMAN", "v_17", "v_17"])
        game = Game(players, seed=505, vps_to_win=3)
        with self.app.app_context():
            upsert_game_state(game)
        self.url = "/api/games/" + game.id
        self.control = self.url + "/controller"
        status = self.switch(self.client.get(self.control).json, "v_17")
        self.assertEqual(status["seat"], "BLUE")
        colors = set()
        for _ in range(300):
            colors.add(status["current_color"])
            status = self.step(status)
            if status["finished"]:
                break
        self.assertTrue(status["finished"])
        self.assertEqual(len(colors), 4)
        self.restart()
        self.assertEqual(status, self.client.get(self.control).json)
        self.assertEqual(self.client.post(self.control + "/step", json=self.cursor(status)).status_code, 409)

    def test_single_human_privacy_applies_before_first_switch(self):
        self.save(opening())
        view = self.client.get(self.url + "/states/latest").json
        self.assertEqual(view["seat_control"]["revision"], 0)
        self.assertEqual(set(view["development_listdeck"]), {"UNKNOWN"})
        for i, color in enumerate(view["colors"]):
            self.assertEqual(f"P{i}_WOOD_IN_HAND" in view["player_state"], color == "RED")
        self.assertEqual(self.client.get(self.url + "/states/latest?as=BLUE").status_code, 403)
