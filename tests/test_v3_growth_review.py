"""Boundary tests using fixed positions and arithmetic, without any game loop."""
from collections import Counter
from itertools import product
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from catanatron import Color
from catanatron.models.enums import Action, ActionRecord, ActionType as T

from evaluations import goal_v3draft as draft, goal_v3expand as ex


class HoldReview(TestCase):
    def setUp(self):
        colors = tuple(Color)
        self.hero = colors[0]
        self.state = SimpleNamespace(
            colors=colors, current_turn_index=0, color_to_index={c: i for i, c in enumerate(colors)},
            is_initial_build_phase=False, discard_limit=7, action_records=[],
            board=SimpleNamespace(get_player_port_resources=lambda _: set()),
            resource_freqdeck=(19, 19, 18, 17, 16),
            player_state=Counter(P0_VICTORY_POINTS=2, P1_VICTORY_POINTS=5,
                                 P0_SHEEP_IN_HAND=1, P0_WHEAT_IN_HAND=2, P0_ORE_IN_HAND=2))
        self.end = Action(self.hero, T.END_TURN, None)
        self.draw = Action(self.hero, T.BUY_DEVELOPMENT_CARD, None)
        self.actions = [self.end, self.draw]
        target = ex.Target(ex.CITY, 1, None, 10, 1.)
        self.enterContext(patch.object(ex, 'targets', return_value=[target]))
        self.enterContext(patch.object(ex, 'projects', return_value=[ex.CITY]))
        # No harvest. Only the possibility of exchanging sheep for ore has value.
        self.enterContext(patch.object(ex, 'production', return_value=(((), 36),)))

    def decide(self, history, purchase=1, **kwargs):
        self.state.action_records = [ActionRecord(Action(self.hero, k, None), None) for k in history]
        return ex.expand(self.state, self.hero, self.actions, float('inf'), purchase, **kwargs)

    def test_only_external_supply_can_trigger_this_hold_and_six_visible_stops_it(self):
        self.assertEqual(self.decide([T.ROLL]).action, self.end)
        self.assertIsNone(self.decide([T.ROLL], trade_weight=0))
        self.state.player_state.update(P1_ACTUAL_VICTORY_POINTS=9, P1_VICTORY_POINT_IN_HAND=4)
        self.assertEqual(self.decide([T.ROLL]).action, self.end)
        self.state.player_state['P1_VICTORY_POINTS'] = 6
        self.assertIsNone(self.decide([T.ROLL]))
        self.state.player_state['P1_VICTORY_POINTS'] = 5
        self.state.resource_freqdeck = (19, 19, 18, 17, 17)
        self.assertIsNone(self.decide([T.ROLL]))

    def test_second_draw_has_two_prompt_windows_then_needs_a_paid_road(self):
        self.state.player_state['P0_VICTORY_POINT_IN_HAND'] = 1
        first = [T.ROLL, T.BUY_DEVELOPMENT_CARD]
        following = first + [T.END_TURN, T.ROLL]
        later = following + [T.END_TURN, T.ROLL]
        self.assertIsNone(self.decide([T.ROLL], 2))
        self.assertEqual(self.decide(first, 2).action, self.end)
        self.assertEqual(self.decide(following, 2).action, self.end)
        self.assertIsNone(self.decide(later, 2))
        self.assertEqual(self.decide(later + [T.BUILD_ROAD], 2).action, self.end)
        self.state.player_state['P0_VICTORY_POINT_IN_HAND'] = 0
        self.state.player_state['P0_PLAYED_ROAD_BUILDING'] = 1
        self.assertIsNone(self.decide(later + [T.PLAY_ROAD_BUILDING, T.BUILD_ROAD], 2))

    def test_paid_road_exception_expires_and_requires_a_legal_turn_end(self):
        sixth = [T.ROLL, T.END_TURN] * 5 + [T.ROLL, T.BUILD_ROAD]
        self.assertEqual(self.decide(sixth).action, self.end)
        self.assertIsNone(self.decide(sixth + [T.END_TURN, T.ROLL, T.BUILD_ROAD]))
        self.actions.remove(self.end)
        self.assertIsNone(self.decide(sixth))

    def test_incomplete_second_score_preserves_the_selected_draw(self):
        self.state.action_records = [ActionRecord(Action(self.hero, T.ROLL, None), None)]
        game = SimpleNamespace(state=self.state, vps_to_win=10)
        with patch.object(ex.Frozen, 'decide', return_value=self.draw), \
             patch.object(ex, 'score', side_effect=[3.0, None]) as score:
            self.assertEqual(ex.Candidate(self.hero).decide(game, self.actions), self.draw)
            self.assertEqual(score.call_count, 2)


class FundingReview(TestCase):
    def test_linked_funding_matches_explicit_import_schedules(self):
        # A 2:1 sheep port supplies either building material. Reserve one
        # sheep for settlement and try all import counts before the road.
        for w, b, sw, sb, exports in product(range(3), range(3), range(3), range(3), range(5)):
            hand = (w, b, 1 + 2 * exports, 1, 0)
            bank = (sw, sb, 19 - hand[2], 18, 19)
            possible = False
            for x, y in product(range(sw + 1), range(sb + 1)):
                if w + x < 1 or b + y < 1 or x + y > exports:
                    continue
                wood, brick = max(0, 2 - w - x), max(0, 2 - b - y)
                possible |= (wood <= sw - x + 1 and brick <= sb - y + 1
                             and x + y + wood + brick <= exports)
            self.assertEqual(ex.funded(hand, bank, (4, 4, 2, 4, 4), ex.ROAD_SETTLEMENT),
                             possible, (hand, bank))

    def test_fourth_seat_includes_sixteenth_roll_and_only_return_site_startup(self):
        pay = np.zeros((13, 2, 5), dtype=np.int16)
        pay[8, 0, 0] = pay[8, 1, 1] = 1
        dice = np.full((1, 16), 7)
        dice[0, -1] = 8
        for seat in range(4):
            crops = draft.hands(pay, 0, [1], seat, dice)
            self.assertEqual(crops.shape, (1, 4, 1, 5))
            self.assertEqual(crops[0, 0, 0].tolist(), [0, 1, 0, 0, 0])
            self.assertEqual(crops[0, -1, 0].tolist(), [int(seat == 3), 1 + (seat == 3), 0, 0, 0])
