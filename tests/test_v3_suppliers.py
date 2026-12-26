"""Synthetic menu, public evidence and clustered-outcome checks."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T

from bots.land_strategy import ROAD
from evaluations.goal_v3trade import Project
from evaluations import v3_suppliers as audit
from tests.test_trades import opening, set_hand, set_public_points


class Suppliers(unittest.TestCase):
    def test_complete_payment_per_world(self):
        self.assertFalse(audit.supports([(1, 0), (0, 1)], (1, 1)))
        self.assertEqual(audit.supports([(1, 0), (1, 1), (1, 1)], (1, 1)), {(1, 1): 2})

    def test_bank_access_is_different_from_a_new_build(self):
        menu = (Project('road', ROAD, 1.),)
        old, new = (0, 1, 4, 0, 0), (1, 1, 2, 0, 0)
        self.assertEqual(audit.gain(menu, old, new, (4,)*5, (1,)*5),
                         dict(unlock=False, saved=True, ready=True, lost=False))
        self.assertEqual(audit.gain(menu, old, new, (4,)*5, (0,)*5),
                         dict(unlock=True, saved=False, ready=False, lost=False))
        self.assertTrue(audit.gain(menu, new, old, (4,)*5, (0,)*5)['lost'])

    def test_available_supplier_is_not_an_acceptance(self):
        game = opening()
        hero, seller, spare, other = game.state.colors
        set_public_points(game, seller, 8)
        set_public_points(game, spare, 4)
        set_hand(game, hero, (0, 1, 0, 0, 0))
        pay, get = (0, 1, 0, 0, 0), (1, 0, 0, 0, 0)
        move = Action(hero, T.CONFIRM_TRADE, pay+get+(seller,))
        alt = Action(hero, T.CONFIRM_TRADE, pay+get+(spare,))
        accepted = [seller.name.lower()]
        worlds = {seller: [get], spare: [get], other: [pay]}
        with patch.object(audit, 'posterior', return_value=worlds):
            first = audit.diagnose(game, move, [move], accepted, None)
            self.assertFalse(first['same_price'])
            self.assertTrue(first['latent'])
            accepted.append(spare.name.lower())
            second = audit.diagnose(game, move, [move, alt], accepted, None)
            self.assertTrue(second['same_price'])
            self.assertFalse(second['latent'])
            self.assertTrue(second['lower_visible'])

    def test_counter_terms_are_priced_from_hero_view(self):
        game = opening()
        hero, seller, spare, _ = game.state.colors
        hand = (0, 1, 1, 0, 0)
        set_hand(game, hero, hand)
        pay = (0, 0, 1, 0, 0)
        move = Action(hero, T.CONFIRM_TRADE, pay+(0, 0, 0, 1, 0)+(seller,))
        alt = Action(hero, T.CONFIRM_TRADE, pay+(1, 0, 0, 0, 0)+(spare,))
        with patch.object(audit, 'projects', return_value=(Project('road', ROAD, 1.),)):
            result = audit.diagnose(game, move, [move, alt], [seller.name.lower()], None)
        self.assertTrue(result['other_build'])
        self.assertTrue(result['counter'])
        self.assertTrue(result['missing'])
        self.assertFalse(result['rival_unlock'])

    def test_bootstrap_board_unit_and_paired_direction(self):
        row = dict(index=4, results=[[0, 1], [0, 0]])
        result = audit.summarize([row])
        self.assertEqual((result['boards'], result['gained'], result['pp']), (1, 1, 50))
        self.assertIsNone(result['ci'])
        with self.assertRaises(ValueError):
            audit.summarize([row, row])
        with self.assertRaises(ValueError):
            audit.summarize([row], 8)

    def test_partial_eight_world_run_must_not_be_opened(self):
        with TemporaryDirectory() as folder, patch.object(Path, 'read_text', side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, 'completed'):
                audit.renewed(Path(folder), [])
