"""Synthetic logged actions only."""
from unittest import SkipTest, TestCase

try:
    from evaluations.v3_retry_replication import first_effect, flow, summarize
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex','numpy'):
        raise
    raise SkipTest(str(exc)) from exc

ASK = dict(type='proposeTrade',offering={'wood':1},requesting={'brick':2})
COUNTER = dict(type='proposeTrade',offering={'brick':1},requesting={'wood':2},counterTo=1)


class Replication(TestCase):
    def test_payout_is_from_hero_perspective(self):
        trace = [(1,'red',ASK),(1,'blue',COUNTER),(1,'red',dict(type='confirmTrade',tradeId=2))]
        seller, buyer = (flow(trace,c) for c in ['blue','red'])
        self.assertEqual((seller['net'],buyer['net']), (1,-1))
        self.assertEqual((seller['favorable'],buyer['costly']), (0,1))
        self.assertEqual(flow(trace,'red',2)['active_net'],-1)
        self.assertEqual(flow(trace,'white')['deals'],0)

    def test_first_changed_turn_and_opening_cut(self):
        trace = [(24,'red',ASK),(24,'red',dict(type='confirmTrade',tradeId=1,partner='orange')),
                 (25,'red',ASK),(25,'red',dict(type='buildRoad'))]
        opening = flow(trace,'red',through=24)
        self.assertEqual((opening['offers'],opening['favorable'],opening['stalled']),(1,1,1))
        tail = flow(trace,'red',start=2,through=25)
        self.assertEqual((tail['deals'],tail['purchases'],tail['stalled']),(0,1,0))

    def test_economic_change_can_be_later_than_the_first_price_change(self):
        prefix = [(1,'red',ASK),(1,'red',dict(type='endTurn'))]
        other = prefix[1:]
        self.assertEqual(first_effect(prefix,other,1),'none')
        self.assertEqual(first_effect(prefix+[(2,'blue',dict(type='buildCity'))],
                                      other+[(2,'blue',dict(type='buyDevCard'))],1),'later')

    def test_equal_board_weight_negative_net_preserved(self):
        trace = [(1,'red',ASK),(1,'blue',COUNTER),(1,'red',dict(type='confirmTrade',tradeId=2))]
        down = flow(trace,'red')
        empty = flow([], 'red')
        report = summarize([dict(key=(1,0,'mixed'),old={'opening':empty},new={'opening':down}),
                            dict(key=(2,0,'mixed'),old={'opening':empty},new={'opening':empty})],
                           'opening')
        self.assertEqual(report['totals']['new']['net'],-1)
        self.assertEqual(report['change']['net'][0],-.5)
