from unittest import TestCase
from unittest.mock import patch

from evaluations.goal_auctionv22 import Candidate as Frozen
from evaluations.goal_v3builder import Candidate as Builder
from evaluations.goal_v3draft import Candidate as Draft
from evaluations.goal_v3market import Candidate as Market
from evaluations.goal_v3select import Candidate as Select
from evaluations.goal_v3yield_site import Candidate as Upgrade
from tests.test_trades import opening


class Combined(TestCase):
    def test_rank_hook_is_the_only_market_change(self):
        self.assertIs(Builder.rank,Frozen.rank)
        self.assertIs(Select.rank,Market.rank)
        self.assertIs(Select.observe_openhex,Frozen.observe_openhex)
        self.assertIs(Select.decide,Draft.decide)
        self.assertIs(Builder.decide,Draft.decide)

    def test_board_turn_has_one_baseline_call_and_one_upgrade_check(self):
        game=opening()
        hero=game.state.current_color()
        actions=game.playable_actions
        for cls in (Select,Builder):
            with (patch.object(Frozen,'decide',return_value=actions[0]) as frozen,
                  patch('evaluations.goal_v3yield_site.substitute',return_value=actions[-1]) as target):
                self.assertEqual(cls(hero).decide(game,actions),actions[-1])
                frozen.assert_called_once_with(game,actions)
                target.assert_called_once_with(game.state,hero,actions,actions[0])
