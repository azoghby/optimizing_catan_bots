from collections import Counter
import json
from unittest import TestCase, skipUnless
from unittest.mock import patch

from evaluations.r_bridge import EXAMPLE
from evaluations.r_ceiling import bound, can_take, limits
from tests.test_rguard import race


class CeilingTest(TestCase):
    def test_piece_limit_and_current_holder(self):
        game, holder, rival = race()
        board = game.state.board
        self.assertTrue(can_take(board, holder, 0))
        self.assertFalse(can_take(board, rival, 0))
        self.assertTrue(can_take(board, rival, 1))
        with self.assertRaises(ValueError):
            can_take(board, rival, 3)

    def test_decline_to_prove_if_room_for_more_roads(self):
        game, hero, _ = race()
        self.assertIsNone(bound(game.state.board, hero, 0, 0, Counter(), None))

    def test_army_tie_does_not_change_owner(self):
        game, _, hero = race()
        board = game.state.board
        with patch.object(board, "roads", {(2*i, 2*i+1): hero for i in range(30)}), \
             patch("evaluations.r_ceiling.distance_to_site", return_value=None), \
             patch("evaluations.r_ceiling.can_take", return_value=False):
            rival = game.state.board.road_color
            played = Counter({rival: 4, hero: 3})
            self.assertFalse(bound(board, hero, 0, 1, played, rival)["army"])
            self.assertTrue(bound(board, hero, 0, 2, played, rival)["army"])
            self.assertTrue(bound(board, hero, 0, 1, played, hero)["army"])

    @skipUnless(EXAMPLE.exists(), "Optional completed public replay missing")
    def test_only_after_last_sites_are_closed(self):
        rows = [r for r in limits(json.loads(EXAMPLE.read_text()))
                if r["name"] == "CatanOfflineExpert"]
        self.assertIsNone(next(r for r in rows if r["roll"] == 83)["ceiling"])
        stalled = [(r["roll"], r["ceiling"]["maximum"]) for r in rows if r["ceiling"]]
        self.assertEqual(stalled, [(87, 9), (91, 9), (95, 9), (99, 9)])
