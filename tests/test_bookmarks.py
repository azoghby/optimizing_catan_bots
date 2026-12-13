import contextlib
from io import StringIO
import tempfile
import unittest
from unittest.mock import patch

from catanatron.web.models import get_game_state
from catanatron.serialization import action_to_json
from practice import review
from server import create_practice_app


class BookmarkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = create_practice_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///" + self.temp.name + "/game.sqlite"})
        self.client = self.app.test_client()
        self.game_id = self.client.post("/api/games", json={"players": ["V_12"]*4, "vps_to_win": 3}).json["game_id"]
        self.url = "/api/games/" + self.game_id
        self.bookmarks = self.url + "/bookmarks"

    def test_note_persists_and_is_listed_by_review(self):
        self.client.post(self.url + "/actions", json={})
        self.client.put(self.bookmarks + "/1")
        endpoint = self.bookmarks + "/1/note"
        note = "Why brick?\nI would save for a city."
        self.assertEqual(self.client.put(endpoint, json={"note": note}).status_code, 204)
        self.client.put(self.bookmarks + "/1")
        self.assertEqual(self.client.get(self.bookmarks + "?include=notes").json, [{"move": 1, "note": note}])
        with patch.object(review, "app", self.app), patch("sys.argv", ["review"]), contextlib.redirect_stdout(StringIO()) as out:
            review.main()
        self.assertIn(note, out.getvalue())
        self.assertEqual(self.client.put(endpoint, json={"note": ""}).status_code, 204)
        self.assertEqual(self.client.get(self.bookmarks + "?include=notes").json[0]["note"], "")

    def test_bookmark_and_replay_without_mutating_saved_game(self):
        self.assertEqual(self.client.put(self.bookmarks + "/1").status_code, 404)
        self.client.post(self.url + "/actions", json={})
        for _ in range(2):
            self.assertEqual(self.client.put(self.bookmarks + "/1").status_code, 204)
        self.assertEqual(self.client.get(self.bookmarks).json, [1])
        self.assertEqual(self.client.get(self.url + "/states/0?as=RED").json["state_index"], 0)
        self.assertEqual(self.client.get(self.url + "/states/latest?as=RED").json["state_index"], 1)
        with self.app.app_context(), patch.object(review, "app", self.app):
            with patch("sys.argv", ["review", self.game_id, "1"]), contextlib.redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit):
                    review.main()
            from catanatron.web.models import upsert_game_state
            game = get_game_state(self.game_id)
            self.assertIsNotNone(game.play())
            upsert_game_state(game)
            move = game.state.action_records[0].action
            position = get_game_state(self.game_id, 0)
            other = next(a for a in position.playable_actions if a != move)
            import json
            before = self.client.get(self.url + "/states/latest?as=RED").json
            with patch("sys.argv", ["review", self.game_id, "1", "--alternative",
                                    json.dumps(action_to_json(other)), "--samples", "2"]), contextlib.redirect_stdout(StringIO()) as output:
                review.main()
            self.assertIn("2 matched continuations", output.getvalue())
            self.assertEqual(self.client.put(self.bookmarks + "/2").status_code, 204)
            with patch("sys.argv", ["review", self.game_id, "2", "--decision-move", "1",
                                    "--alternative", "working", "--samples", "1"]), contextlib.redirect_stdout(StringIO()) as output:
                review.main()
            self.assertIn("Working bot at move 1", output.getvalue())
            self.assertEqual(before, self.client.get(self.url + "/states/latest?as=RED").json)
