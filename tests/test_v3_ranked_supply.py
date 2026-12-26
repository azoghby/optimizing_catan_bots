"""Synthetic public transactions. No hands, final draw identities or network."""
from unittest import TestCase

from evaluations.v3_ranked_supply import analyze, summarize

ORDER = ['red','blue','orange','white']


def event(kind, actor='red', **kw):
    return dict(type=kind, player=actor, **kw)


def quote(i, actor='red', **kw):
    return event('tradeProposed', actor, tradeId=i, offering={'ore':1},
                 requesting={'wood':1}, **kw)


def rows(*events, hero='blue'):
    setup = [event('setupSettlementPlaced')]*2 + [event('cityBuilt')]*2
    return analyze(setup + [event('largestArmyAwarded'), *events, event('gameWon')],
                   ORDER, hero, 1)


class Supply(TestCase):
    def test_first_reply_only_and_actual_substitute(self):
        records = rows(quote(1), event('tradeRejected','blue',tradeId=1),
                       quote(2), event('tradeRejected','blue',tradeId=2),
                       event('tradeExecuted',partner='orange',tradeId=2,
                             offering={'ore':1},requesting={'wood':1}),
                       event('roadBuilt'), event('devCardBought'))
        self.assertEqual([r['primary'] for r in records], [True,False])
        self.assertTrue(records[0]['full'] and records[0]['matching'])
        self.assertFalse(records[0]['other_root'])
        self.assertTrue(records[1]['other_root'])
        self.assertEqual(summarize(records)['after_rejection']['full']['n'], 1)
        self.assertEqual(summarize(records)['reject']['draw'], 1)

    def test_counter_and_rejection_are_one_response(self):
        record, = rows(quote(1), quote(2,'blue',counterTo=1),
                       event('tradeRejected','blue',tradeId=1),
                       quote(3,'white',counterTo=1),
                       event('tradeExecuted','white',partner='red',tradeId=3,
                             offering={'wood':1},requesting={'ore':1}))
        self.assertEqual(record['reply'], 'counter')
        self.assertTrue(record['other_root'] and record['other'])

    def test_acceptance_without_fill_and_port_window(self):
        record, = rows(quote(1), event('tradeAccepted','blue',tradeId=1),
                       event('bankTradeExecuted', offering={'ore':2},requesting={'wood':1}),
                       event('roadBuilt'),
                       event('bankTradeExecuted', offering={'brick':4},requesting={'wood':1}))
        self.assertFalse(record['direct'] or record['bank'])
        self.assertTrue(record['port'] and record['full'])
        self.assertEqual(record['imports'], [[2,'wood']])

    def test_bundle_counts_and_award_transfer(self):
        bid = dict(quote(1), requesting={'wood':2})
        record, = rows(bid, event('tradeRejected','blue',tradeId=1),
                       event('bankTradeExecuted', offering={'ore':3},requesting={'wood':1}),
                       event('largestArmyAwarded','orange'),
                       quote(2), event('tradeRejected','blue',tradeId=2))
        self.assertTrue(record['port'])
        self.assertFalse(record['full'])

    def test_passive_supplier_censoring(self):
        prefix = [event('setupSettlementPlaced','blue')]*4 + [
            event('longestRoadAwarded','blue'), quote(1),
            event('tradeExecuted',partner='blue',tradeId=1,
                  offering={'ore':1},requesting={'wood':1})]
        censored, = rows(*prefix, hero='red')
        self.assertFalse(censored['observed'])
        complete, = rows(*prefix, event('turnEnded',turnNumber=1),
                         event('devCardBought','blue'), hero='red')
        self.assertTrue(complete['matching'])
        self.assertEqual(complete['wanted'], {'ore':1})
