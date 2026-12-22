"""Validate the paired Expert reporting and keep trials separated."""

import unittest
from unittest.mock import patch

from bots.v23 import TradeExpert, TradeNormal
from browser.engine import Expert
from evaluations.v23_trades import match, report


class ArenaTests(unittest.TestCase):
    def test_paired_latency_and_uncertainty(self):
        row = {
            "seed": 12,
            "swap": 0,
            "variant": "standard-expert-timed",
            "trial_win": True,
            "ms": [{"trade": [1, 3]}, {"search": [17]}],
            "baseline": {},
            "trial": {},
        }
        pair = [row, dict(row, swap=1, trial_win=False)]
        result = report(pair)
        self.assertEqual(result["trial_wins"], 1)
        self.assertIsNone(result["trial_win_fraction_ci95"])
        self.assertEqual(result["latency_ms"]["baseline"]["trade"]["p95"], 3)
        self.assertEqual(result["latency_ms"]["trial"]["search"]["n"], 2)
        second = [dict(x, seed=13, trial_win=True) for x in pair]
        self.assertEqual(report(pair + second)["trial_win_fraction_ci95"], [0.5, 1.0])
        with self.assertRaises(ValueError):
            report(pair + [dict(x, variant="standard-expert-3") for x in second])

    def test_equal_search_limits_and_mode_opponents(self):
        for modes in [True, False]:
            with patch("evaluations.v23_trades.Game") as game:
                fake = game.return_value
                fake.state.players = []

                def build(players, seed, fake=fake):
                    fake.state.players = players
                    fake.winning_color.return_value = players[0].color
                    return fake

                game.side_effect = build
                r = match((73400000, 0, False, True, 3, modes))
                self.assertFalse(r["trial_win"])
                for i, p in enumerate(fake.state.players):
                    self.assertIs(
                        type(p),
                        TradeExpert if i % 2 else TradeNormal if modes else Expert,
                    )
                    if isinstance(p, Expert):
                        self.assertEqual((p.worlds, p.budget), (3, float("inf")))
                    else:
                        self.assertFalse(hasattr(p, "budget"))
