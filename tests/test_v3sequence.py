from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from evaluations import goal_v3sequence as s, goal_v3supply as supply
from evaluations.goal_auctionv22 import Candidate as Frozen


class Sequence(TestCase):
    def test_disjoint_windows(self):
        game=SimpleNamespace(vps_to_win=10,state=SimpleNamespace(colors=range(4)))
        for policy in (s.Candidate,supply.Candidate):
            hero=policy('red')
            buy=SimpleNamespace(action_type=s.T.BUY_DEVELOPMENT_CARD)
            with (patch.object(s.Finish,'decide',return_value=buy),
                  patch.object(s.sf,'get_visible_victory_points',return_value=2) as vp,
                  patch.object(s.sf,'get_dev_cards_in_hand') as held,
                  patch.object(s.sf,'get_played_dev_cards',return_value=0) as played,
                  patch.object(s,'expand') as choose):
                for n in (0,1):
                    held.return_value=n
                    self.assertIs(hero.decide(game,[]),choose.return_value.action)
                    self.assertEqual(choose.call_args.args[-1],n+1)
                played.return_value=1
                self.assertIs(hero.decide(game,[]),buy)
                for val in (3,8,9):
                    vp.return_value=val
                    held.return_value=0
                    self.assertIs(hero.decide(game,[]),buy)
                self.assertEqual(choose.call_count,2)

    def test_rank_and_observer(self):
        self.assertIs(supply.Candidate.rank,supply.Surplus.rank)
        self.assertIs(s.Candidate.rank,Frozen.rank)
        for p in (s.Candidate,supply.Candidate):
            self.assertEqual(p.__mro__.count(Frozen),1)
            self.assertIs(p.observe_openhex,Frozen.observe_openhex)
