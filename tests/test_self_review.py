import unittest
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.enums import Action, ActionType as T
from catanatron.models.player import Player

from evaluations import eval_self_review as review


class InProcessPool:
    def __init__(self, workers):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def map(self, fn, tasks):
        return map(fn, tasks)


class SelfReviewTests(unittest.TestCase):
    def setUp(self):
        self.game = Game([Player(c) for c in Color], seed=42)
        color = self.game.state.current_color()
        self.recorded = Action(color, T.BUY_DEVELOPMENT_CARD, "VICTORY_POINT")
        self.passed = Action(color, T.END_TURN, None)

    def test_sampling_is_repeatable_and_masks_the_recorded_draw(self):
        def choices(game, a):
            self.assertIsNone(a.value)
            return [(a, ()), (self.passed, ())]

        def sample(seed):
            return review.sample_positions(
                ((m, self.game, self.recorded) for m in range(25)), 4, seed, policy_options=choices
            )

        count, selected = sample(73)
        moves = [p.move for p in selected]
        self.assertEqual((count, len(set(moves))), (25, 4))
        self.assertEqual(moves, [p.move for p in sample(73)[1]])
        self.assertNotEqual(moves, [p.move for p in sample(87)[1]])
        self.assertIsNot(selected[0].game.state.action_records, self.game.state.action_records)

    def test_screen_winner_can_fail_on_fresh_worlds(self):
        pos = review.Position(73, 65, self.game, (self.recorded._replace(value=None), self.passed))
        stages = []

        def draw(task):
            _, _, stage, i = task
            stages.append((stage, i))
            return (0, 1) if stage == "screen" else (1, 0)

        with (
            patch.object(review, "world", draw),
            patch.object(review, "ProcessPoolExecutor", InProcessPool),
            patch.object(review, "export_policy"),
        ):
            result = review.run_review([pos], screen_worlds=3, verify_worlds=5)
        self.assertEqual(stages, [("screen", i) for i in range(3)] + [("verify", i) for i in range(5)])
        self.assertEqual(result["screened"][0]["board"], self.game.seed)
        self.assertEqual(result["screened"][0]["results"][0]["gained"], 3)
        ver = result["verified"][0]
        self.assertEqual((ver["gained"], ver["lost"], ver["supported"]), (0, 5, False))
        self.assertEqual(result["completed_continuations"], 16)

    def test_paired_test_uses_disagreements_and_corrects_for_finalists(self):
        self.assertEqual(review.paired_p(0, 0), 1.0)
        self.assertAlmostEqual(review.paired_p(5, 0), 1 / 32)
        self.assertEqual(review.holm_probabilities([0.1, 0.02, 0.03]), [0.1, 0.06, 0.06])
