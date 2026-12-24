"""Seat privacy, whole-board splitting and reference feature parity."""

from unittest import TestCase, skipUnless

import numpy as np

from bots.v22_value import design
from evaluations.hexbridge.position import color
from evaluations.r_valuelearn import (
    DATA, ORDER, GameRows, Ledger, batch, collect, comparison, fit_correction, metrics, score,
    validate_groups,
)


def sample(group, split, size, winner=0):
    rng = np.random.default_rng(size)
    x = rng.random((size, 4, 84))
    x[...,0] = rng.integers(4, 9, size=(size,4))
    return GameRows(group, "mock", split, winner, x)


class Weights(TestCase):
    def test_pairs_share_one_unit_of_weight(self):
        records = [sample("a", "train", 5), sample("a", "train", 2), sample("b", "train", 3)]
        d = batch(records, {"train"})
        self.assertEqual(d.x.shape, (10,4,84))
        np.testing.assert_allclose(d.by_game(np.ones(10)), [1, 1])
        self.assertAlmostEqual(sum(d.w[:5]), .5)
        with self.assertRaises(ValueError):
            validate_groups(records + [sample("a", "test", 9)])

    def test_uniform_is_calibrated_with_equal_seat_weight(self):
        d = batch([sample("a", "train", 3)], {"train"})
        z = np.zeros((3,4))
        values = metrics(d, z)
        self.assertAlmostEqual(values["loss"], np.log(4))
        self.assertAlmostEqual(values["top"], .25)
        self.assertAlmostEqual(values["brier"], .75)
        self.assertAlmostEqual(values["ece"], 0)
        self.assertEqual(comparison(d, z, z), [0., 0., 0.])

    def test_scoring_equivariant_under_seat_permutation(self):
        d = batch([sample(str(k), "train", 5+k, k%4) for k in range(8)], {"train"})
        p = [1,3,2,0]
        for market in (True, False):
            fitted = fit_correction(d, market, 64.)
            np.testing.assert_allclose(score(d.x[:,p,:], fitted), score(d.x, fitted)[:,p])


@skipUnless((DATA / "v2stress/96230000.jsonl.gz").exists(), "Optional filtered archive missing")
class PublicPrefix(TestCase):
    @classmethod
    def setUpClass(cls):
        from evaluations.v2stress import read_trace
        cls.board, cls.frames, cls.summary = read_trace(DATA / "v2stress/96230000.jsonl.gz")

    def test_hidden_rival_faces_and_nonparticipant_theft_are_irrelevant(self):
        def run(card, item):
            ledger = Ledger(self.board, ORDER, "red")
            ledger.apply(dict(type="setupResourcesGranted", player="blue",
                              resources=["sheep","wheat","ore","wood","brick"]))
            ledger.apply(dict(type="devCardBought", player="blue", card=card))
            ledger.apply(dict(type="resourceStolen", player="white", target="blue", resource=item))
            return design(ledger.snapshot(), color("red"))

        self.assertEqual(run("victoryPoint", "brick"), run("knight", "wood"))

    def test_actual_projection_matches_incremental_features(self):
        ledger = Ledger(self.board, ORDER, self.summary["hero"])
        hero = self.summary["hero"]
        events, expected = [], []
        for frame in self.frames:
            events.extend(frame["delta"])
            if frame["results"]["sites"]["move"]["type"] != "endTurn":
                continue
            s = ledger.geometry.project(frame["state"], hero, events).state
            s.current_turn_index = (s.current_turn_index + 1) % 4
            observed = design(s, color(hero))
            if 4 <= max(x[0] for x in observed) <= 8:
                expected.append(observed)
        if self.frames[-1]["results"]["sites"]["move"]["type"] == "endTurn":
            events.append(dict(type="turnEnded", player=hero))
        rows = collect(self.board, ORDER, hero, events)
        self.assertTrue(len(expected))
        np.testing.assert_allclose(np.asarray(rows)[...,:82], expected, atol=1e-10)


class SearchSafety(TestCase):
    def test_partial_and_terminal_batches_cannot_change_selection(self):
        from evaluations.goal_rvaluelearn import crosscheck
        points = [[0.] * 4, [.2] * 4]
        for extra in ([.01] * 3, [.01] * 3 + [None]):
            self.assertIs(crosscheck(points, [[.9] * 4, extra], 4), points)

    def test_consensus_can_only_reinforce_a_positive_point_difference(self):
        from evaluations.goal_rvaluelearn import crosscheck
        from bots.v20 import select
        odds = [[.1] * 4, [.3] * 4]
        positive = [[0.] * 4, [.08] * 4]
        self.assertEqual(select(positive), 0)
        self.assertEqual(select(crosscheck(positive, odds, 4)), 1)
        negative = [[0.] * 4, [-.01] * 4]
        self.assertIs(crosscheck(negative, odds, 4), negative)

    def test_restore_baseline_only_on_strong_opposition(self):
        from evaluations.goal_rvaluelearn import crosscheck
        from bots.v20 import select
        points = [[0.] * 4, [.3] * 4]
        self.assertEqual(select(points), 1)
        weak = [[.4] * 4, [.39] * 4]
        strong = [[.4] * 4, [.3] * 4]
        self.assertEqual(select(crosscheck(points, weak, 4)), 1)
        self.assertEqual(select(crosscheck(points, strong, 4)), 0)

    def test_known_tactical_finish_never_requests_a_search(self):
        from unittest.mock import patch
        from catanatron.models.enums import ActionType as T
        from evaluations.goal_rvaluelearn import Candidate
        from tests.test_v2win import road_position
        from tests.test_trades import set_hand
        g, h, _ = road_position(extra=1)
        set_hand(g, h, (3, 3, 0, 0, 0))
        with patch.object(Candidate, "compare", side_effect=AssertionError("Unsafe override")):
            for _ in range(3):
                move = Candidate(h).decide(g, g.playable_actions)
                self.assertEqual(move.action_type, T.BUILD_ROAD)
                g.execute(move)
            self.assertEqual(g.winning_color(), h)
