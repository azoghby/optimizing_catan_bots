from unittest import TestCase
from evaluations.goal_rswap import terms, CITY


class Swaps(TestCase):
    def test_full_recipe(self):
        hand = (1,1,0,2,1)
        price = (1,1,0,0,0), (0,0,0,0,2)
        self.assertEqual(list(terms(hand,[CITY],set())), [price])
        self.assertFalse(list(terms(hand,[CITY],{sum(price,())})))
        self.assertFalse(list(terms((0,0,0,2,1),[CITY],set())))
