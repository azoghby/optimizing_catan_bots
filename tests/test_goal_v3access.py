import unittest
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T

from bots.land_strategy import ROAD
from evaluations import goal_v3access as access
from tests.test_trades import opening, set_hand, set_public_points
from tests.test_v2win import SHEEP_WOOD, answer, road_position


class AccessTests(unittest.TestCase):
    def test_bank_alternative_is_net_of_cards_actually_paid(self):
        project = access.trade.Project('road award', ROAD, 2.)
        old, new = (0, 1, 4, 0, 0), (1, 1, 2, 0, 0)
        # A 4:1 import costs four sheep while the player asks for two.
        self.assertAlmostEqual(access.value([project], old, new, (4,)*5, (1,)*5), 2/6)
        # A 2:1 port saved nothing. With no wood at the bank this is an unlock.
        self.assertEqual(access.value([project], old, new, (2,)*5, (1,)*5), 0)
        self.assertEqual(access.value([project], old, new, (2,)*5, (0,)*5), 2.)

    def test_do_not_add_cards_and_toll_or_competing_projects_twice(self):
        old, new = (0, 1, 2, 0, 1), (1, 1, 3, 0, 0)
        project = access.trade.Project('road', ROAD, 1.)
        # One card gained plus one avoided 2:1 fee.
        self.assertAlmostEqual(access.value([project]*2, old, new, (2,)*5, (1,)*5), 2/6)
        self.assertEqual(access.value([], old, new, (2,)*5, (1,)*5), .06)

    def test_missing_input_discount_and_financing_another_way(self):
        project = access.trade.Project('road', ROAD, 1.)
        old, new = (0, 0, 4, 0, 0), (1, 0, 2, 0, 0)
        # A brick is still missing even if wood is cheaper.
        self.assertAlmostEqual(access.value([project], old, new, (4,)*5, (1,)*5), 2/12)
        # In reverse the extra card earns only the floor. Importing wood costs more.
        self.assertEqual(access.value([project], new, old, (4,)*5, (1,)*5), .06)

    def test_confirm_accept_and_counter_price_same_quote_in_correct_direction(self):
        game = opening()
        rival, hero, *_ = game.state.colors
        set_public_points(game, rival, 7)
        give, take = (0, 0, 0, 0, 1), (2, 0, 0, 0, 0)
        set_hand(game, hero, give)
        moves = [Action(hero, T.ACCEPT_TRADE, take + give),
                 Action(hero, T.COUNTER_TRADE, take + give),
                 Action(hero, T.CONFIRM_TRADE, give + take + (rival,))]
        with patch.object(access.trade, 'posterior', return_value={rival: [(2, 0, 0, 2, 2)]}):
            for move in moves:
                self.assertFalse(access.relax(game, move, None))  # rival can now pay for a city
        with patch.object(access.trade, 'posterior', return_value={rival: [take]}):
            for move in moves:
                self.assertTrue(access.relax(game, move, None))
        with patch.object(access.trade, 'posterior', return_value={rival: [give]}):
            self.assertFalse(access.relax(game, moves[0], None))

    def test_relaxation_never_extends_original_vetoes_or_invents_a_move(self):
        game = opening()
        hero = game.state.colors[1]
        move = Action(hero, T.ACCEPT_TRADE, (0,)*10)
        reject = Action(hero, T.REJECT_TRADE, None)
        candidate = access.Candidate(hero)
        with patch.object(access.trade.Funded, 'decide', return_value=move), patch.object(
                access.trade, 'margin', return_value=0) as score, patch.object(
                access, 'relax', return_value=False) as relax:
            self.assertEqual(candidate.decide(game, [move, reject]), move)
            relax.assert_not_called()
            score.return_value = 1
            self.assertEqual(candidate.decide(game, [move, reject]), reject)
            self.assertEqual(candidate.decide(game, [move]), move)
            relax.return_value = True
            self.assertEqual(candidate.decide(game, [move, reject]), move)

    def test_winning_confirmation_survives_both_gates(self):
        game, hero, seller = road_position()
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, seller)
        with patch.object(access.trade, 'margin', return_value=1.), patch.object(
                access, 'relax', return_value=False):
            move = access.Candidate(hero).decide(game, game.playable_actions)
        self.assertEqual(move.action_type, T.CONFIRM_TRADE)
        game.execute(move)
        game.execute(access.Candidate(hero).decide(game, game.playable_actions))
        self.assertEqual(game.winning_color(), hero)
