from types import SimpleNamespace
from unittest import TestCase, SkipTest
from unittest.mock import patch
try:
    from evaluations import goal_v3budget as budget, goal_v3economy as economy
    from evaluations import goal_v3plan as plan, goal_v3trade as trade
    from evaluations.v3_memory import support
except ModuleNotFoundError as error:
    if error.name not in ('numpy','openhex'):
        raise
    raise SkipTest(str(error)) from error


class Composition(TestCase):
    def test_market_only_in_economy(self):
        self.assertIs(economy.Candidate.rank,economy.Market.rank)
        self.assertIs(budget.Candidate.rank,trade.Funded.rank)
        for cls in (economy.Candidate,budget.Candidate):
            self.assertTrue(support(cls))
            self.assertEqual(cls.__mro__.count(trade.Funded),1)

    def test_reserve_only_after_end_turn(self):
        for cls in (economy.Candidate,budget.Candidate):
            hero=cls('red')
            game=SimpleNamespace(state=SimpleNamespace(colors=range(4)),vps_to_win=10)
            with patch.object(trade.Candidate,'decide') as choose, patch.object(plan,'reserve') as reserve:
                for kind in (trade.T.REJECT_TRADE,trade.T.CANCEL_TRADE,trade.T.CONFIRM_TRADE):
                    choose.return_value=SimpleNamespace(action_type=kind)
                    self.assertIs(cls.decide(hero,game,[]),choose.return_value)
                reserve.assert_not_called()
                choose.return_value=SimpleNamespace(action_type=trade.T.END_TURN)
                self.assertIs(cls.decide(hero,game,[]),reserve.return_value)
                reserve.assert_called_once()
