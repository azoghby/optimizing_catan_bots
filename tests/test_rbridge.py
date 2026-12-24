"""Regression checks for continuing a road past its first capture."""
import json
from unittest import TestCase, skipUnless
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import state_to_json
from catanatron.state_functions import player_key

from evaluations.goal_rbridge import Candidate, Sites, next_road
from evaluations.r_bridge import EXAMPLE, award_windows, trace
from tests.test_rguard import race
from tests.test_trades import set_hand, set_public_points


class BridgeTest(TestCase):
    def test_defend_even_if_nearest_rival_does_not_hold_army(self):
        game, hero, rival = race()
        s = game.state
        s.player_state[player_key(s, rival) + "_HAS_ARMY"] = False
        before = state_to_json(game)
        with patch.object(Sites, "decide", return_value=Action(hero, T.END_TURN, None)):
            choice = Candidate(hero).decide(game, game.playable_actions)
        self.assertEqual(state_to_json(game), before)
        self.assertIn(choice, game.playable_actions)
        self.assertEqual(choice.action_type, T.BUILD_ROAD)
        game.execute(choice)
        self.assertEqual(s.board.road_lengths[hero], 6)

    def test_never_authorize_a_sixteenth_piece(self):
        game, hero, _ = race()
        game.state.player_state[player_key(game.state, hero) + "_ROADS_AVAILABLE"] = 0
        self.assertIsNone(next_road(game.state, hero, game.playable_actions,
                                    Action(hero, T.END_TURN, None)))

    def test_preserve_one_point_finish_and_actual_purchase(self):
        game, hero, _ = race()
        set_hand(game, hero, (1, 1, 0, 2, 3))
        self.assertIsNone(next_road(game.state, hero, game.playable_actions,
                                    Action(hero, T.END_TURN, None)))
        self.assertIsNone(next_road(game.state, hero, game.playable_actions,
                                    Action(hero, T.BUILD_CITY, 2)))
        set_public_points(game, hero, 9)
        set_hand(game, hero, (1, 1, 0, 0, 0))
        self.assertIsNone(next_road(game.state, hero, game.playable_actions,
                                    Action(hero, T.END_TURN, None)))

    @skipUnless(EXAMPLE.exists(), "Optional completed public replay missing")
    def test_filtered_official_sequence(self):
        try:
            import openhex  # noqa: F401
        except ImportError:
            self.skipTest("Local OpenHex engine not installed")
        replay = json.loads(EXAMPLE.read_text())
        sites = list(trace(replay, Sites))
        trial = list(trace(replay, Candidate))
        self.assertEqual(sites[-1][1:], (12, 8))
        self.assertEqual(trial[:2], sites[:2])
        self.assertEqual(trial[-2][0], dict(type="tradeWithBank", offering={"brick": 3},
                                            requesting={"wood": 1}))
        self.assertEqual(trial[-1][1:], (13, 8))

    @skipUnless(EXAMPLE.exists(), "Optional completed public replay missing")
    def test_last_capture_had_funds_and_no_extension(self):
        rows = award_windows(json.loads(EXAMPLE.read_text()))
        claims = [r for r in rows if r["name"] == "CatanOfflineExpert"]
        self.assertEqual([r["roll"] for r in claims], [39, 55, 79])
        self.assertEqual([r["lost"] for r in claims], [False, False, True])
        self.assertTrue(claims[-1]["funded"])
        self.assertFalse(claims[-1]["extension"])
