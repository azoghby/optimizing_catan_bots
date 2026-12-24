"""Sanity checks for game-sixteen city forks and optimistic win bounds."""
from copy import deepcopy
from itertools import islice
import json
from unittest import TestCase, skipUnless

from evaluations.r_bridge import trace
from evaluations.r_harvest import EXAMPLE, audit, draft_start, drafts, income, relaxed, start, upgrade
from tests.test_rguard import race
from tests.test_trades import set_hand, set_public_points


class HarvestTest(TestCase):
    def test_optimistic_bound_includes_a_city_paid_at_an_imaginary_port(self):
        game, hero, _ = race()
        set_public_points(game, hero, 9)
        set_hand(game, hero, (0, 0, 2, 2, 2))
        self.assertGreaterEqual(relaxed(game.state, hero), 10)

    def test_empty_hand_without_plays_cannot_gain_an_extra_point(self):
        game, hero, _ = race()
        set_public_points(game, hero, 9)
        set_hand(game, hero, (0, 0, 0, 0, 0))
        self.assertEqual(relaxed(game.state, hero), 9)


@skipUnless(EXAMPLE.exists(), "Optional completed public replay missing")
class RecordedTest(TestCase):
    def setUp(self):
        try:
            import openhex  # noqa: F401
        except ImportError:
            self.skipTest("Local OpenHex engine not installed")
        self.doc = json.loads(EXAMPLE.read_text())

    def test_only_three_cities_immediately_affordable(self):
        rows = list(audit(self.doc))
        self.assertEqual(len(rows), 16)
        self.assertEqual([r["roll"] for r in rows if r["city"]], [58, 70, 74])
        self.assertEqual(max(r["relaxed"] for r in rows), 9)
        self.assertFalse(any(r["proof"] for r in rows))

    def test_the_choice_uses_only_the_sampled_prefix(self):
        altered = deepcopy(self.doc)
        del altered["events"][1351:]
        a = start(self.doc, 58, 43)
        b = start(altered, 58, 71)
        self.assertEqual(a.state.num_turns, 58)
        self.assertEqual(relaxed(a.state, a.state.current_color()),
                         relaxed(b.state, b.state.current_color()))
        self.assertEqual(a.state.board.buildings, b.state.board.buildings)

    def test_both_targets_execute_and_score_immediately_in_official_engine(self):
        for roll, resource in ((58, "ore"), (70, "wheat")):
            results = []
            for site in (0, 10):
                first, second = islice(trace(self.doc, upgrade(roll, site), roll), 2)
                self.assertEqual(first[0], dict(type="tradeWithBank", offering={"sheep": 3},
                                                requesting={resource: 1}))
                self.assertEqual(second[0]["type"], "buildCity")
                self.assertEqual((first[2], second[2]), (6, 7))
                results.append(second[0]["vertex"])
            self.assertNotEqual(*results)

    def test_six_earlier_drafts_and_no_dependence_on_observed_second_pick(self):
        altered = deepcopy(self.doc)
        altered["events"] = altered["events"][:15]
        altered["events"][-1]["vertex"] = {"x": 1, "y": 0, "z": 0}
        _, seat, moves = draft_start(altered)
        self.assertEqual((seat, len(moves)), (1, 12))
        choices = list(drafts(self.doc, samples=256))
        self.assertEqual(choices, list(drafts(altered, samples=256)))
        self.assertEqual(len(choices), 33)
        self.assertEqual(next(r["node"] for r in choices if r["sites"]), 0)
        self.assertEqual(max(choices, key=lambda r: r["24"]["city_and_build"])["node"], 5)
        self.assertEqual(max(choices, key=lambda r: r["24"]["settlement"])["node"], 13)

    def test_late_income_is_separate_from_usable_production(self):
        rows = income(self.doc)
        self.assertEqual(sum(sum(r["gross"].values()) for r in rows.values()), 78)
        self.assertEqual(sum(sum(r["actual"].values()) for r in rows.values()), 76)
        self.assertEqual(rows[58]["actual"]["ore"], 1)
        self.assertEqual(rows[76]["actual"], {"sheep": 8, "wheat": 4})
        self.assertEqual(sum(sum(r["to_bank"].values()) for r in rows.values()), 28)
        self.assertEqual(sum(r["from_bank"]["ore"] for r in rows.values()), 8)
