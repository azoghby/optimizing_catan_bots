import unittest
from evaluations.v2field import Auction, Dealer, Skeptic, field_for


class TransferTests(unittest.TestCase):
    def test_rotation(self):
        for i in range(4):
            draw = field_for(930, i)
            self.assertIsNone(draw[i])
            self.assertCountEqual(draw, [None, Auction, Dealer, Skeptic])
            self.assertEqual(draw, field_for(930, i))
        self.assertEqual(len({field_for(i, 0) for i in range(100)}), 6)
