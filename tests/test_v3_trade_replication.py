"""Synthetic first disagreements, no policy execution or game loading."""
from unittest import TestCase, SkipTest

try:
    from evaluations import v3_trade_replication as trial
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex','numpy'):
        raise
    raise SkipTest(str(exc)) from exc

from tests.test_v3_market_interaction import ASK, COUNTER, game


class TradeReplication(TestCase):
    def test_terms_in_hero_direction_for_a_counter_on_either_side(self):
        moves = [(1,'red',ASK), (1,'blue',COUNTER), (1,'red',dict(type='confirmTrade',tradeId=2))]
        self.assertEqual(trial.order(moves,1), ('red',{'ore':1},{'wood':2}))
        self.assertEqual(trial.order(moves,2), ('blue',{'wood':2},{'ore':1}))

    def test_window_clips_to_first_turn_and_requires_full_import(self):
        trace = [(1,'red',ASK), (1,'blue',dict(type='rejectTrade',tradeId=1)),
                 (1,'red',dict(type='confirmTrade',tradeId=1,partner='white')),
                 (1,'red',dict(type='buyDevCard')),
                 (1,'red',dict(type='tradeWithBank',offering={'wood':3},requesting={'ore':1})),
                 (2,'blue',dict(type='buildRoad')), (5,'red',dict(type='buildCity'))]
        g = game(trace,'blue')
        rival = trial.window(g,1,'red','blue',{'ore':2})
        self.assertEqual(rival['buys'], ['buyDevCard'])
        self.assertTrue(rival['matched'])
        self.assertFalse(rival['alternate'])
        self.assertEqual(rival['fees'], 2)
        self.assertTrue(trial.window(g,1,'red','blue',{'ore':1})['alternate'])
        self.assertTrue(trial.window(g,1,'blue','red',{'wood':1})['spent'])
        g['turns'] = 1
        self.assertFalse(trial.window(g,1,'blue','red',{'wood':1})['observed'])

    def test_unchanged_denominator_and_nonexecuted_refusal(self):
        def fake(kind):
            trace = [(1,'red',ASK), (1,'blue',dict(type=kind,tradeId=1)),
                     (1,'red',dict(type='endTurn'))]
            return dict(game(trace,'blue'), actions=len(trace))
        base = fake('acceptTrade')
        pair = dict(key=[42,1,'mixed'], games=dict.fromkeys(trial.ARMS,base))
        same = trial.case(pair)
        pair['games']['v3trade'] = fake('rejectTrade')
        altered = trial.case(pair)
        self.assertEqual(altered['give'], {'ore':1})
        self.assertFalse(altered['before']['fill'])
        self.assertFalse(altered['material'])
        data = trial.summarize([same,altered])
        self.assertEqual((data['n'],data['changed'],data['material']), (2,1,0))
