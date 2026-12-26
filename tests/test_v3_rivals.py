"""Synthetic turn fragments, without any full games or archive dependencies."""
from collections import Counter
from unittest import TestCase
from unittest.mock import patch

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T

from evaluations import v3_rivals as challengers
from evaluations.v3_rivals import Busy, Champion, Guarded, counter_terms, field_for
from tests.test_trades import opening, set_hand, set_public_points

WOOD = (1, 0, 0, 0, 0)
SHEEP = (0, 0, 1, 0, 0)
TWO_WOOD = (2, 0, 0, 0, 0)


class RivalTests(TestCase):
    def test_complete_rotation(self):
        for seat in range(4):
            lineups = Counter()
            for i in range(6):
                seed = 1000 + 4*i + seat
                lineup = field_for(seed, seat)
                self.assertIsNone(lineup[seat])
                self.assertEqual(set(lineup), {None, Busy, Guarded, Champion})
                self.assertEqual(field_for(seed, seat), lineup)
                lineups[lineup] += 1
            self.assertEqual(len(lineups), 6)
        for bad in (-1, 4, 3.5, True):
            with self.assertRaises(ValueError):
                field_for(0, bad)

    def test_quotes_are_affordable_and_use_original_payment(self):
        self.assertEqual(list(counter_terms(WOOD, SHEEP, TWO_WOOD, False)), [SHEEP + WOOD])
        self.assertFalse(list(counter_terms(SHEEP, SHEEP, TWO_WOOD, True)))
        brick = (0, 1, 0, 0, 0)
        self.assertFalse(list(counter_terms(WOOD, SHEEP, brick, True)))
        self.assertEqual(list(counter_terms(TWO_WOOD, SHEEP, brick, True)), [SHEEP + WOOD])
        self.assertFalse(list(counter_terms(TWO_WOOD, SHEEP, brick, False)))
        self.assertFalse(list(counter_terms(WOOD, SHEEP, WOOD, True)))

    def prompt(self, requested, points=2):
        game = opening()
        proposer, actor = game.state.colors[:2]
        set_hand(game, proposer, SHEEP)
        set_hand(game, actor, WOOD)
        set_public_points(game, proposer, points)
        game.execute(Action(proposer, T.OFFER_TRADE, SHEEP + requested))
        self.assertEqual(game.state.current_color(), actor)
        return game, actor

    def test_premium_reduced_to_legal_counter_and_never_repeated(self):
        game, hero = self.prompt(TWO_WOOD)
        with patch.object(challengers, 'valuation', return_value=lambda h: h[2]):
            for role in (Busy, Guarded):
                move = role(hero).decide(game, game.playable_actions)
                self.assertEqual(move, Action(hero, T.COUNTER_TRADE, SHEEP + WOOD))
                self.assertTrue(is_valid_action(game.playable_actions, game.state, move))
                with patch.object(challengers, 'history', return_value={move.value}):
                    repeat = role(hero).decide(game, game.playable_actions)
                    self.assertEqual(repeat.action_type, T.REJECT_TRADE)

    def test_guard_and_late_pressure_reject_thin_gain(self):
        with patch.object(challengers, 'valuation', return_value=lambda h: .20*h[2]):
            for points, role, expected in ((2, Busy, T.ACCEPT_TRADE),
                                           (2, Guarded, T.REJECT_TRADE),
                                           (8, Busy, T.REJECT_TRADE)):
                game, hero = self.prompt(WOOD, points)
                move = role(hero).decide(game, game.playable_actions)
                self.assertEqual(move.action_type, expected)
                self.assertIn(move, game.playable_actions)

    def test_tied_bid_favors_parity_but_stronger_premium_survives(self):
        fair = (.9, SHEEP + WOOD)
        premium = (1., SHEEP + TWO_WOOD)
        self.assertEqual(Busy.rank(None, None, [fair, premium]), fair[1])
        self.assertEqual(Busy.rank(None, None, [fair, (1.4, premium[1])]), premium[1])
