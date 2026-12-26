from collections import Counter
from unittest import TestCase, SkipTest

from catanatron import Color
from evaluations.goal_v3adapt import rerank as adaptive, replies, probabilities
from evaluations.goal_v3temper import discount, evidence, rerank

try:
    from evaluations.goal_v3temper_audit import material, quotes, effective
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(str(exc)) from exc

WOOD = (1, 0, 0, 0, 0)
SHEEP = (0, 0, 1, 0, 0)
ORE = (0, 0, 0, 0, 1)
PRICE = (1, 2)
SEATS = ('red', 'orange', 'blue', 'white')
ORDER = dict(type='tradeProposed', player='red', tradeId=1,
             offering={'wood': 1}, requesting={'sheep': 2})
COUNTER = dict(type='tradeProposed', player='blue', tradeId=2, counterTo=1,
               offering={'sheep': 1}, requesting={'wood': 1})


class Temper(TestCase):
    def test_no_discount_for_open_or_unresolved_turns(self):
        for tail in ([], [dict(type='turnEnded')], [dict(type='tradeCancelled', tradeId=2)]):
            events = [ORDER, COUNTER] + tail
            self.assertEqual(evidence(events, 'red', SEATS), Counter(replies(events)))

    def test_only_own_closed_history(self):
        events = [ORDER, COUNTER, dict(type='tradeCancelled', tradeId=2), dict(type='turnEnded')]
        prior = Counter(replies(events))
        seen = evidence(events, 'red', SEATS)
        self.assertLess(seen['blue', PRICE, 'counter'], 1.)
        self.assertEqual(evidence(events, 'orange', SEATS), prior)
        self.assertEqual(sum(seen.values()), 1.)
        events[2] = dict(type='tradeExecuted', tradeId=2, player='blue', partner='red')
        self.assertEqual(evidence(events, 'red', SEATS), prior)

    def test_unchanged_acceptance_and_isolation(self):
        seen = Counter({('blue', PRICE, 'counter'): 10, ('blue', PRICE, 'accept'): 2})
        after = discount(seen, Counter({('blue', PRICE): 10}), Counter())
        self.assertEqual(seen['blue', PRICE, 'counter'], 10)
        self.assertAlmostEqual(probabilities('blue', PRICE, after)[0],
                               probabilities('blue', PRICE, seen)[0])

    def test_parent_algorithm_reproduced_at_quarter_credit(self):
        choices = [(1., ORE+WOOD), (.92, ORE+SHEEP)]
        worlds = {Color.BLUE: [WOOD, WOOD], Color.WHITE: [SHEEP, ORE]}
        counts = Counter({('blue', (1, 1), 'counter'): 12})
        self.assertEqual(rerank(choices, worlds, counts, .25), adaptive(choices, worlds, counts))
        self.assertNotEqual(rerank(choices, worlds, counts, .10), adaptive(choices, worlds, counts))
        self.assertEqual(rerank(choices, {}, counts, .10), choices)

    def test_counter_normalized_and_first_response_only(self):
        order = dict(type='proposeTrade', offering={'wood': 1}, requesting={'sheep': 2})
        counter = dict(type='proposeTrade', counterTo=1, offering={'sheep': 1}, requesting={'wood': 1})
        left = [(2, 'red', order), (2, 'blue', counter),
                (2, 'blue', dict(type='rejectTrade', tradeId=1)),
                (2, 'red', dict(type='confirmTrade', tradeId=2))]
        right = [(2, 'red', dict(order, requesting={'sheep': 1})),
                 (2, 'blue', dict(type='acceptTrade', tradeId=1)),
                 (2, 'red', dict(type='confirmTrade', tradeId=1, partner='blue'))]
        quote, = quotes(left)
        self.assertEqual(quote['close'], 'counter')
        self.assertEqual(quote['supplier'], 'blue')
        self.assertEqual(quote['answers'], {'blue': (1, 'counter')})
        self.assertEqual(list(material(left)), list(material(right)))
        self.assertEqual(effective(left, right, 0, 'red'), ('identical', False, False))
        right[-1][-1]['partner'] = 'orange'
        self.assertEqual(effective(left, right, 0, 'red'), ('different_deal', True, False))
