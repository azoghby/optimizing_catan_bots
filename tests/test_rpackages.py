from unittest import TestCase
from bots.land_strategy import CITY
from bots.v23 import exchange
from evaluations.goal_rpackages import menu, Candidate
from tests.test_v2trim import fixture, observe, MENU, PRICE


class Packages(TestCase):
    def test_full_payment(self):
        for h in [(1,1,0,2,1), (1,1,0,2,0)]:
            choices = list(menu(h, [CITY]))
            self.assertTrue(choices)
            for give, ask in choices:
                self.assertIn((sum(give),sum(ask)), [(2,2),(1,3),(2,3)])
                self.assertTrue(all(n>=cost for n,cost in zip(exchange(h,give,ask), CITY)))
                self.assertFalse(any(x and y for x,y in zip(give,ask)))

    def test_no_spare(self):
        self.assertFalse(list(menu((0,0,0,2,0),[CITY])))

    def test_first_probe_preserved(self):
        g,h,_ = fixture()
        self.assertEqual(observe(g,h,Candidate).rank(g.state,h,MENU), PRICE)

    def test_do_not_repeat_prior_winning_quote(self):
        from unittest.mock import patch
        from tests.test_trades import set_hand, set_public_points
        from tests.test_v2trim import decline
        g,h,r = fixture()
        set_public_points(g, h, 6)
        set_hand(g, h, (1,1,0,2,1))
        rival = (0,0,0,0,2)
        set_hand(g, r, rival)
        first = (1,1,0,0,0) + rival
        decline(g, h, first, (1,0,0,0,0,0,0,0,0,1))
        bot = observe(g, h, Candidate)
        with patch("evaluations.goal_rpackages.posterior", return_value={r:[rival]}):
            self.assertNotEqual(bot.rank(g.state, h, MENU), first)
