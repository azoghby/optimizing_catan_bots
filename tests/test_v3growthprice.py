from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from evaluations import goal_v3growthprice as combo
from evaluations import goal_v3supplier as supplier
from evaluations import goal_v3city as city
from evaluations.v3_memory import support


class Combination(TestCase):
    def test_first_rule_can_preempt_but_not_reverse_a_rejection(self):
        self.assertTrue(support(combo.Candidate))
        bot=combo.Candidate('red')
        yes=SimpleNamespace(action_type=city.T.ACCEPT_TRADE)
        no=SimpleNamespace(action_type=city.T.REJECT_TRADE)
        for alt,margin,expected in [(no,-2,no),(None,1,no),(None,0,yes)]:
            with patch.object(city.Champion,'decide',return_value=yes) as base, \
                 patch.object(city,'alternative',return_value=alt) as plan, \
                 patch.object(supplier,'price',return_value=SimpleNamespace(margin=margin)) as price:
                self.assertIs(bot.decide(None,[yes,no]),expected)
                self.assertEqual(price.call_count,int(alt is None))
                plan.assert_called_once()
                base.assert_called_once()
