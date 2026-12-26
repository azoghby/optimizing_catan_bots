"""Synthetic offer menus for the incoming acceptance ablation."""
from unittest import TestCase
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T

from evaluations import goal_v3accept as trial, goal_v3trade as trade
from evaluations.v3_memory import support
from tests.test_trades import opening, set_hand, set_public_points
from tests.test_v2win import SHEEP_WOOD, answer, road_position


class IncomingRisk(TestCase):
    def setUp(self):
        self.game = opening()
        self.rival, self.hero, _, _ = self.game.state.colors
        self.bot = trial.Candidate(self.hero)
        self.cards = (2, 0, 0, 2, 2)
        self.terms = (2, 0, 0, 0, 0, 0, 0, 0, 0, 1)
        self.accept = Action(self.hero, T.ACCEPT_TRADE, self.terms)
        self.reject = Action(self.hero, T.REJECT_TRADE, None)
        self.menu = [self.accept, self.reject]

    def test_same_city_veto_same_observation_hooks(self):
        self.assertTrue(support(trial.Candidate))
        self.assertIs(trial.Candidate.rank, trial.Frozen.rank)
        self.assertIs(trial.margin, trade.margin)
        set_public_points(self.game, self.rival, 8)
        set_hand(self.game, self.rival, self.cards)
        set_hand(self.game, self.hero, self.terms[5:])
        with patch.object(trial.Frozen, 'decide', return_value=self.accept), patch.object(
                trade, 'posterior', return_value={self.rival:[self.cards]}):
            for cls in (trial.Candidate, trade.Candidate):
                self.assertEqual(cls(self.hero).decide(self.game,self.menu), self.reject)
            set_public_points(self.game, self.rival, 5)
            self.assertEqual(self.bot.decide(self.game,self.menu), self.accept)

    def test_non_positive_unknown_and_missing_reject(self):
        memory = self.bot._hand_memory = object()
        with patch.object(trial.Frozen, 'decide', return_value=self.accept), patch.object(
                trial, 'margin', side_effect=[None, 0., -.1, 1., 1.]) as score:
            for _ in range(3):
                self.assertEqual(self.bot.decide(self.game,self.menu), self.accept)
            self.assertEqual(self.bot.decide(self.game,[self.accept]), self.accept)
            self.assertEqual(self.bot.decide(self.game,self.menu), self.reject)
            score.assert_called_with(self.game,self.accept,memory)

    def test_other_actions_and_variants_never_repriced(self):
        with patch.object(trial, 'margin', side_effect=AssertionError('out of scope')):
            for kind in (T.COUNTER_TRADE, T.CONFIRM_TRADE, T.OFFER_TRADE, T.REJECT_TRADE):
                action = Action(self.hero, kind, self.terms)
                with patch.object(trial.Frozen, 'decide', return_value=action):
                    self.assertIs(self.bot.decide(self.game,[action,self.reject]), action)
            self.game.vps_to_win = 12
            with patch.object(trial.Frozen, 'decide', return_value=self.accept):
                self.assertIs(self.bot.decide(self.game,self.menu), self.accept)

    def test_winning_confirmation_never_repriced(self):
        game, hero, seller = road_position()
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, seller)
        with patch.object(trial, 'margin', side_effect=AssertionError('repriced proof')):
            move = trial.Candidate(hero).decide(game,game.playable_actions)
            self.assertEqual(move.action_type, T.CONFIRM_TRADE)
