from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from evaluations import v3_decision as d


class Policy(TestCase):
    def test_equality_keeps_incumbent(self):
        model=dict(columns=list(d.COLUMNS),keys=list(d.KEYS),threshold=.025)
        for buy in (0,1):
            x=[buy]+[0.]*(len(d.KEYS)-1)
            for gain,target in [(.025,1-buy),(-.025,1-buy),(.03,1),(-.03,0)]:
                model['weights']=[gain]+[0.]*(len(d.COLUMNS)-1)
                self.assertEqual(d.choose(x,model),target)

    def test_pass_and_buy_and_timeout(self):
        bot=d.Strategy('red')
        bot.model={}
        for kind in (d.DRAW,d.END):
            original=SimpleNamespace(action_type=kind)
            alt=SimpleNamespace(action_type=d.END if kind==d.DRAW else d.DRAW)
            with patch.object(d.Frozen,'decide',return_value=original),patch.object(d,'fork',return_value=(alt,[])):
                for choice in (0,1):
                    with patch.object(d,'choose',return_value=choice):
                        result=bot.decide(None,[original,alt])
                        self.assertEqual(result.action_type,[d.DRAW,d.END][choice])
                with patch.object(d,'monotonic',side_effect=[0,.4,.7,.7]):
                    self.assertIs(bot.decide(None,[]),original)

                expired=[]
                bot.plan_expired=lambda:expired.append(True)
                with patch.object(d,'monotonic',side_effect=[0,.4,.5,.56]),patch.object(d,'choose',return_value=int(kind==d.DRAW)):
                    self.assertIs(bot.decide(None,[]),original)
                self.assertEqual(expired,[True])

    def test_pinned_snapshot_and_guard_modes(self):
        from evaluations.goal_v3strategy import Candidate as First
        from evaluations.goal_v3repeat import Candidate as Repeat
        self.assertIs(First.model,Repeat.model)
        self.assertTrue(First.first_only)
        self.assertFalse(Repeat.first_only)
        self.assertEqual(First.model['count'],122)
        self.assertEqual(First.model['training'],'77c228a54d4684ed3e183bd31e336780acb67699ac044ef442c25a7f4e8f8cf4')
