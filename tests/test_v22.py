"""Test V22's decisions through the engine, including hidden-state isolation."""

import unittest
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionPrompt, ActionRecord
from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json
from catanatron.state_functions import get_dev_cards_in_hand

from bots.v22 import V22, Reference, V22Expert, strategic_moves
from bots.v22_paths import Planner
from bots.v22_responses import monopoly_bid
from bots.v22_tactics import finish, first_fork
from tests.test_v22_paths import RED, AwardPosition


class ClosingTests(AwardPosition, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.g.state.current_prompt = ActionPrompt.PLAY_TURN
        self.set_seat(RED, HAS_ROLLED=True)
        self.g.playable_actions = generate_playable_actions(self.g.state)

    def test_double_award_without_spending_road_card(self):
        hero = V22Expert(RED)
        moves = []
        with patch(
            "bots.v22.search", side_effect=AssertionError("unnecessary rollout")
        ):
            for _ in range(5):
                a = hero.decide(self.g, self.g.playable_actions)
                moves.append(a.action_type)
                self.g.execute(a)
        self.assertEqual(self.g.winning_color(), RED)
        self.assertEqual(
            moves, [T.MARITIME_TRADE, *([T.BUILD_ROAD] * 3), T.PLAY_KNIGHT_CARD]
        )
        self.assertEqual(get_dev_cards_in_hand(self.g.state, RED, "ROAD_BUILDING"), 1)

    def test_new_knight_cannot_complete_double_award(self):
        self.set_seat(RED, KNIGHT_OWNED_AT_START=False)
        self.assertIsNone(finish(self.g, generate_playable_actions(self.g.state)))

    def test_payment_closes_strategic_window(self):
        s = self.g.state
        s.action_records.append(ActionRecord(Action(RED, T.ROLL, None), (3, 3)))
        self.assertTrue(first_fork(s, RED))
        self.g.execute(finish(self.g, self.g.playable_actions))
        self.assertFalse(first_fork(s, RED))

    def test_wait_before_claiming_army(self):
        s = self.g.state
        s.action_records.append(ActionRecord(Action(RED, T.ROLL, None), (3, 3)))
        knight = next(
            a for a in self.g.playable_actions if a.action_type == T.PLAY_KNIGHT_CARD
        )
        moves = strategic_moves(
            self.g, self.g.playable_actions, knight, Planner().update(self.g, RED)
        )
        self.assertIn(T.END_TURN, [a.action_type for a in moves])

    def test_merchant_does_not_repeat_monopoly_bait(self):
        s = self.g.state
        self.set_seat(RED, MONOPOLY_IN_HAND=1, MONOPOLY_OWNED_AT_START=True)
        s.resource_freqdeck[2] = 15
        actions = generate_playable_actions(s)
        offer = monopoly_bid(s, actions, RED)
        self.assertEqual(offer.action_type, T.OFFER_TRADE)
        s.action_records.append(ActionRecord(offer, None))
        self.assertIsNone(monopoly_bid(s, actions, RED))


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        g = Game([V22(c) for c in Color], seed=421)
        while not g.winning_color():
            hero = V22Expert(g.state.current_color())
            hero.worlds = 2
            hero.rounds = 1
            hero.budget = float("inf")
            move = hero.decide(g, g.playable_actions)
            if hero.last_search:
                cls.game = g
                return
            g.execute(move)
        raise AssertionError("expected strategic fork")

    def test_search_is_paired_private_and_nonmutating(self):
        g = self.game.copy()

        def decide():
            p = V22Expert(g.state.current_color())
            p.worlds = 2
            p.rounds = 1
            p.budget = float("inf")
            a = p.decide(g, g.playable_actions)
            self.assertEqual(p.last_search[0], 2)
            return a, p.last_plan, p.last_search

        before = state_to_json(g)
        rng = g.random.getstate()
        players = list(g.state.players)
        result = decide()
        self.assertEqual(state_to_json(g), before)
        self.assertEqual(g.random.getstate(), rng)
        self.assertEqual(g.state.players, players)
        g.state.development_listdeck = list(reversed(g.state.development_listdeck))
        self.assertEqual(decide(), result)

    def test_no_complete_pairs_falls_back_to_fast(self):
        g = self.game.copy()
        c = g.state.current_color()
        expert = V22Expert(c)
        expert.budget = 1e-10
        self.assertEqual(
            expert.decide(g, g.playable_actions), V22(c).decide(g, g.playable_actions)
        )
        self.assertEqual(expert.last_search, (0, 0))

    def test_other_targets_keep_reference_policy(self):
        g = self.game.copy()
        g.vps_to_win = 12
        c = g.state.current_color()
        self.assertEqual(
            V22Expert(c).decide(g, g.playable_actions),
            Reference(c).decide(g, g.playable_actions),
        )


class ArenaTests(unittest.TestCase):
    def test_fixed_worlds_only_for_search_variants(self):
        from evaluations.v22_arena import make_subject

        self.assertEqual(make_subject("full", RED, 3).budget, 0)
        for name in ("search", "expert"):
            bot = make_subject(name, RED, 3)
            self.assertEqual(bot.worlds, 3)
            self.assertEqual(bot.budget, float("inf"))

    def test_paired_boards_and_incomplete_results(self):
        from evaluations.v22_arena import paired

        rows = [
            {
                "seed": i,
                "a": {"seat": 0, "win": False, "winner": "WHITE"},
                "b": {"seat": 0, "win": True, "winner": "RED"},
            }
            for i in range(5)
        ]
        self.assertEqual(paired(rows, "a", "b")["exact_two_sided_p"], 0.0625)
        with self.assertRaises(ValueError):
            paired(rows + rows, "a", "b")
        rows[0]["a"]["winner"] = None
        with self.assertRaises(ValueError):
            paired(rows, "a", "b")


class RobustTests(unittest.TestCase):
    def test_outlier_does_not_turn_trade_into_road(self):
        from bots.v22 import robust_choice

        self.assertEqual(robust_choice([[0.0] * 3, [-0.57, 1.11, 8.16]]), 0)
        self.assertEqual(robust_choice([[0.0] * 2, [2.0, 3.0]]), 0)
        self.assertEqual(robust_choice([[0.0] * 3, [0.9, 1.0, 3.0]]), 1)
