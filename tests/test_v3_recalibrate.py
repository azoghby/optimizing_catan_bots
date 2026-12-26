import unittest
from unittest.mock import patch

import numpy as np

from unittest import SkipTest

try:
    from evaluations import v3_recalibrate as trial
except ModuleNotFoundError as error:
    if error.name != 'openhex':
        raise
    raise SkipTest('Optional OpenHex reference engine required') from error


class RecalibrationTests(unittest.TestCase):
    def test_identity_and_rotation(self):
        p = np.array([[.94, .03, .02, .01], [.22, .23, .27, .28], [.12, .1, .59, .19]])
        np.testing.assert_allclose(trial.adjust(p, (0., 0.)), p)
        q = trial.adjust(p, (-.2, .1))
        np.testing.assert_allclose(q.sum(axis=1), 1.)
        np.testing.assert_array_equal(q.argmax(axis=1), p.argmax(axis=1))
        np.testing.assert_allclose(trial.adjust(np.roll(p, 1, axis=1), (-.2,.1)), np.roll(q, 1, axis=1))
        with self.assertRaises(ValueError):
            trial.adjust(p, (-.8,.3))
        with self.assertRaises(ValueError):
            trial.adjust(p*2, (0.,0.))

    def test_each_board_counts_once(self):
        p = np.array([[.7,.1,.1,.1],[.25,.5,.15,.1],[.1,.3,.4,.2]])
        y = np.eye(4)[[1,1,2]]
        groups = np.arange(3)
        take = [0,0,0,0,1,2]
        fit = trial.fit(y,p,groups)
        np.testing.assert_allclose(fit, trial.fit(y[take],p[take],groups[take]))
        np.testing.assert_allclose(trial.by_board([2,4,6,8,1,2],groups[take]), [5,1,2])

    def test_overconfident_predictions_shrink(self):
        p = np.tile([.7,.1,.1,.1], (40,1))
        y = np.tile(np.eye(4),(10,1))
        coef = trial.fit(y,p,np.arange(40))
        self.assertLess(trial.adjust(p,coef)[0,0], .7)
        self.assertGreater(trial.adjust(p,coef)[0,0], .25)

    def test_training_does_not_open_holdout(self):
        x = np.zeros((4,84))
        x[:,0] = [4,4,5,6]
        sample = {i:(i%4, {('cross',6):x}) for i in range(128)}
        with patch.object(trial.phase, 'collect', return_value=sample), patch.object(trial, 'holdout') as test:
            self.assertEqual(len(trial.train()), 2)
            test.assert_not_called()

    def test_transfer_path_uses_snapshot_only(self):
        dummy = object()
        with patch('sys.argv', ['v3_recalibrate', '--test']), patch.object(
                trial, 'holdout', return_value=dummy) as holdout, patch.object(
                trial, 'report') as report, patch.object(trial, 'train') as train:
            trial.main()
            train.assert_not_called()
            holdout.assert_called_once()
            self.assertEqual(report.call_count, 5)
            report.assert_any_call(dummy)
        for confidence in (.30, .60, .90):
            p = np.array([confidence] + [(1-confidence)/3]*3)
            q = trial.adjust(p, trial.COEF)
            self.assertEqual(q.argmax(), 0)
            if confidence <= .60:
                self.assertLess(q[0], confidence)
            else:
                self.assertGreater(q[0], confidence)
