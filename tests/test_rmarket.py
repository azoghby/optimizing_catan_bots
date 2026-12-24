"""Public history, price ordering and tactical isolation for the buyer model."""
from collections import Counter
import unittest

from catanatron.models.enums import Action, ActionType as T

from evaluations.goal_rmarket import Buyer, CAP, Candidate, Supplier, bonus, market
from evaluations.goal_v2sites import Candidate as Sites
from tests.test_trades import set_public_points
from tests.test_v2trim import fixture, observe, PRICE, FIRST, SECOND

BANK = (5,) * 5
PORTS = (4,) * 5
HAND = (1, 1, 0, 1, 0)
OFFER = dict(type='tradeProposed', player='red', tradeId=8,
             offering={'sheep': 1}, requesting={'wood': 1, 'brick': 1})


def seller(*hands, buyer=None, vp=3, ports=PORTS):
    return Supplier(buyer or Buyer(), vp, ports, Counter(hands), lambda h: .5 * h[2])


class MarketTests(unittest.TestCase):
    def test_distinguish_counter_accept_and_censor(self):
        counter = dict(type='tradeProposed', player='blue', tradeId=9, counterTo=8,
                       offering={'wood': 1}, requesting={'sheep': 1})
        events = [OFFER, counter, dict(type='tradeRejected', player='blue', tradeId=8),
                  dict(type='tradeAccepted', player='white', tradeId=8),
                  dict(type='tradeCancelled', player='red', tradeId=8)]
        b = market(events)
        self.assertEqual((b['blue'].replies, b['blue'].accepts), (1, 0))
        self.assertEqual((b['white'].replies, b['white'].accepts), (1, 1))
        self.assertEqual((b['orange'].replies, b['orange'].accepts), (0, 0))
        self.assertGreater(b['blue'].interest({'sheep'}, {'wood'}, .2),
                           b['blue'].interest({'ore'}, {'wood'}, .2))

    def test_clear_just_the_participants(self):
        events = [OFFER, dict(OFFER, player='blue', tradeId=9),
                  dict(OFFER, player='white', tradeId=10),
                  dict(type='tradeAccepted', player='white', tradeId=8),
                  dict(type='tradeExecuted', player='red', partner='white', tradeId=8)]
        b = market(events)
        self.assertFalse(b['red'].wanted or b['white'].offered)
        self.assertEqual(b['white'].accepts, 1)
        self.assertEqual(b['blue'].wanted, {'wood', 'brick'})
        self.assertFalse(market(events + [dict(type='diceRolled', player='blue')])['blue'].wanted)

    def test_buyers_are_personalized(self):
        cold = Buyer(replies=70)
        warm = Buyer(replies=70, accepts=4)
        self.assertGreater(bonus(.2, PRICE, {'a': seller(HAND, buyer=warm)}, BANK),
                           bonus(.2, PRICE, {'a': seller(HAND, buyer=cold)}, BANK))

    def test_competing_seller_needs_inventory(self):
        rival = Buyer(wanted={'wood'}, offered={'sheep'})
        ours = {'a': seller(HAND)}
        full = bonus(.3, PRICE, ours, BANK)
        self.assertEqual(full, bonus(.3, PRICE, {**ours, 'b': seller((0,)*5, buyer=rival)}, BANK))
        self.assertLess(bonus(.3, PRICE, {**ours, 'b': seller((0,0,1,0,0), buyer=rival)}, BANK), full)
        self.assertTrue(0 < full <= CAP)

    def test_exact_port_substitute_requires_bank_supply(self):
        t = PRICE[:5] + (2, 0, 0, 0, 0)
        s = {'a': seller((2,0,0,0,0), ports=(2,4,4,4,4))}
        self.assertEqual(bonus(.2, t, s, BANK), 0)
        self.assertGreater(bonus(.2, t, s, (5,5,0,5,5)), 0)

    def test_single_supplier_and_conditional_mass(self):
        a, b = (1,0,0,0,0), (0,1,0,0,0)
        self.assertEqual(bonus(.3, PRICE, {'a': seller(a), 'b': seller(b)}, BANK), 0)
        self.assertAlmostEqual(bonus(.3, PRICE, {'a': seller(a, HAND)}, BANK) * 2,
                               bonus(.3, PRICE, {'a': seller(HAND)}, BANK))
        self.assertEqual(bonus(.12, PRICE, {'a': seller(HAND, vp=9)}, BANK), 0)

    def test_reorder_only_live_profitable_menu(self):
        g, h, r = fixture()
        bot = observe(g, h, Candidate)
        unavailable = PRICE[:5] + (0, 0, 0, 0, 2)
        menu = [(.2, unavailable), (.199, PRICE), (.05, FIRST)]
        self.assertEqual(bot.rank(g.state, h, menu), unavailable)
        bot.observe_openhex(g, [*bot._messages, dict(type='tradeProposed', tradeId=3,
            player=r.name.lower(), requesting={'sheep': 1}, offering={'wood': 1})])
        self.assertEqual(bot.rank(g.state, h, menu), PRICE)
        self.assertEqual(bot.rank(g.state, h, [(1., unavailable), (.1, PRICE)]), unavailable)
        set_public_points(g, h, 8)
        self.assertEqual(bot.rank(g.state, h, menu), unavailable)
        set_public_points(g, h, 2)
        g.execute(Action(h, T.OFFER_TRADE, SECOND))
        self.assertEqual(bot.rank(g.state, h, menu), unavailable)
        self.assertEqual(Candidate(h).rank(g.state, h, menu), unavailable)
        self.assertIsNone(Sites.rank)
