from unittest import TestCase
from unittest.mock import patch

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionRecord, ActionType as T

from evaluations import goal_v3patient as trial
from evaluations.goal_v3expand import Choice
from tests.test_trades import opening, set_hand

INF = float('inf')


class OpeningPatience(TestCase):
    def setUp(self):
        self.g = opening()
        self.s = self.g.state
        self.h = self.s.current_color()
        self.rival = sf.player_key(self.s, self.s.colors[1]) + '_'
        set_hand(self.g, self.h, (0, 0, 1, 1, 1))
        self.draw = next(a for a in self.g.playable_actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
        self.end = next(a for a in self.g.playable_actions if a.action_type == T.END_TURN)

    def test_pass_has_no_credit_and_is_legal(self):
        with patch.object(trial.Frozen, 'decide', return_value=self.draw), patch.object(
                trial, 'expand', return_value=Choice(self.end, None, 3., .5)) as rule:
            self.assertEqual(trial.Candidate(self.h).decide(self.g, self.g.playable_actions), self.end)
            self.assertEqual(rule.call_args.kwargs, dict(purchase=1, trade_weight=0.))
        self.g.execute(self.end)
        self.assertFalse(trial.opening_roll(self.s, self.h))

    def test_later_paid_road_and_incomplete_history_do_not_reopen(self):
        rec = self.s.action_records
        self.assertTrue(trial.opening_roll(self.s, self.h))
        rec.extend([ActionRecord(self.end, None), ActionRecord(Action(self.h, T.ROLL, None), (2, 3)),
                    ActionRecord(Action(self.h, T.BUILD_ROAD, (1, 2)), None)])
        self.assertFalse(trial.opening_roll(self.s, self.h))
        del rec[:-2]
        self.assertFalse(trial.opening_roll(self.s, self.h))
        with patch.object(trial, 'expand', side_effect=AssertionError):
            self.assertIsNone(trial.pause(self.s, self.h, self.g.playable_actions, INF))

    def test_awards_and_one_step_threats_veto(self):
        self.assertFalse(trial.threat(self.s, self.h))
        for key, value in [('HAS_ARMY', True), ('HAS_ROAD', True),
                           ('LONGEST_ROAD_LENGTH', 4), ('PLAYED_KNIGHT', 2)]:
            with self.subTest(key=key), patch.dict(self.s.player_state, {self.rival + key: value}):
                self.assertTrue(trial.threat(self.s, self.h))
                with patch.object(trial, 'expand', side_effect=AssertionError):
                    self.assertIsNone(trial.pause(self.s, self.h, self.g.playable_actions, INF))

    def test_faces_and_private_points_are_ignored(self):
        p = self.s.player_state
        for face in ('KNIGHT', 'VICTORY_POINT'):
            with patch.dict(p, {self.rival + face + '_IN_HAND': 1,
                                self.rival + 'ACTUAL_VICTORY_POINTS': 10}):
                self.assertFalse(trial.threat(self.s, self.h))
                p[self.rival + 'VICTORY_POINTS'] = 3
                self.assertTrue(trial.threat(self.s, self.h))
                p[self.rival + 'VICTORY_POINTS'] = 2
                p[self.rival + face + '_IN_HAND'] = 2
                self.assertTrue(trial.threat(self.s, self.h))

    def test_keep_existing_purchase_and_timed_out_choice(self):
        with patch.object(trial, 'expand', return_value=Choice(self.draw, None, 3., .5)):
            self.assertIsNone(trial.pause(self.s, self.h, self.g.playable_actions, INF))
        with patch.object(trial, 'expand', side_effect=AssertionError), patch.object(
                trial.Frozen, 'decide', return_value=self.end):
            self.assertEqual(trial.Candidate(self.h).decide(self.g, self.g.playable_actions), self.end)
            self.assertIsNone(trial.pause(self.s, self.h, self.g.playable_actions, 0))
        with patch.object(trial, 'expand', return_value=Choice(self.end, None, 3., .5)), patch.object(
                trial, 'monotonic', side_effect=[1., 3.]):
            self.assertIsNone(trial.pause(self.s, self.h, self.g.playable_actions, 2.))
