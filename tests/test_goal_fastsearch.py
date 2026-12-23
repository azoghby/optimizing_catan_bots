"""Regression tests for the opt-in short OpenHex rollout."""
import unittest
from time import monotonic
from unittest.mock import patch

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import state_to_json
from catanatron.state_functions import get_player_freqdeck

from evaluations.goal_fastsearch import Candidate, quick_rollout, sample_root
from tests.test_trades import opening, set_hand, set_public_points


class ShortSearch(unittest.TestCase):
    def setUp(self):
        game = self.game = opening()
        self.hero, self.left, self.right, self.last = game.state.colors
        self.bot = Candidate(self.hero)
        self.bot.budget = float("inf")
        set_public_points(game, self.hero, 5)
        for c, cards in zip(game.state.colors, [
            (2, 3, 1, 0, 1), (0, 0, 0, 3, 0), (0, 0, 3, 0, 0), (0, 0, 0, 0, 3)
        ]):
            set_hand(game, c, cards)
        self.pass_move = Action(self.hero, T.END_TURN, None)
        self.road = next(a for a in game.playable_actions if a.action_type == T.BUILD_ROAD)
        offer = Action(self.hero, T.OFFER_TRADE, (0, 1, 0, 0, 0, 0, 0, 0, 1, 0))
        self.choices = [(a, None) for a in [self.pass_move, self.road, offer]]

    def test_compare_every_branch_in_four_identical_worlds(self):
        with patch("evaluations.goal_fastsearch.simulate", side_effect=[1., 2., -1.] * 4) as sim:
            scores = self.bot.compare(self.game, self.choices, monotonic())
        self.assertEqual(scores, [[0.] * 4, [1.] * 4, [-2.] * 4])
        for start in range(0, 12, 3):
            group = sim.call_args_list[start:start + 3]
            self.assertEqual(len({id(call.args[0]) for call in group}), 1)
            self.assertEqual(len({call.args[2] for call in group}), 1)
            self.assertTrue(all(call.args[3] == 1 for call in group))

    def test_timeout_discards_unpaired_results(self):
        with patch("evaluations.goal_fastsearch.simulate", side_effect=[1., 2., 3., 1., None]):
            scores = self.bot.compare(self.game, self.choices, monotonic())
        self.assertEqual(scores, [[0.], [1.], [2.]])
        self.bot.budget = 0
        self.assertEqual(self.bot.compare(self.game, self.choices, monotonic()), [[], [], []])

    def test_observer_conditioning_deck_invariance_and_live_isolation(self):
        game = self.game
        # Preserve hand sizes and bank. The observer learns that the fabricated
        # holdings assigned to these two rivals by the bridge were reversed.
        colors = [c.name.lower() for c in game.state.colors]
        production = dict(zip(colors, [
            dict(wood=2, brick=3, sheep=1, ore=1), dict(sheep=3), dict(wheat=3), dict(ore=3)
        ]))
        self.bot.observe_openhex(game, [dict(type="resourcesProduced", production=production)])
        before = state_to_json(game)
        rng = game.random.getstate()
        root = sample_root(game, 54, self.bot._observed.worlds)
        self.assertEqual(get_player_freqdeck(root.state, self.left), [0, 0, 3, 0, 0])
        first = self.bot.compare(game, self.choices, monotonic())
        self.assertEqual(list(map(len, first)), [4, 4, 4])
        self.assertEqual(state_to_json(game), before)
        self.assertEqual(game.random.getstate(), rng)
        game.state.development_listdeck.reverse()
        set_hand(game, self.left, (0, 0, 3, 0, 0))
        set_hand(game, self.right, (0, 0, 0, 3, 0))
        self.assertEqual(first, self.bot.compare(game, self.choices, monotonic()))

    def test_search_reports_count_without_recursion(self):
        with patch("bots.practice.search", side_effect=AssertionError("nested search")):
            move = self.bot.decide(self.game, self.game.playable_actions)
        self.assertEqual(self.bot.last_search[0], 4)
        self.assertTrue(is_valid_action(self.game.playable_actions, self.game.state, move))

    def test_one_offer_when_pass_is_only_listed_action(self):
        g = self.game
        set_hand(g, self.hero, (1, 0, 1, 0, 1))
        set_hand(g, self.left, (0, 1, 0, 2, 0))
        self.assertEqual(g.playable_actions, [self.pass_move])
        offer = quick_rollout(g, None, [], None)
        self.assertEqual(offer.action_type, T.OFFER_TRADE)
        self.assertTrue(is_valid_action(g.playable_actions, g.state, offer))
        g.execute(offer)
        while g.state.is_resolving_trade:
            g.execute(g.playable_actions[0])
        self.assertEqual(quick_rollout(g, None, [], None), self.pass_move)

    def test_trade_only_if_own_project_improves(self):
        g = self.game
        set_hand(g, self.left, (1, 0, 0, 1, 0))
        g.execute(self.choices[2][0])
        self.assertEqual(quick_rollout(g, None, [], None).action_type, T.ACCEPT_TRADE)
        set_public_points(g, self.hero, 9)
        self.assertEqual(quick_rollout(g, None, [], None).action_type, T.REJECT_TRADE)
