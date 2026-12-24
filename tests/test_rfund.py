"""Public production, bank depletion, project choice and action boundaries."""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T, RESOURCES

from bots.land_strategy import CITY
from evaluations.goal_rfund import Candidate, Sites, costly, distribution, probability, production
from tests.test_trades import opening, set_hand, set_public_points

FOUR = (4,) * 5
BANK = (12,) * 5
TERMS = (0, 0, 0, 1, 0, 1, 0, 0, 0, 1)
HAND = (2, 1, 0, 2, 2)


class FundingTests(unittest.TestCase):
    def test_shared_roll_and_robber(self):
        def tile(resource, node):
            return SimpleNamespace(resource=resource, number=6, nodes={0: node})

        tiles = {i: tile(RESOURCES[r], i) for i, r in enumerate((4, 4, 3, 0))}
        pieces = {0: ('h', 'CITY'), 1: ('r', 'CITY'),
                  2: ('h', 'SETTLEMENT'), 3: ('h', 'CITY')}
        board = SimpleNamespace(map=SimpleNamespace(land_tiles=tiles), buildings=pieces,
                                robber_coordinate=3)
        law = dict(production(board, 'h'))
        self.assertEqual(law, {((3, 1, 1, True), (4, 2, 4, False)): 5, (): 31})

    def test_short_supply_does_not_pay_multiple_claimants(self):
        law = ((((4, 2, 4, False), (3, 2, 2, True)), 36),)
        stock = (0, 0, 0, 1, 3)
        self.assertEqual(distribution(law, stock),
                         (((0, 0, 0, 1, 0), (0, 0, 0, 0, 3), 1.),))

    def test_exact_four_roll_funding_and_port_shortage(self):
        law = ((((4, 1, 1, True),), 5), ((), 31))
        self.assertAlmostEqual(probability(HAND, CITY, FOUR, law, BANK), 1 - (31/36)**4)
        none = (((), 36),)
        wool = (0, 0, 3, 2, 2)
        self.assertEqual(probability(wool, CITY, FOUR, none, BANK), 0.)
        self.assertEqual(probability(wool, CITY, (3,) * 5, none, BANK), 1.)
        depleted = ((((4, 0, 3, True),), 36),)
        self.assertEqual(probability(wool, CITY, (3,) * 5, depleted, BANK), 0.)

    def test_loss_of_scarce_wheat_and_endgame_guard(self):
        game = opening()
        h = game.state.colors[0]
        set_hand(game, h, HAND)
        law = ((((4, 1, 1, True),), 5), ((), 31))
        with patch('evaluations.goal_rfund.rates', return_value=FOUR), \
                patch('evaluations.goal_rfund.production', return_value=law):
            self.assertTrue(costly(game.state, h, HAND, TERMS[:5], TERMS[5:]))
            self.assertFalse(costly(game.state, h, HAND, TERMS[:5], (0, 0, 1, 0, 1)))
            set_public_points(game, h, 7)
            self.assertFalse(costly(game.state, h, HAND, TERMS[:5], TERMS[5:]))

    def test_direction_and_winning_confirmation(self):
        game = opening()
        h, other = game.state.colors[:2]
        set_hand(game, h, HAND)
        confirm = Action(h, T.CONFIRM_TRADE, TERMS + (other,))
        cancel = Action(h, T.CANCEL_TRADE, None)
        accept = Action(h, T.ACCEPT_TRADE, TERMS[5:] + TERMS[:5])
        reject = Action(h, T.REJECT_TRADE, None)
        with patch('evaluations.goal_rfund.costly', return_value=True) as check, \
                patch('evaluations.goal_rfund.wins_now', return_value=False) as winning:
            with patch.object(Sites, 'decide', return_value=confirm):
                self.assertEqual(Candidate(h).decide(game, [confirm, cancel]), cancel)
                check.assert_called_once_with(game.state, h, HAND, TERMS[:5], TERMS[5:])
                winning.return_value = True
                self.assertEqual(Candidate(h).decide(game, [confirm, cancel]), confirm)
            with patch.object(Sites, 'decide', return_value=accept):
                self.assertEqual(Candidate(h).decide(game, [accept, reject]), reject)
                check.assert_called_with(game.state, h, HAND, TERMS[:5], TERMS[5:])

    def test_repricing_preserves_original_order(self):
        game = opening()
        h = game.state.colors[0]
        choices = [(3., TERMS), (1., TERMS[:5] * 2), (2., TERMS[5:] + TERMS[:5])]
        with patch('evaluations.goal_rfund.costly', side_effect=[True, False]):
            self.assertEqual(Candidate(h).rank(game.state, h, choices), choices[-1][1])
