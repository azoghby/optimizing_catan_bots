"""Virtual deadline accounting uses no network, sleep or engine checkout."""
from unittest import TestCase
from unittest.mock import Mock

from evaluations.v2clock import Clock, Profile, PROFILES, bid_reserve, summary


DIRECT = dict(counterTo=None, accepting=["blue"], rejected=["orange", "white"])
PENDING = dict(counterTo=None, accepting=["blue"], rejected=["orange"])
COUNTER = dict(counterTo=4, accepting=[], rejected=[])


class Deadline(TestCase):
    def test_handoff_uses_request_cost_and_never_weakens_existing_floor(self):
        self.assertEqual(bid_reserve(PROFILES["slow"]), 15000)
        self.assertEqual(bid_reserve(PROFILES["tail"]), 22850)
        self.assertEqual(bid_reserve(PROFILES["tail_guard"]), 34000)
        clock = Clock(PROFILES["tail"], handoff=True)
        clock.left = 22850 + 2 * clock.profile.request
        self.assertTrue(clock.prepare([]))
        clock.submit(dict(type="proposeTrade"))
        decide = Mock(return_value=dict(type="confirmTrade", tradeId=4))
        view = dict(currentPlayer="red", trades=[PENDING, COUNTER])
        clock.decide(decide, view, "red", [])
        decide.assert_called_once_with(view, "red", [], allow_offers=False)
        self.assertEqual(clock.totals["late_deals"], 1)
        self.assertFalse(clock.prepare([]))
        clock.submit(dict(type="buildCity"))
        self.assertEqual(clock.margins, [5000])

    def test_handoff_replaces_multiple_rejections_with_one_regular_action(self):
        clock = Clock(PROFILES["tail_guard"], handoff=True)
        clock.left = 34150
        clock.submit(dict(type="proposeTrade"))
        view = dict(currentPlayer="red", trades=[PENDING] + [COUNTER] * 3)
        decide = Mock(return_value=dict(type="buildRoad"))
        clock.decide(decide, view, "red", [])
        decide.assert_called_once_with(view, "red", [], allow_offers=False)
        self.assertEqual(clock.totals["clears"], 1)
        self.assertEqual(clock.margins, [21250])

    def test_last_permitted_bid_covers_full_poll_confirmation_and_build(self):
        # Exercise both sides of poll-count boundaries, including ticks that
        # cross the target by nearly a full additional request.
        for request in (100, 101, 300, 301, 650, 1299, 1300, 1301, 1600, 3299, 3300, 3301, 4700):
            with self.subTest(request=request):
                profile = Profile(request, 4000)
                clock = Clock(profile, handoff=True)
                clock.left = bid_reserve(profile) + 2 * request
                self.assertLessEqual(clock.left, profile.deadline)
                self.assertTrue(clock.prepare([]))
                clock.submit(dict(type="proposeTrade"))
                self.assertFalse(clock.prepare([PENDING, COUNTER]))
                clock.submit(dict(type="confirmTrade"))
                self.assertFalse(clock.prepare([]))
                clock.submit(dict(type="buildSettlement"))
                self.assertGreaterEqual(clock.margins[0], 5000)

    def test_handoff_refuses_to_hide_unresolved_prices(self):
        clock = Clock(PROFILES["tail"], handoff=True)
        clock.left = 18000
        view = dict(currentPlayer="red", trades=[COUNTER])
        with self.assertRaisesRegex(AssertionError, "unresolved short-clock menu"):
            clock.decide(Mock(return_value=dict(type="rejectTrade")), view, "red", [])

    def test_report_separates_regular_and_handoff_trials(self):
        original = dict(profile="slow", policy="auction", margins_ms=[1000], hero_max_ms=12.)
        revised = dict(original, margins_ms=[5500], clears=2, handoff=True)
        before, after = summary([original, revised])
        self.assertEqual((before["games"], before["clears"], before["minimum_ms"]), (1, 0, 1000))
        self.assertEqual((after["games"], after["clears"], after["minimum_ms"]), (1, 2, 5500))

    def test_complete_answers_are_seen_on_next_poll(self):
        clock = Clock(PROFILES["slow"])
        self.assertTrue(clock.prepare([]))
        clock.submit(dict(type="proposeTrade"))
        self.assertEqual(clock.left, 60000 - 3 * 650 - 150)
        self.assertTrue(clock.prepare([DIRECT]))
        self.assertEqual(clock.totals["wait_ms"], 2700)
        self.assertEqual(clock.left, 60000 - 6 * 650 - 150 - 2700)
        clock.submit(dict(type="confirmTrade"))
        self.assertLess(clock.left, 60000)
        self.assertTrue(clock.prepare([]))
        clock.submit(dict(type="tradeWithBank"))
        self.assertEqual(clock.margins, [60000 - 10 * 650 - 3 * 150 - 2700])
        self.assertEqual(clock.left, 60000)
        self.assertEqual(clock.totals["longest_chain"], 2)

    def test_counter_does_not_count_as_direct_answer(self):
        clock = Clock(PROFILES["slow"])
        clock.submit(dict(type="proposeTrade"))
        clock.prepare([PENDING, COUNTER])
        self.assertEqual(clock.totals["wait_ms"], 4050)
        clock.submit(dict(type="cancelTrade"))
        clock.prepare([COUNTER])
        clock.submit(dict(type="rejectTrade"))
        self.assertEqual(clock.totals["waits"], 1)
        self.assertEqual(clock.totals["trade_posts"], 3)
        self.assertFalse(clock.margins)

    def test_offturn_response_does_not_consume_our_deadline(self):
        clock = Clock(PROFILES["tail"])
        respond = Mock(return_value=dict(type="proposeTrade", counterTo=2))
        view = dict(currentPlayer="blue", trades=[DIRECT])
        self.assertEqual(clock.decide(respond, view, "red", []), respond.return_value)
        respond.assert_called_once_with(view, "red", [])
        self.assertEqual(clock.left, 60000)
        self.assertFalse(clock.fresh)

    def test_allow_at_fifteen_and_disable_below_it(self):
        for left, allowed in ((15000, True), (14999, False)):
            clock = Clock(Profile(0, 0, deadline=left))
            decide = Mock(return_value=dict(type="endTurn"))
            view = dict(currentPlayer="red", trades=[])
            clock.decide(decide, view, "red", [])
            decide.assert_called_once_with(view, "red", [], allow_offers=allowed)

    def test_post_decision_guard_and_reset(self):
        clock = Clock(Profile(0, 0, think=3100, deadline=15000))
        self.assertTrue(clock.prepare([]))
        self.assertEqual(clock.submit(dict(type="proposeTrade")), dict(type="endTurn"))
        self.assertEqual(clock.totals["forced_pass"], 1)
        self.assertEqual(clock.left, 15000)

    def test_one_expired_interval_even_if_several_actions_run_late(self):
        clock = Clock(Profile(1000, 0, deadline=17100))
        for kind in ("proposeTrade", "cancelTrade", "rejectTrade", "rejectTrade",
                     "rejectTrade", "buildRoad"):
            clock.prepare([COUNTER] if kind in ("cancelTrade", "rejectTrade") else [])
            clock.submit(dict(type=kind))
        self.assertLess(clock.margins[0], 0)
        self.assertEqual(clock.totals["expired"], 1)
        self.assertEqual(clock.totals["thin"], 1)
        self.assertEqual(clock.totals["bursts"], 1)

    def test_larger_reserve_does_not_shorten_the_deadline(self):
        original = Clock(PROFILES["tail"])
        guarded = Clock(PROFILES["tail_guard"])
        for clock in (original, guarded):
            clock.left = 36000
        self.assertTrue(original.prepare([]))
        self.assertFalse(guarded.prepare([]))
        self.assertEqual(original.left, guarded.left)

    def test_three_detached_counters_can_exhaust_even_the_larger_reserve(self):
        clock = Clock(PROFILES["tail_guard"])
        for count in (1, 3):
            self.assertTrue(clock.prepare([]))
            if count == 3:
                self.assertEqual(clock.left, 34150)
            clock.submit(dict(type="proposeTrade"))
            original = dict(counterTo=None, accepting=[], rejected=["orange", "white"][:3 - count])
            clock.prepare([original] + [COUNTER] * count)
            clock.submit(dict(type="cancelTrade"))
            for outstanding in range(count, 0, -1):
                clock.prepare([COUNTER] * outstanding)
                clock.submit(dict(type="rejectTrade"))
        self.assertFalse(clock.prepare([]))
        clock.submit(dict(type="endTurn"))
        self.assertEqual(clock.margins, [-3350])
