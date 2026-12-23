from unittest import TestCase
from catanatron import Color
from evaluations.goal_v2bargain import allowance


def proposal(i, partner='blue'):
    return [dict(type='tradeProposed', player=partner, tradeId=i),
            dict(type='tradeProposed', player='red', tradeId=i+1, counterTo=i)]


class BargainTests(TestCase):
    def test_censored(self):
        self.assertEqual(allowance(proposal(1), Color.RED, Color.BLUE), 1)
        self.assertEqual(allowance(proposal(1)+proposal(3), Color.RED, Color.BLUE), 0)

    def test_specific(self):
        events = []
        for i in range(0, 16, 2):
            events.extend(proposal(i)+[dict(type='tradeRejected', tradeId=i+1),
                                       dict(type='turnEnded')])
        self.assertEqual(allowance(events, Color.RED, Color.BLUE), 0)
        self.assertEqual(allowance(events, Color.RED, Color.WHITE), 2)
        events.extend(proposal(20)+[dict(type='tradeExecuted', tradeId=21),dict(type='turnEnded')])
        self.assertEqual(allowance(events, Color.RED, Color.BLUE), 1)
