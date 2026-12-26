from collections import Counter
from unittest import TestCase

from unittest import SkipTest

try:
    from evaluations.v3_purchase_followup import (
        Bounds, DRAW, PROJECTS, affected, contrast, label, terms,
    )
except ModuleNotFoundError as error:
    if error.name != 'openhex':
        raise
    raise SkipTest('Optional OpenHex reference engine required') from error


class PurchaseFollowupTests(TestCase):
    def test_confirmed_original_and_counter_from_acting_seat(self):
        quote = dict(offering={'ore': 2}, requesting={'wood': 1})
        self.assertEqual(terms(('red', quote), 'red', dict(partner='blue')),
                         ('blue', Counter(ore=2), Counter(wood=1)))
        self.assertEqual(terms(('blue', dict(quote, counterTo=1)), 'red', {}),
                         ('blue', Counter(wood=1), Counter(ore=2)))
        with self.assertRaises(ValueError):
            terms(('red', quote), 'red', {})

    def test_loss_requires_upper_bound_and_legal_recipe(self):
        hand = Bounds(dict(wheat=1, ore=1, sheep=1))
        change = affected(hand, Counter(ore=1), Counter(brick=1), PROJECTS)
        self.assertEqual(change['lost'], [DRAW])
        hand = Bounds(dict(wheat=1, ore=1, sheep=1))
        hand.roll({5: Counter(ore=1)})
        change = affected(hand, Counter(ore=1), Counter(brick=1), PROJECTS)
        self.assertEqual(change['lost'], [])
        self.assertEqual(change['exposed'], [DRAW])
        self.assertEqual(affected(hand, Counter(brick=1), Counter(ore=1), {})['after'], [])

    def test_unknown_receipt_does_not_grant_cards_and_offers_need_proof(self):
        hand = Bounds(dict(wheat=1, ore=1))
        hand.gained()
        self.assertEqual(hand.low['sheep'], 0)
        hand.require(dict(sheep=1))
        self.assertEqual(hand.low['sheep'], 1)
        hand.lost()
        self.assertEqual(hand.low, Counter())
        with self.assertRaises(ValueError):
            hand.require(dict(ore=3))

    def test_last_close_and_timing(self):
        row = dict(before=[DRAW], lost=[DRAW], t=1, index=1)
        a, b = label([row, dict(row, index=3)], [(1, 2, DRAW), (5, 4, 'buildCity')])
        self.assertFalse(a['last'])
        self.assertFalse(a['delay'])
        self.assertTrue(b['last'])
        self.assertEqual(b['delay'], [DRAW])
        self.assertFalse(b['spent'])

    def test_whole_board_resampling_and_missing_support(self):
        pairs = [dict(key=(seed, 0, 'mixed')) for seed in (12, 13)]
        rows = [dict(seed=seed, price=p, spent=[DRAW] if p == 'premium' else [])
                for seed in (12, 13) for p in ('parity', 'premium')]
        self.assertEqual(contrast(rows, pairs, 'premium', draws=20), [100, 100])
        self.assertIsNone(contrast(rows, pairs, 'paid extra', draws=20))
