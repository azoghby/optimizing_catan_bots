from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from evaluations import goal_v3convert as convert
from evaluations import goal_v3accept as accept
from evaluations import goal_v3price as price
from evaluations.v3_memory import support


class Convert(TestCase):
    def test_order_and_deadline(self):
        self.assertTrue(support(convert.Candidate))
        self.assertEqual(convert.Candidate.__mro__[2:4],(accept.Candidate,price.Candidate))
        game=SimpleNamespace(vps_to_win=10,state=SimpleNamespace(colors=range(4)))
        bot=convert.Candidate('red')
        move=SimpleNamespace(action_type=convert.T.BUY_DEVELOPMENT_CARD)
        alternative=SimpleNamespace(action='hold')
        expired=[]
        bot.plan_expired=lambda:expired.append(True)
        with patch.object(price.Frozen,'decide',return_value=move) as base, \
             patch.object(convert,'expand',return_value=alternative) as expand, \
             patch.object(convert,'monotonic',side_effect=[0,.01,1,1.05]):
            self.assertEqual(bot.decide(game,[]),'hold')
            self.assertIs(bot.decide(game,[]),move)
            self.assertEqual(expired,[True])
            self.assertEqual(base.call_count,2)
            self.assertEqual(expand.call_count,2)
