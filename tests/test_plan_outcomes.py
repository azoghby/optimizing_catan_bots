import unittest
from catanatron import Color
from catanatron.models.enums import Action, ActionType as T
from evaluations.eval_plan_outcomes import followed


class PlanOutcomeTests(unittest.TestCase):
    def test_trade_response_does_not_end_actor_turn(self):
        actions = [Action(Color.RED, T.OFFER_TRADE, None),
                   Action(Color.BLUE, T.END_TURN, None),
                   Action(Color.RED, T.BUILD_SETTLEMENT, 12)]
        self.assertTrue(followed(actions, Color.RED, T.BUILD_SETTLEMENT))

    def test_later_turn_or_other_players_purchase_does_not_count(self):
        actions = [Action(Color.RED, T.BUILD_ROAD, (1, 2)),
                   Action(Color.RED, T.END_TURN, None),
                   Action(Color.BLUE, T.BUILD_CITY, 1),
                   Action(Color.RED, T.BUILD_CITY, 3)]
        self.assertFalse(followed(actions, Color.RED, T.BUILD_CITY))
        self.assertFalse(followed(actions[2:3], Color.RED, T.BUILD_CITY))

    def test_terminal_build_without_end_turn(self):
        self.assertTrue(followed([Action(Color.RED, T.BUILD_CITY, 1)], Color.RED, T.BUILD_CITY))

    def test_paired_summary_weights_boards_equally(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from evaluations.eval_plan_outcomes import paired_report

        output = StringIO()
        with redirect_stdout(output):
            paired_report([(1, 1, 2, 0, 1, 0, 0), (1, 2, 3, 0, 1, 0, 0),
                           (2, 1, 4, 0, 0, 1, 0)])
        self.assertIn("Mean board difference +0.00%", output.getvalue())
        self.assertIn("road wins 2, settle wins 1", output.getvalue())
