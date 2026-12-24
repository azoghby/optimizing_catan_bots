"""Check the marginal cost of port-funded projects and the counter-only boundary."""

import unittest
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T

from bots.land_strategy import DEVELOPMENT
from evaluations.goal_opposition import valuation
from evaluations.goal_rtoll import CARD, Candidate, forecast, progress, worthwhile
from evaluations.goal_v2sites import Candidate as Sites
from tests.test_trades import opening, set_hand, set_public_points

BANK = (12,) * 5
FOUR = (4,) * 5
WOOD_FOR_BRICK = (1, 0, 0, 0, 0, 0, 1, 0, 0, 0)


class TollTests(unittest.TestCase):
    def test_preserve_existing_project_cards_and_use_cheapest_surplus(self):
        h = (4, 2, 1, 1, 0)
        self.assertAlmostEqual(progress(h, DEVELOPMENT, .89, FOUR, BANK), .89 - 3 * CARD)
        prices = (4, 2, 4, 4, 4)
        self.assertAlmostEqual(progress(h, DEVELOPMENT, .89, prices, BANK), .89 - CARD)
        empty_ore = (12, 12, 12, 12, 0)
        self.assertAlmostEqual(progress(h, DEVELOPMENT, .89, prices, empty_ore), .89 / 4)
        self.assertAlmostEqual(progress((0, 0, 4, 1, 0), DEVELOPMENT, .89, FOUR, BANK), .89 / 4)

    def test_small_hands_match_original_scale(self):
        g = opening()
        h = g.state.colors[1]
        original, revised = valuation(g.state, h), forecast(g.state, h)
        for hand in ((1, 0, 1, 1, 1), (0, 0, 0, 0, 0), (1, 0, 0, 0, 1)):
            self.assertAlmostEqual(original(hand), revised(hand))

    def test_reject_replacing_last_brick_with_fourth_wood_against_nine_points(self):
        g = opening()
        active, h = g.state.colors[:2]
        set_public_points(g, active, 9)
        set_hand(g, h, (3, 1, 0, 2, 1))
        with patch('evaluations.goal_rtoll.rates', return_value=FOUR):
            self.assertFalse(worthwhile(g.state, h, WOOD_FOR_BRICK))

    def test_only_replace_offturn_counter(self):
        g = opening()
        h = g.state.colors[1]
        bot = Candidate(h)
        reject = Action(h, T.REJECT_TRADE, WOOD_FOR_BRICK)
        counter = Action(h, T.COUNTER_TRADE, WOOD_FOR_BRICK)
        accept = Action(h, T.ACCEPT_TRADE, WOOD_FOR_BRICK)
        with patch('evaluations.goal_rtoll.worthwhile', return_value=False) as worth:
            for move, expected in ((accept, accept), (reject, reject), (counter, reject)):
                with patch.object(Sites, 'decide', return_value=move):
                    self.assertEqual(bot.decide(g, [accept, reject]), expected)
            worth.assert_called_once_with(g.state, h, WOOD_FOR_BRICK)
