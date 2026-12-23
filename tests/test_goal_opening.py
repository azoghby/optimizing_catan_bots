"""Decision checks for the experimental OpenHex opening policy."""

from unittest import TestCase
from unittest.mock import patch

import numpy as np
from catanatron import Color, Game

from bots.practice import Expert
from evaluations.goal_opening import Candidate, usable_income
from tests.test_opening_races import replay_setup


class OpeningPortfolio(TestCase):
    def test_port_only_helps_when_it_can_export(self):
        income = np.array([9, 0, 3, 4, 4]) / 36
        bank = usable_income(income, np.full(5, 4))
        wood = usable_income(income, np.array([2, 4, 4, 4, 4]))
        brick = usable_income(income, np.array([4, 2, 4, 4, 4]))
        self.assertGreater(wood, bank)
        self.assertAlmostEqual(brick, bank)
        self.assertLess(wood, 20)  # Porting still consumes surplus.

    def test_return_completes_five_resources(self):
        game = replay_setup(91, [15, (15, 17), 22, (20, 22), 16, (16, 18), 8, (7, 8),
                                 12, (11, 12), 39, (38, 39), 10, (9, 10)])
        # Home 15 supplies wood, ore and wheat. Site 0 duplicates wood,
        # while 6 covers both sheep and brick and opens a one-road route.
        hero = Candidate(game.state.current_color())
        pick = hero.decide(game, game.playable_actions)
        self.assertEqual(pick.value, 6)
        game.execute(pick)
        self.assertEqual(hero.decide(game, game.playable_actions).value, (1, 6))

    def test_road_favors_the_ore_and_sheep_destination(self):
        game = replay_setup(1, [16, (16, 21), 15, (15, 17), 22, (22, 23), 8, (7, 8),
                                13, (13, 14), 3])
        hero = Candidate(game.state.current_color())
        # Site 1 pays ore, wood and sheep. Site 11 repeats sheep and wood.
        self.assertEqual(hero.decide(game, game.playable_actions).value, (2, 3))

    def test_fresh_player_per_action_and_normal_play_fallback(self):
        game = Game([Candidate(c) for c in Color], seed=7)
        for _ in range(16):
            hero = Candidate(game.state.current_color())
            move = hero.decide(game, game.playable_actions)
            self.assertIn(move, game.playable_actions)
            game.execute(move)
        self.assertFalse(game.state.is_initial_build_phase)
        with patch.object(Expert, "decide", return_value=game.playable_actions[0]) as base:
            Candidate(game.state.current_color()).decide(game, game.playable_actions)
            base.assert_called_once_with(game, game.playable_actions)
