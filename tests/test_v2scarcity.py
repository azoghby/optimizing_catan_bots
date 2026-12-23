from unittest import TestCase
from evaluations.goal_v2scarcity import premiums


class ScarcityTest(TestCase):
    def test_price(self):
        p = premiums((0, .1, 0, .1, .1), (.5, .5, .5, 0, .5),
                     (0, 0, 2, 0, 0), (4, 4, 4, 4, 2))
        self.assertGreater(p[0], p[1])
        self.assertGreater(p[0], p[2])
        self.assertGreater(p[3], p[1])
        self.assertGreater(p[4], p[1])
