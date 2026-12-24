"""Check the seller's upper bound against the actual confirmation equation."""

import unittest

from catanatron import state_functions as sf
from bots.v23 import exchange
from evaluations.goal_opposition import bid, valuation
from evaluations.goal_rquote import Candidate, could_close
from evaluations.goal_v2margin import price
from evaluations.goal_v2sites import Candidate as Sites
from tests.test_trades import set_public_points
from tests.test_v2trim import CONCESSION, PRICE, FIRST, SECOND, decline, fixture


EXPENSIVE = (0, 0, 2, 0, 0) + CONCESSION[5:]


class QuoteTests(unittest.TestCase):
    def test_parity_rank_bonus_does_not_reach_closing(self):
        self.assertFalse(could_close(.15, CONCESSION, 2))
        self.assertTrue(could_close(.17, CONCESSION, 2))
        self.assertTrue(could_close(.16, CONCESSION, 2))

    def test_no_rejected_price_clears_a_real_margin(self):
        for terms in (PRICE, CONCESSION, EXPENSIVE):
            net = sum(terms[5:]) - sum(terms[:5])
            for points in range(2, 10):
                for i in range(1, 80):
                    gain = i / 100
                    if could_close(gain + .12 * (net == 0), terms, points):
                        continue
                    for benefit in (-1., 0., .1, 1.):
                        for actual in (points, points + 1):
                            self.assertLessEqual(price(gain, net, actual, benefit, True), .01)

    def test_menu_uses_same_price_units_as_closer(self):
        g, h, r = fixture()
        seen = []
        bid(g, h, {r: [(1, 1, 0, 1, 0)]}, True, rank=lambda state, hero, c: seen.extend(c))
        self.assertTrue(seen)
        hand = tuple(sf.get_player_freqdeck(g.state, h))
        value = valuation(g.state, h)
        for score, terms in seen:
            gain = value(exchange(hand, terms[:5], terms[5:])) - value(hand)
            self.assertAlmostEqual(score, gain + .12 * (sum(terms[:5]) == sum(terms[5:])))

    def test_price_window_and_late_tactics(self):
        g, h, _ = fixture()
        bot = Candidate(h)
        menu = [(.20, EXPENSIVE), (.12, PRICE)]
        self.assertEqual(bot.rank(g.state, h, menu), PRICE)
        self.assertIsNone(bot.rank(g.state, h, menu[:1]))
        decline(g, h, FIRST, SECOND)
        bot.limit = 3
        self.assertIsNone(bot.rank(g.state, h, menu))
        set_public_points(g, h, 7)
        self.assertEqual(bot.rank(g.state, h, menu), EXPENSIVE)
        self.assertIsNone(Sites.rank)

    def test_optimism_uses_lowest_public_score(self):
        g, h, r = fixture()
        for c in g.state.colors:
            if c != h:
                set_public_points(g, c, 8)
        bot = Candidate(h)
        self.assertIsNone(bot.rank(g.state, h, [(.22, CONCESSION)]))
        set_public_points(g, r, 2)
        self.assertEqual(bot.rank(g.state, h, [(.22, CONCESSION)]), CONCESSION)
