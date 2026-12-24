"""Resistance requires extensive public evidence and preserves worthwhile exceptions."""
import unittest

from evaluations.goal_rmarket import market
from evaluations.goal_rreserve import Candidate, parity_accepted, reserve, resistant
from evaluations.goal_v2sites import Candidate as Sites
from tests.test_rmarket import OFFER, BANK, HAND, seller
from tests.test_trades import set_public_points
from tests.test_v2trim import PRICE, FIRST, SECOND, CONCESSION, fixture, decline, observe


def responses(n=24, hero='red', rivals=('white', 'blue', 'orange')):
    events = []
    for i in range(n):
        events.append(dict(OFFER, player=hero, tradeId=i))
        events.extend(dict(type='tradeRejected', player=c, tradeId=i) for c in rivals)
    return events + [dict(OFFER, player=hero, tradeId=n, requesting={'wood': 1}),
                     dict(type='tradeAccepted', player=rivals[0], tradeId=n)]


def quiet(events):
    return resistant(events, 'red', market(events))


class ReserveTests(unittest.TestCase):
    def test_all_three_must_have_enough_exposure_and_one_parity_acceptance(self):
        events = responses()
        self.assertTrue(quiet(events))
        self.assertFalse(quiet(responses(23)))
        self.assertFalse(quiet(events[:-1]))
        self.assertFalse(quiet(events[:3] + events[4:]))
        self.assertFalse(quiet([*events[:-1], dict(events[-1], player='red')]))

    def test_one_premium_acceptance_disables_fallback(self):
        events = responses()
        events[1] = dict(events[1], type='tradeAccepted')
        self.assertFalse(quiet(events))

    def test_own_premium_acceptance_does_not_count(self):
        events = responses() + [dict(OFFER, player='blue', tradeId=25),
                                dict(type='tradeAccepted', player='red', tradeId=25)]
        self.assertTrue(quiet(events))

    def test_counter_at_parity_is_not_a_direct_acceptance(self):
        events = responses()
        events[-2] = dict(events[-2], counterTo=1)
        self.assertFalse(parity_accepted(events, 'red'))

    def test_reserve_keeps_profitable_prices_and_can_exit(self):
        good = {'blue': seller(HAND)}
        weak = {'blue': seller(HAND, vp=9)}
        menu = [(.12, PRICE), (.11, CONCESSION)]
        self.assertEqual(reserve(menu, good, BANK), PRICE)
        self.assertEqual(reserve(menu, weak, BANK), CONCESSION)
        self.assertIsNone(reserve(menu[:1], weak, BANK))
        concession = (0, 0, 2, 0, 0) + CONCESSION[5:]
        self.assertIsNone(reserve([menu[0], (.09, concession)], weak, BANK))

    def test_first_three_quotes_and_endgame_are_unchanged(self):
        g, h, _ = fixture()
        rivals = [c.name.lower() for c in g.state.colors if c != h]
        events = responses(24, h.name.lower(), rivals)
        menu = [(.2, PRICE), (.1, CONCESSION)]

        def actor():
            bot = observe(g, h, Candidate)
            # Supply a matching public behavior history alongside the fixture's
            # current posterior, independent of the engine's compact action log.
            bot._messages = events
            return bot

        decline(g, h, FIRST, SECOND)
        stale = actor()
        self.assertEqual(stale.rank(g.state, h, menu), PRICE)
        decline(g, h, (0, 0, 1, 0, 0, 0, 0, 0, 1, 0))
        self.assertEqual(stale.rank(g.state, h, menu), PRICE)
        self.assertEqual(actor().rank(g.state, h, menu), CONCESSION)
        last = actor()
        last.limit = 4
        self.assertIsNone(last.rank(g.state, h, menu))
        set_public_points(g, h, 8)
        self.assertEqual(actor().rank(g.state, h, menu), PRICE)
        self.assertIsNone(Sites.rank)
