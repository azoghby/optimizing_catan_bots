from unittest import TestCase
from evaluations.r_feedback import learn


class Feedback(TestCase):
    def rows(self):
        return [dict(seed=i, fold=fold, a=3, b=4, winner_a=0, winner_b=1,
                     x_a=dict(pips=18), x_b=dict(pips=20))
                for i, fold in enumerate(["train"]*12+["validation"]*4+["test"]*4)]

    def test_outcomes_stop_at_the_split(self):
        rows = self.rows()
        prior = dict(schema=1, weights=dict(pips=0))
        good = learn(rows, prior)
        for row in rows[-4:]:
            row.update(winner_a=1, winner_b=0)
        bad = learn(rows, prior)
        self.assertEqual(good["win_delta_weights"], bad["win_delta_weights"])
        self.assertEqual(good["selected"], bad["selected"])
        self.assertEqual(good["test"]["gained"], 4)
        self.assertEqual(bad["test"]["lost"], 4)

    def test_no_repeated_boards(self):
        with self.assertRaises(ValueError):
            learn(self.rows()*2, dict(schema=1, weights=dict(pips=0)))
