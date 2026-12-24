"""Fresh actors must find the paid or free route from each successive prompt."""

from unittest import TestCase

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json

from evaluations.goal_rproof import Candidate, finish
from tests.test_rfinish import EMPTY, give
from tests.test_trades import set_hand
from tests.test_v2win import road_position


class SplitSearch(TestCase):
    def test_free_route_preserves_game_and_uses_exactly_one_development(self):
        g, h, _ = road_position(extra=0)
        set_hand(g, h, (2, 2, 0, 0, 0))
        for card in ("ROAD_BUILDING", "YEAR_OF_PLENTY", "MONOPOLY"):
            give(g, h, card)
        for kind in [T.PLAY_ROAD_BUILDING] + [T.BUILD_ROAD] * 4:
            before, rng = state_to_json(g), g.random.getstate()
            move = Candidate(h).decide(g, g.playable_actions)
            self.assertEqual(before, state_to_json(g))
            self.assertEqual(rng, g.random.getstate())
            self.assertEqual(move.action_type, kind)
            self.assertIn(move, g.playable_actions)
            g.execute(move)
        self.assertEqual(g.winning_color(), h)

    def test_road_card_before_roll_never_relies_on_paid_roads(self):
        for extra in (1, 2):
            g, h, _ = road_position(extra=extra)
            set_hand(g, h, (2, 2, 0, 0, 0))
            g.state.player_state[sf.player_key(g.state, h) + "_HAS_ROLLED"] = False
            give(g, h, "ROAD_BUILDING")
            move = finish(g.state, h, g.playable_actions, 2)
            if extra == 2:
                self.assertEqual(move.action_type, T.PLAY_ROAD_BUILDING)
            else:
                self.assertIsNone(move)

    def test_road_card_bought_this_turn_cannot_extend_depth(self):
        g, h, _ = road_position(extra=2)
        set_hand(g, h, EMPTY)
        give(g, h, "ROAD_BUILDING", owned=False)
        self.assertIsNone(finish(g.state, h, g.playable_actions, 2))


class ReferenceReprojection(TestCase):
    def test_four_road_counterexamples_win_under_both_clocks(self):
        from tests.test_rconvert_review import four_roads, route, supply
        state, board, events = four_roads()
        for hand in [(2, 8, 2, 2, 0), (3, 3, 8, 0, 0), (9, 2, 1, 1, 0), (2, 6, 11, 2, 0)]:
            supply(state, state.current_player, hand)
            for short in (False, True):
                result, path = route(board, state, events, Candidate, short=short, finder=finish)
                self.assertEqual(result, "won")
                self.assertEqual(path[0][1]["type"], "playRoadBuilding")
                self.assertTrue(all(tag for tag, _ in path))

    def test_fifth_road_then_settlement_cut_stays_proven(self):
        from tests.test_rconvert_review import position, route
        for gap in (2, 3):
            _, state, board, events = position(gap=gap)
            result, path = route(board, state, events, Candidate, finder=finish)
            self.assertEqual(result, "won")
            self.assertEqual([m["type"] for _, m in path],
                             ["playYearOfPlenty", "buildRoad", "buildSettlement"])
            self.assertTrue(all(tag for tag, _ in path))
