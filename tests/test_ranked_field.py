from unittest import TestCase

from evaluations.ranked_field import Selective, Bargainer, Seller, field_for


class StressField(TestCase):
    def test_rotation_and_repeatability(self):
        for seat in range(4):
            table = field_for(477, seat)
            self.assertIsNone(table[seat])
            self.assertEqual(table, field_for(477, seat))
            self.assertCountEqual(table, [Selective, Bargainer, Seller, None])
