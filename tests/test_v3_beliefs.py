from collections import Counter
import unittest
from importlib.util import find_spec

from evaluations import v3_beliefs as study

SEATS = ['red', 'blue', 'orange', 'white']
PREFIX = [
    dict(type='setupResourcesGranted', player='orange', resources={'wood': 1, 'ore': 1}),
    dict(type='setupResourcesGranted', player='white', resources={'wheat': 1}),
    dict(type='resourceStolen', player='blue', target='orange'),
]
BID = dict(type='tradeProposed', player='white', offering={'wheat': 1},
           requesting={'wood': 1}, tradeId=1)
REJECT = dict(type='tradeRejected', player='blue', tradeId=1)
TEST = dict(type='monopolyPlayed', player='red', resource='wood', collected={'orange': 1})


def score(events):
    return study.run(PREFIX + events, SEATS, 'red', rates={'(1, 1)': .5})


class Beliefs(unittest.TestCase):
    @unittest.skipUnless(find_spec('openhex') and find_spec('services'), 'requires OpenHex reference')
    def test_hidden_theft_cannot_leak(self):
        def filtered(resource):
            return study.visible(dict(events=[dict(PREFIX[-1], resource=resource)]), 'red')
        self.assertEqual(filtered('ore'), filtered('wood'))
        self.assertNotIn('resource', filtered('ore')[0])

    def test_training_excludes_silence_and_ambiguous_actor(self):
        counts = Counter()
        study.run(PREFIX + [BID, REJECT], SEATS, 'red', counts=counts)
        self.assertFalse(counts)
        study.run([PREFIX[1], BID, REJECT, REJECT], SEATS, 'red', counts=counts)
        self.assertEqual(counts, Counter({('(1, 1)', False, True): 1}))
        self.assertGreater(study.fit(counts)['(1, 1)'], 0)

    def test_decline_is_soft_and_negative_monopoly_label_counts(self):
        _, blue, orange, white = score([BID, REJECT, TEST])
        self.assertEqual(blue['label'], 0)
        self.assertEqual(orange['label'], 1)
        self.assertEqual(white['label'], 0)
        self.assertAlmostEqual(blue['prior'], .5)
        self.assertAlmostEqual(blue['revised'], 1/3)
        self.assertAlmostEqual(orange['revised'], 2/3)

    def test_deduplication_and_stock_reset(self):
        prefix = [BID, REJECT, dict(BID, tradeId=2), dict(REJECT, tradeId=2)]
        self.assertAlmostEqual(score(prefix + [TEST])[1]['revised'], 1/3)
        payout = dict(type='resourcesProduced', production={'blue': {'brick': 1}})
        self.assertAlmostEqual(score(prefix + [payout, TEST])[1]['revised'], .5)

    def test_legal_bid_scored_before_proof_or_later_rejection(self):
        bid = dict(BID, player='blue', offering={'wood': 1}, requesting={'ore': 1})
        row = score([bid, dict(REJECT, player='orange')])[0]
        self.assertIsNone(row['label'])
        self.assertAlmostEqual(row['old'], .5)
        self.assertFalse(row['changed'])

    def test_only_observer_steal_scored(self):
        steal = dict(type='resourceStolen', player='red', target='orange', resource='wood')
        rows = score([steal])
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]['old'], .5)
