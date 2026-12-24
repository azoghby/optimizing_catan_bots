"""Offline latency guard and seeded trace replay checks."""
from unittest import TestCase
from unittest.mock import Mock

from evaluations.v2jitter import Controller, Guard, Network, Step, replay, select, sensitivity, sweep


BID = Step("proposeTrade", False, False)
CONFIRM = Step("confirmTrade", True, True)
DECLINE = Step("cancelTrade", True, False)
BUILD = Step("buildCity", False, False)
TRACE = [[BID, CONFIRM, BUILD], [BID, DECLINE, BID, BUILD]]


class Jitter(TestCase):
    def test_forecast_uses_only_past_observations(self):
        a, b = Controller("a", 3000), Controller("b", 3000)
        a.network, b.network = Mock(), Mock()
        for clock, future in ((a, 250), (b, 5600)):
            clock.network.request.side_effect = [(700, False), (900, False), (future, False)]
            clock.network.think.return_value = 50
        self.assertEqual(a.prepare(BID), b.prepare(BID))
        self.assertEqual(a.guard.reserve(), b.guard.reserve())
        self.assertEqual(a.network.request.call_count, 2)
        self.assertEqual(b.network.request.call_count, 2)
        for clock in (a, b):
            clock.submit("proposeTrade", False)
        self.assertLess(a.guard.reserve(), b.guard.reserve())

    def test_recent_samples_expire(self):
        guard = Guard(0)
        for _ in range(3):
            guard.observe(5500)
        for _ in range(21):
            guard.observe(450)
        self.assertGreater(guard.reserve(), 45000)
        guard.observe(450)
        self.assertEqual(guard.reserve(), 15300)
        self.assertEqual(len(guard.recent), 24)

    def test_read_timeout_refresh_and_retry_charge(self):
        clock = Controller(1, 0)
        clock.network = Mock()
        clock.network.request.side_effect = [(7000, True)] + [(500, False)] * 6
        clock.network.stale.side_effect = [True, False]
        clock.prepare(CONFIRM)
        self.assertEqual(clock.left, 60000 - 7000 - 1000 - 6 * 500)
        self.assertEqual(clock.count["timeouts"], 1)
        self.assertEqual(clock.count["refreshes"], 1)
        self.assertEqual(clock.network.request.call_count, 7)

    def test_expired_and_late_response_are_distinct(self):
        clock = Controller(1, 0)
        clock.network = Mock()
        clock.network.think.return_value = 150
        clock.network.request.return_value = (800, False)
        clock.trading = True
        clock.left = 800
        clock.submit("buildCity", True)
        self.assertEqual(clock.count["late"], 1)
        self.assertEqual(clock.count["miss"], 0)
        self.assertEqual(clock.left, 59600)
        self.assertEqual(clock.count["clear"], 1)

    def test_miss_diagnostic_uses_only_this_window(self):
        clock = Controller(1, 0)
        clock.network = Mock()
        clock.network.request.return_value = (400, False)
        clock.network.think.return_value = 100
        clock.count["timeouts"] = 4
        clock.prepare(BID)
        clock.submit("proposeTrade", False)
        clock.count["refreshes"] += 1
        clock.left = 100
        clock.submit("endTurn", True)
        self.assertEqual(clock.count["miss"], 1)
        self.assertEqual(clock.count["miss_timeout"], 0)
        self.assertEqual(clock.count["miss_refresh"], 1)
        self.assertEqual(clock.count["miss_either"], 1)

    def test_no_write_replay(self):
        n = Network("test")
        n.begin()
        self.assertTrue(all(not n.request(False)[1] for _ in range(3000)))

    def test_windows_realign_after_a_displaced_action(self):
        a, b = Network(1234), Network(1234)
        for network in (a, b):
            network.begin()
        for _ in range(40):
            a.request(True)
            a.stale()
        for network in (a, b):
            network.begin()
        self.assertEqual(a.request(True), b.request(True))
        self.assertEqual(a.response_delay(), b.response_delay())

    def test_replay_cuts_off_unaffordable_window_and_preserves_trace(self):
        blocked = replay(TRACE, 5, 60000)
        self.assertEqual(blocked["offers"], 0)
        self.assertEqual(blocked["truncated"], 2)
        self.assertEqual(TRACE, [[BID, CONFIRM, BUILD], [BID, DECLINE, BID, BUILD]])
        self.assertEqual(sweep({1: TRACE}, [0, 5000], 4), sweep({1: TRACE}, [0, 5000], 4))

    def test_margin_choice_meets_targets_then_retains_deals(self):
        base = dict(extra=0, deals=200, windows=2000, miss=1, late=3, thin=28)
        ok = dict(base, extra=3000, deals=190, thin=21)
        wider = dict(ok, extra=6000, deals=180, late=0, miss=0)
        self.assertEqual(select([base, ok, wider]), 3000)
        self.assertEqual(select([base, dict(base, extra=9000, miss=0)]), 9000)
        self.assertIsNone(sensitivity([base, ok]))
        self.assertEqual(sensitivity([base, ok, wider, dict(wider, extra=9000)]), 6000)

    def test_post_clock_carry_and_active_trade_deadline(self):
        clock = Controller(1, 0)
        clock.network = Mock()
        clock.network.think.return_value = 50
        clock.network.request.return_value = (900, False)
        clock.submit("proposeTrade", False)
        clock.submit("confirmTrade", True)
        self.assertEqual(clock.left, 58100)
        self.assertFalse(clock.margins)
        clock.submit("buildCity", False)
        self.assertEqual(clock.margins, [57150])
        self.assertEqual(clock.left, 59550)
        self.assertEqual(clock.count["deals"], 1)

    def test_exhausted_reads_fail_explicitly(self):
        clock = Controller(1, 0)
        clock.network = Mock()
        clock.network.request.return_value = (7000, True)
        with self.assertRaisesRegex(RuntimeError, "five consecutive read timeouts"):
            clock.request()
        self.assertEqual(clock.network.request.call_count, 5)
