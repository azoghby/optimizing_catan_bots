import unittest
from unittest.mock import patch

import numpy as np

from unittest import SkipTest

try:
    from evaluations import v3_phase_eval as phase
except ModuleNotFoundError as error:
    if error.name != 'openhex':
        raise
    raise SkipTest('Optional OpenHex reference engine required') from error


class PublicForecastTests(unittest.TestCase):
    def test_spectator_and_rotation(self):
        state, board = phase.initial(81)
        view = phase.filtered(state, None)
        ledger = phase.Ledger(board, view['turnOrder'], None)
        ledger.points[view['turnOrder'][3]] = 7
        x = phase.features(ledger, view)
        self.assertFalse(x[:, 48:58].any())
        self.assertFalse(x[:, 72:82].any())
        rotated = phase.forecasts(np.roll(x, 2, axis=0))
        for name, p in phase.forecasts(x).items():
            self.assertAlmostEqual(sum(p), 1.)
            np.testing.assert_allclose(np.roll(p, 2), rotated[name])
        view['players'][0]['devCards'] = {'victoryPoint': 1}
        with self.assertRaises(ValueError):
            phase.features(ledger, view)

    def test_private_blocks_cannot_reach_prediction(self):
        for col in (48, 57, 72, 81):
            x = np.zeros((4,84))
            x[2, col] = 1
            with self.assertRaises(ValueError):
                phase.forecasts(x)

    def test_points_baseline_and_trade_prior_separated(self):
        x = np.zeros((4,84))
        x[:, 0] = [4, 4, 4, 6]
        p = phase.forecasts(x)
        self.assertAlmostEqual(p['points'][3], np.exp(2) / (3 + np.exp(2)))
        x[:2, 82] = 1
        q = phase.forecasts(x)
        for name in ('points', 'v20', 'v22', 'scaled'):
            np.testing.assert_allclose(q[name], p[name])
        self.assertGreater(q['v3'][0], p['v3'][0])

    def test_uniform_tie_credit_and_multiclass_brier(self):
        loss, m = phase.metrics(np.ones((4,4))/4, np.eye(4))
        np.testing.assert_allclose(loss, np.log(4))
        self.assertEqual(m['ece'], 0.)
        self.assertEqual(m['top'], .25)
        self.assertEqual(m['brier'], .75)

    def test_cross_board_duplicate_rejected_before_replay(self):
        g = {'seed': 12, 'winner': 'red'}
        pair = {'games': {'auctionv22': g}}
        cfg = dict(policies=['auctionv22'], start=131003000)
        seen = {phase.layout(phase.initial(12)[1])}
        with patch.object(phase, '_preflight', return_value=(cfg,[pair]*128)), patch.object(
                phase, 'development_layouts', return_value=seen), patch.object(phase, 'capture') as capture:
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                phase.collect()
            capture.assert_not_called()
