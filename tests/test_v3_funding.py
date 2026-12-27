from collections import Counter
from unittest import SkipTest, TestCase

try:
    from evaluations.v3_funding import deficit, purchases, summarize
except ModuleNotFoundError as exc:
    if exc.name not in ('numpy','openhex'):
        raise
    raise SkipTest(str(exc)) from exc


def e(kind, player='red', **data):
    return dict(type=kind,player=player,**data)


def replay(start, events):
    doc = dict(turnOrder=['red','blue','white','orange'], gameId='sample',
               events=[e('setupResourcesGranted',resources=start), *events, e('gameWon')])
    return list(purchases(doc,'red'))


class FundingTests(TestCase):
    def test_counter_and_bank_enable_different_inputs(self):
        rows = replay(dict(ore=2,wood=1,brick=2,wheat=1),[
            e('tradeExecuted','blue',partner='red',offering=dict(ore=1),requesting=dict(wood=1)),
            e('bankTradeExecuted',offering=dict(brick=2),requesting=dict(wheat=1)),
            e('cityBuilt')])
        result = summarize(rows)
        self.assertEqual(result['each'],1)
        self.assertEqual(result['jointly_removed'],1)
        self.assertEqual(result['untouched'],0)
        self.assertFalse(rows[0].supplier)

    def test_supplier_since_last_turn_and_reset(self):
        prior = [e('turnEnded'),e('tradeExecuted','blue',partner='red',
                   offering=dict(ore=1),requesting=dict(brick=1)),
                 e('turnEnded','blue'),e('turnEnded','white'),e('turnEnded','orange')]
        r = replay(dict(ore=2,wheat=2,brick=1),prior+[e('cityBuilt')])[0]
        self.assertEqual(r.turn,2)
        self.assertTrue(r.supplier and r.window_trade and not r.domestic)
        r = replay(dict(ore=2,wheat=2,brick=1),prior+[
            e('turnEnded',c) for c in ['red','blue','white','orange']]+[e('cityBuilt')])[0]
        self.assertFalse(r.supplier or r.window_trade)

    def test_trade_precedes_purchase_without_recipe_deficit(self):
        r = replay(dict(wood=1,brick=1,wheat=1,sheep=2),[
            e('tradeExecuted',partner='orange',offering=dict(sheep=1),requesting=dict(ore=1)),
            e('settlementBuilt')])[0]
        self.assertTrue(r.preceded)
        self.assertFalse(r.domestic or r.any_exchange)

    def test_no_double_credit_for_a_single_receipt(self):
        rows = replay(dict(wood=1,wheat=4,ore=5),[
            e('tradeExecuted',partner='blue',offering=dict(wood=1),requesting=dict(ore=1)),
            e('cityBuilt'),e('cityBuilt')])
        self.assertEqual([r.domestic for r in rows],[False,True])

    def test_signed_net_and_compensating_exchange(self):
        self.assertFalse(deficit(Counter(wood=1),['wood'],Counter(wood=1),Counter(wood=-1)))
        self.assertFalse(deficit(Counter(wood=1),['wood'],Counter(ore=1)))

    def test_invalid_ledger_fails(self):
        with self.assertRaises(ValueError):
            replay(dict(wheat=2,ore=2),[e('cityBuilt')])
        with self.assertRaises(ValueError):
            replay(dict(),[e('resourcesDiscarded',resources=dict(wood=1))])
