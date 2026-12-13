import unittest
from catanatron import Color
from catanatron.models.enums import Action, ActionType as T
from evaluations.eval_followthrough import observe


class FollowThroughTest(unittest.TestCase):
    def test_only_target_actor_and_first_two_turns_count(self):
        target = Action(Color.RED, T.BUILD_ROAD, (5, 6))
        end = Action(Color.RED, T.END_TURN, None)
        alternate = target._replace(value=(6, 7))
        rival = target._replace(color=Color.BLUE)
        self.assertEqual(observe([rival, end, alternate, end, target], target), {"branches", "family"})
        self.assertEqual(observe([end, end._replace(color=Color.BLUE), target], target),
                         {"branches", "family", "exact", "next_turn"})
        self.assertEqual(observe([target, end], target), {"branches", "family", "exact", "same_turn"})
