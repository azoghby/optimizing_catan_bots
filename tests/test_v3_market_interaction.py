"""Synthetic negotiation traces for the completed market panel reader."""
from collections import Counter
from unittest import TestCase, SkipTest

try:
    from evaluations.v3_market_interaction import (aftermath, classify, ledger, paired,
                                                   pooled, retry_steps)
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(str(exc)) from exc

SEATS = ('red','blue','white','orange')
ASK = dict(type='proposeTrade', offering={'wood': 1}, requesting={'ore': 1})
WORSE = dict(ASK, requesting={'ore': 2})
COUNTER = dict(type='proposeTrade', offering={'ore': 1},
               requesting={'wood': 2}, counterTo=1)


def game(trace, hero, **stats):
    market = {c:{} for c in SEATS}
    market[hero] = stats
    return dict(hero=hero, market=market, turns=4, seat=SEATS.index(hero),
                trace=trace, winner='red')


class Interaction(TestCase):
    def test_need_all_declines_and_no_new_information(self):
        prefix = [(1,'red',ASK)] + [(1,c,dict(type='rejectTrade',tradeId=1)) for c in SEATS[1:]]
        def steps(rows):
            return list(retry_steps(rows+[(1,'red',WORSE)], 'red', set(SEATS[1:])))
        self.assertEqual(steps(prefix), [4])
        self.assertEqual(steps(prefix[:-1]), [])
        self.assertEqual(steps(prefix+[(1,'red',dict(type='buildRoad'))]), [])
        self.assertEqual(steps(prefix+[(1,'blue',COUNTER)]), [])

    def test_card_direction_and_linked_counter(self):
        seq = [(1,'red',ASK), (1,'white',dict(type='rejectTrade',tradeId=1)),
               (1,'blue',COUNTER), (1,'red',dict(type='confirmTrade',tradeId=2))]
        buyer = ledger(game(seq,'red',offers=1,own_turn=1,net_cards=-1))
        seller = ledger(game(seq,'blue',other_turn=1,net_cards=1))
        observer = ledger(game(seq,'white'))
        self.assertEqual((buyer['active_net'],seller['passive_net']),(-1,1))
        self.assertEqual(observer['third_fill'],1)
        self.assertEqual(observer['third_direct'],0)
        self.assertEqual(observer['rival_deals'],1)
        with self.assertRaisesRegex(ValueError,'ledger'):
            ledger(game(seq,'red',offers=1,own_turn=1,net_cards=1))

    def test_same_original_and_later_rival_purchase(self):
        seq = [(1,'red',ASK), (1,'white',dict(type='rejectTrade',tradeId=1)),
               (1,'blue',COUNTER), (1,'red',dict(type='confirmTrade',tradeId=2)),
               (1,'red',dict(type='buyDevCard')), (2,'red',dict(type='buildCity'))]
        stats = aftermath(seq,1,'white','red',1,'blue')
        self.assertEqual(stats['outside_root'],1)
        self.assertEqual(stats['outside_original'],0)
        self.assertEqual(stats['active_root_net'],-1)
        self.assertEqual(stats['other_seller_won'],1)
        self.assertEqual(stats['after_outside'],1)
        self.assertEqual(stats['growth'],0)
        self.assertEqual(aftermath(seq,1,'white','red',3)['outside_root'],0)

    def test_common_incoming_offer(self):
        accepted = dict(type='acceptTrade',tradeId=1)
        declined = dict(type='rejectTrade',tradeId=1)
        a = game([(1,'red',ASK),(1,'blue',accepted),
                  (1,'red',dict(type='confirmTrade',tradeId=1,partner='blue')),
                  (1,'red',dict(type='buildCity'))],'blue')
        b = game([(1,'red',ASK),(1,'blue',declined),
                  (1,'red',dict(type='endTurn'))],'blue')
        diff = dict(step=1,hero='blue',turn=1,control=accepted,trial=declined,rival_first=False)
        out = classify(a,b,diff)
        self.assertEqual(out['active'],'rival')
        self.assertEqual(out['before']['hero_root'],1)
        self.assertEqual(out['before']['growth'],1)
        self.assertEqual(out['after']['growth'],0)
        self.assertEqual(classify(a,a,None)['material'],False)

    def test_negative_totals_and_paired_denominator(self):
        rows = [dict(control=Counter(net=-2,turns=8,own_turns=2),
                     variant=Counter(net=-1,turns=8,own_turns=2),
                     seat=0,field='normal') for _ in range(2)]
        self.assertEqual(pooled(rows,'control')['net'],-4)
        self.assertEqual(paired(rows)[2].tolist(), [.5,.5,.5])
