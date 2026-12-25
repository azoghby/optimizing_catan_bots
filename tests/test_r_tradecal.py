"""Exercise delayed feedback and immutable public input boundaries."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest

from evaluations.r_tradecal import (
    SCALE, Bid, Match, Residual, adjust, evaluate, extract, load, premium_forecasts, prequential, validate,
)
from evaluations.r_tradelearn import SCHEMA

START = datetime(2026, 12, 24, tzinfo=timezone.utc)
BID = Bid(1, 0, 1, 2, SCALE // 10, 0)


def match(number, *bids):
    return Match(START + timedelta(hours=number), str(number), 0, bids)


class TradeCalibrationTests(unittest.TestCase):
    def test_current_turn_label_cannot_change_same_turn_predictions(self):
        future = replace(BID, turn=3)
        positive = replace(BID, label=2)
        a = list(prequential([match(1, BID, BID, future)]))
        b = list(prequential([match(1, positive, BID, future)]))
        self.assertEqual(a[0][-1], b[0][-1])
        self.assertEqual(a[1][-1], b[1][-1])
        self.assertLess(a[2][-1][-1], b[2][-1][-1])

    def test_pooled_shift_only_after_game_and_role_separation(self):
        a = match(1, replace(BID, label=2), replace(BID, turn=2))
        b = match(2, BID, replace(BID, seat=1))
        pred = [r[-1] for r in prequential([a, b])]
        self.assertAlmostEqual(pred[1][1], BID.p)
        self.assertGreater(pred[2][1], BID.p)
        self.assertAlmostEqual(pred[2][2], BID.p)
        self.assertAlmostEqual(pred[3][1], BID.p)
        # Warm-up predictions are omitted without losing the prior game.
        summary = evaluate([a, b], skip=1, hero_only=True)
        self.assertEqual(summary['frozen']['n'], 1)
        self.assertEqual(summary['combined']['mean_prediction'], pred[2][-1])

    def test_premium_update_is_delayed_and_price_specific(self):
        hit = replace(BID, label=2)
        parity = replace(BID, turn=3, ask=1)
        pos = [z[-1] for z in premium_forecasts(
            [match(1, hit, BID, parity), match(2, BID)])]
        neg = [z[-1] for z in premium_forecasts(
            [match(1, BID, BID, parity), match(2, BID)])]
        self.assertEqual(pos[:2], neg[:2])
        self.assertEqual(pos[2][0], pos[2][1])
        self.assertGreater(pos[3][1], neg[3][1])

    def test_limit_dominant_tables_and_decay(self):
        history = Residual()
        history.finish(Residual(1000., 100., 1000))
        self.assertEqual((history.observed, history.expected), (100., 10.))
        history.finish(Residual())
        self.assertAlmostEqual(history.observed, 85.)
        self.assertEqual(history.odds(1), 2.)
        self.assertEqual(adjust(.5, 4.), 2 / 3)
        self.assertEqual(adjust(.5, .1), 1 / 3)

    def test_disallow_duplicate_or_disordered_input(self):
        a = match(1, BID)
        with self.assertRaises(ValueError):
            validate([a, replace(match(2, BID), gid='1')], START)
        with self.assertRaises(ValueError):
            validate([match(2, BID), a], START)
        with self.assertRaises(ValueError):
            validate([match(2, replace(BID, turn=3), BID)], START)

    def test_training_cutoff(self):
        game = dict(status='completed', turnOrder=['red', 'blue', 'orange', 'white'],
                    completedAt=START.isoformat())
        with self.assertRaises(ValueError):
            extract(game, dict(schema=SCHEMA, completed_through=START.isoformat()), 'hero')

    def test_public_fixture_reproduces_counts_and_log_loss(self):
        path = Path(__file__).resolve().parents[1] / 'evaluations/r_tradecal_32.jsonl'
        games = load(path)
        self.assertEqual(len(games), 32)
        for limit, n, closed in [(28, 7795, 706), (32, 9201, 852)]:
            sample = [bid for game in games[:limit] for bid in game.bids]
            self.assertEqual((len(sample), sum(b.y for b in sample)), (n, closed))
        summary = evaluate(games[:23], skip=18, hero_only=True)
        self.assertEqual(summary['combined']['n'], 559)
        self.assertEqual(summary['combined']['positives'], 87)
        self.assertAlmostEqual(summary['combined']['log_loss'], .4719154062)
        later = evaluate(games[:28], skip=24, hero_only=True, premium=True)
        self.assertEqual(later['premium']['n'], 431)
        self.assertEqual(later['premium']['positives'], 81)
        self.assertAlmostEqual(later['premium']['log_loss'], .53440, places=5)
