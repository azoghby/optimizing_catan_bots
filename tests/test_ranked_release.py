from unittest import TestCase

from evaluations.goal_auctionv2 import Candidate as Original
from evaluations.goal_auctionv21 import Candidate as Promoted
from evaluations.goal_rproof import Candidate as Proof
from evaluations.goal_v2sites import Candidate as Sites


class Release(TestCase):
    def test_separate_entry_points(self):
        self.assertIs(Original, Sites)
        self.assertIs(Promoted, Proof)
        self.assertIsNot(Promoted, Original)
        self.assertTrue(issubclass(Promoted, Original))
