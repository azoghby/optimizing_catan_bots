"""Public-turn response labels, causal ordering and anonymous fallback."""
import unittest

from evaluations.goal_v3reply import Evidence, forecast, low_yield, responses, turns
from evaluations.goal_v3reply_audit import followups
from evaluations.hexbridge.position import terms

SEATS = ('red', 'blue', 'white', 'orange')
ORIGINAL = dict(type='tradeProposed', tradeId=1, player='red', offering={'wood': 1},
                requesting={'brick': 1})
COUNTER = dict(type='tradeProposed', tradeId=2, player='blue', offering={'brick': 1},
               requesting={'wheat': 1}, counterTo=1)
ACCEPT = dict(type='tradeAccepted', tradeId=1, player='white')
CANCEL = dict(type='tradeCancelled', tradeId=1, player='red')
EXECUTED = dict(type='tradeExecuted', tradeId=2, player='blue', partner='red')
END = dict(type='turnEnded')


def rows(events):
    return list(responses(events, SEATS))


class ReplyForecast(unittest.TestCase):
    def test_first_response_and_selected_execution_are_distinct(self):
        events = [ORIGINAL, COUNTER, dict(COUNTER, tradeId=3), ACCEPT, CANCEL, EXECUTED]
        a, b, c = rows(events)
        self.assertEqual((a.action, a.closed), ('counter', True))
        self.assertEqual((b.action, b.closed), ('accept', False))
        self.assertEqual((c.action, c.closed), ('silence', None))
        self.assertFalse(rows(events[:-1] + [dict(CANCEL, tradeId=2), dict(EXECUTED, tradeId=3)])[0].closed)

    def test_counter_outlives_original_and_pending_is_censored(self):
        unclosed = rows([ORIGINAL, COUNTER, CANCEL])[0]
        self.assertIsNone(unclosed.closed)
        self.assertTrue(rows([ORIGINAL, COUNTER, CANCEL, EXECUTED])[0].closed)
        rejected = dict(type='tradeRejected', tradeId=2, player='red')
        a = rows([ORIGINAL, COUNTER, rejected, dict(CANCEL, tradeId=2)])[0]
        self.assertTrue(a.explicitly_rejected)
        self.assertFalse(a.closed)

    def test_never_update_from_silence_or_unfinished_turn(self):
        self.assertEqual(list(turns([ORIGINAL, COUNTER, EXECUTED])), [])
        self.assertEqual(list(turns([ORIGINAL, END, COUNTER])), [[ORIGINAL]])
        history = Evidence()
        for row in rows([ORIGINAL]):
            history.observe(row)
        self.assertFalse(history.reply)
        self.assertFalse(history.close)

    def test_anonymous_seat_and_role_updates(self):
        model, history = Evidence(True), Evidence()
        row = rows([ORIGINAL, COUNTER, EXECUTED])[0]
        original, quote = terms(ORIGINAL), terms(COUNTER)
        before = forecast(model, history, 'red', 'blue', original)
        history.observe(row)
        after = forecast(model, history, 'red', 'blue', original)
        self.assertAlmostEqual(sum(after.values()), 1.)
        self.assertGreater(after['counter'], before['counter'])
        self.assertEqual(forecast(model, history, 'red', 'orange', original), before)
        self.assertGreater(forecast(model, history, 'red', 'white', original, 'counter', quote)[True], .5)
        self.assertEqual(forecast(model, history, 'white', 'blue', original, 'counter', quote)[True], .5)

    def test_sweetening_requires_unchanged_context(self):
        sweeter = dict(ORIGINAL, tradeId=3, offering={'wood': 2})
        for extra, expected in [([], ['sweeter']), ([dict(type='bankTradeExecuted')], []),
                                ([EXECUTED], []), ([dict(type='roadBuilt')], [])]:
            data = [ORIGINAL, COUNTER, CANCEL, *extra, sweeter]
            self.assertEqual([r[1] for r in followups(data, rows(data))], expected)
        data = [ORIGINAL, COUNTER, CANCEL, dict(sweeter, offering={'wheat': 2})]
        self.assertEqual(next(followups(data, rows(data)))[1], 'different')

    def test_low_yield_probe_never_suppresses_premium_or_unknown_partner(self):
        model, history = Evidence(True), Evidence()
        original = terms(ORIGINAL)
        for quote in (COUNTER, dict(COUNTER, requesting={'wheat': 2})):
            row = rows([ORIGINAL, quote, dict(CANCEL, tradeId=2)])[0]
            for _ in range(100):
                model.observe(row)
                history.observe(row)
            self.assertFalse(low_yield(model, history, 'white', 'blue', original, terms(quote)))
        self.assertTrue(low_yield(model, history, 'red', 'blue', original, terms(COUNTER)))
        self.assertFalse(low_yield(model, history, 'red', 'blue', original, terms(quote)))
