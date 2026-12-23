from unittest import TestCase
from evaluations.goal_v2margin import price


class MarginTests(TestCase):
    def test_relative_gain(self):
        self.assertGreater(price(.3, 0, 4, 1, False), 0)
        self.assertLess(price(.3, 0, 6, 1, False), 0)
        self.assertGreater(price(1.5, -1, 8, 1, True), 0)

    def test_inventory(self):
        self.assertGreater(price(.05, 1, 5, .3, False), 0)
        self.assertLess(price(.2, -1, 3, .2, True), 0)
