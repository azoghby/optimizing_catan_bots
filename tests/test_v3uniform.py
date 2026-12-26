"""Small 2×2 supplier feasibility checks on known public hand distributions."""
from collections import Counter
import unittest
from unittest.mock import Mock, patch

from catanatron import Color

from evaluations import goal_v3adapt as weighted
from evaluations import goal_v3uniform as binary
from evaluations.goal_v3uniformadapt import Candidate as Adaptive
from evaluations.v3_memory import support
from tests.test_trades import opening, set_public_points

WOOD, BRICK, ORE = (1, 0, 0, 0, 0), (0, 1, 0, 0, 0), (0, 0, 0, 0, 1)
PAIR = (1, 1, 0, 0, 0)
MENU = [(1., ORE + WOOD), (.95, ORE + BRICK)]


class Uniform(unittest.TestCase):
    def test_joint_stock_required(self):
        worlds = {Color.RED: [WOOD, BRICK], Color.WHITE: [WOOD], Color.BLUE: [PAIR]}
        self.assertEqual(binary.suppliers(worlds, PAIR), ('blue',))
        self.assertEqual(binary.suppliers({Color.RED: [WOOD], Color.WHITE: [BRICK]}, PAIR), ())

    def test_known_worlds_match_frozen_weighting(self):
        worlds = {Color.ORANGE: [BRICK]*3, Color.WHITE: [WOOD]*2}
        history = Counter({('white', (1, 1), 'reject'): 32})
        for counts in [Counter(), history]:
            self.assertEqual(binary.uniform(MENU, worlds, counts), weighted.rerank(MENU, worlds, counts))
        self.assertEqual(max(binary.uniform(MENU, worlds, history))[1], ORE + BRICK)

    def test_partial_coverage_only_fractional_penalizes(self):
        worlds = {Color.RED: [WOOD] + [BRICK]*9}
        self.assertEqual(binary.uniform(MENU, worlds, Counter()), MENU)
        self.assertEqual(max(weighted.rerank(MENU, worlds, Counter()))[1], ORE + BRICK)

    def test_fallback_keeps_original_menu(self):
        self.assertEqual(binary.uniform(MENU, {Color.RED: [WOOD]}, Counter()), MENU)
        unsupported = [(1., (2, 0, 0, 0, 0) + PAIR), MENU[1]]
        self.assertEqual(binary.uniform(unsupported, {Color.RED: [PAIR]}, Counter()), unsupported)
        self.assertEqual(binary.uniform([], {}, Counter()), [])

    def test_rank_gates_keep_original_policy_and_cache(self):
        game = opening()
        s, hero = game.state, game.state.current_color()
        for policy in (binary.Candidate, Adaptive):
            self.assertTrue(support(policy))
            bot = policy(hero)
            with patch.object(binary, 'uniform', side_effect=AssertionError('unexpected reprice')):
                self.assertEqual(bot.rank(s, hero, MENU), MENU[0][1])
                bot._hand_memory = Mock(worlds=[{}], index=len(s.action_records)-1)
                self.assertEqual(bot.rank(s, hero, MENU), MENU[0][1])
                bot._hand_memory.index += 1
                bot.limit = 1
                self.assertEqual(bot.rank(s, hero, MENU), MENU[0][1])
                bot.limit = None
                set_public_points(game, hero, 8)
                self.assertEqual(bot.rank(s, hero, MENU), MENU[0][1])
                set_public_points(game, hero, 2)

    def test_replies_toggle_only(self):
        self.assertFalse(binary.Candidate.adapt)
        self.assertTrue(Adaptive.adapt)
        self.assertIs(binary.Candidate.rank, Adaptive.rank)
        self.assertIs(binary.Candidate.decide, weighted.Champion.decide)
