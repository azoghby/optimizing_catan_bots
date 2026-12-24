"""Exercise the road shield with observed and synthetic public positions."""

import json
from pathlib import Path
import unittest

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T

from evaluations.goal_rguard import Candidate as Guard, capture_in_two
from evaluations.goal_rshield import Candidate, Sites, reserve
from evaluations.r_position import histories, post_production
from tests.test_rfinish import give
from tests.test_rguard import race
from tests.test_trades import set_hand, set_public_points

REPLAY = Path(__file__).resolve().parents[1] / ".local/ladder/live2/replays/7f327bb4b00c4b2d.json"


class ReserveDecisions(unittest.TestCase):
    def test_army_with_five_visible_and_three_hidden_is_credible(self):
        g, h, r = race()
        set_public_points(g, r, 5)
        give(g, r, "KNIGHT")
        give(g, r, "MONOPOLY")
        give(g, r, "VICTORY_POINT")
        give(g, h, "YEAR_OF_PLENTY")
        set_hand(g, h, (0, 0, 3, 2, 3))
        choice = Action(h, T.BUY_DEVELOPMENT_CARD, None)
        for kind in (T.BUILD_CITY, T.PLAY_YEAR_OF_PLENTY, T.BUILD_ROAD):
            a = reserve(g, h, g.playable_actions, choice)
            self.assertEqual(a.action_type, kind)
            g.execute(a)
        self.assertEqual(g.state.board.road_lengths[h], 6)
        self.assertEqual(capture_in_two(g.state.board, r), 2)

    def test_do_not_spend_an_existing_settlement_on_a_road(self):
        g, h, _ = race()
        set_hand(g, h, (1, 1, 1, 1, 0))
        self.assertIsNone(reserve(g, h, g.playable_actions, Action(h, T.END_TURN, None)))

    def test_own_army_claim_has_priority(self):
        g, h, _ = race()
        give(g, h, "KNIGHT")
        g.state.player_state[sf.player_key(g.state, h) + "_PLAYED_KNIGHT"] = 3
        self.assertIsNone(reserve(g, h, g.playable_actions, Action(h, T.END_TURN, None)))

    def test_no_plenty_for_a_sixteenth_road(self):
        g, h, _ = race()
        give(g, h, "YEAR_OF_PLENTY")
        g.state.player_state[sf.player_key(g.state, h) + "_ROADS_AVAILABLE"] = 0
        set_hand(g, h, (0, 0, 3, 2, 3))
        self.assertIsNone(reserve(g, h, g.playable_actions, Action(h, T.END_TURN, None)))

    def test_known_finish_is_untouched(self):
        g, h, _ = race()
        set_public_points(g, h, 9)
        set_hand(g, h, (1, 1, 0, 2, 3))
        self.assertIsNone(reserve(g, h, g.playable_actions, Action(h, T.END_TURN, None)))

    @unittest.skipUnless(REPLAY.exists(), "Local completed replay is optional")
    def test_official_engine_replays_the_defense(self):
        try:
            from evaluations.hexbridge import local as ref
        except ModuleNotFoundError as exc:
            if exc.name == "openhex":
                self.skipTest("Optional local OpenHex reference engine missing")
            raise
        doc = json.loads(REPLAY.read_text())
        state = post_production(doc, 1048)
        me = state.current_player
        self.assertEqual((me.value, state.turn_number), ("blue", 55))
        self.assertEqual(state.compute_vp(me), 7)
        hist = histories(doc, 1048)[me.value]
        engine = ref.OpenHexEngine()
        for policy, expected in ((Sites, "buyDevCard"), (Guard, "buyDevCard"),
                                 (Candidate, "buildCity"), (Candidate, "playYearOfPlenty"),
                                 (Candidate, "buildRoad")):
            raw = ref.to_json(state)
            view = ref.convert_state_field_names(ref.filter_state_for_player(raw, me.value))
            seat = ref.Seat(view["board"], "expert")
            seat.policy = policy
            for player in view["players"]:
                if player["color"] != me.value:
                    self.assertFalse(player["hand"] or player["devCards"])
            move = seat.decide(view, me.value, hist)
            self.assertEqual(move["type"], expected)
            if policy is not Candidate:
                continue
            action = ref._action_from_json(dict(ref.normalize_action_fields(move), player=me.value))
            result = engine.execute_action(state, action)
            self.assertTrue(result.success, result.error)
            state = result.state
            for event in result.events:
                hist.append(ref.convert_event_field_names(ref.filter_event_for_player(ref.to_json(event), me.value)))
        self.assertEqual(state.get_player(me).longest_road_length, 6)
        self.assertEqual(state.compute_vp(me), 8)
