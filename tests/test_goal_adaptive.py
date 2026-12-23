import unittest
from unittest.mock import patch
from evaluations.goal_adaptive import rank


class LatePrices(unittest.TestCase):
    @patch("evaluations.goal_adaptive.history", return_value=range(7))
    def test_preserve_eighth_price(self, history):
        self.assertEqual(rank(None,None,[(.01,"a"),(.02,"b")]),"b")

    @patch("evaluations.goal_adaptive.history", return_value=range(8))
    @patch("evaluations.goal_adaptive.get_actual_victory_points",return_value=5)
    @patch("evaluations.goal_adaptive.score",return_value=.1)
    def test_late_except_close_or_high_gain(self, score, points, history):
        self.assertIsNone(rank(None,None,[(.2,"a")]))
        self.assertEqual(rank(None,None,[(.6,"b")]),"b")
        points.return_value=8
        self.assertEqual(rank(None,None,[(.2,"a")]),"a")
