from types import SimpleNamespace
from unittest import TestCase

import numpy as np

from evaluations.goal_v3race import arrivals, choose, expected, race


class RaceTests(TestCase):
    def test_starting_grant_port_and_own_turn(self):
        economy = SimpleNamespace(futures=np.zeros((2, 16, 2, 5), int),
                                  starting=np.array([[0]*5, [1, 1, 1, 0, 0]]),
                                  port_rates=np.full((2, 5), 4))
        economy.futures[:, 2:, 0, :] = (1, 1, 0, 0, 2)
        economy.port_rates[0, 4] = 2
        self.assertEqual(arrivals(economy, 0, 1, 1).tolist(), [6, 6])
        self.assertEqual(arrivals(economy, 0, 1, 2).tolist(), [3, 3])
        self.assertEqual(arrivals(economy, 0, 1, 1, 2).tolist(), [17, 17])
        self.assertEqual(arrivals(economy, 1, 0, 1).tolist(), [17, 17])

    def test_adjacent_block_and_two_road_fallback(self):
        draft = SimpleNamespace(excludes={1: {1, 2}})
        def value(later, alternate=4):
            rival = (np.array([4, 4, 4]), {2, 3}, np.full(3, later), {4})
            score = race(draft, {1}, {1: 6., 2: 8., 3: alternate, 4: 7.},
                         np.array([1, 5, 17]), [rival])
            return score[1]
        self.assertAlmostEqual(value(17), (6+2)/3)
        self.assertAlmostEqual(value(8), (6+.5)/3)
        self.assertAlmostEqual(value(17, 8), 4.)

    def test_require_competition_and_unique_better_move(self):
        free = {'old': 4., 'a': 4., 'b': 4.}
        contest = dict(free, a=5.)
        self.assertEqual(choose('old', free, contest), 'a')
        self.assertEqual(choose('old', contest, contest), 'old')
        self.assertEqual(choose('old', free, dict(contest, b=5.)), 'old')
        self.assertEqual(choose('old', dict(free, a=2.), contest), 'old')

    def test_more_expensive_fallback_only_credits_the_increment(self):
        routes = ({1}, {2}, {3})
        scores = {1: 4, 2: 8, 3: 10}
        self.assertAlmostEqual(expected(routes, (1, .5, .25), scores), 6.5)
        self.assertAlmostEqual(expected(routes, (1, .5, .25), scores, {2}), 5.5)

    def test_archived_second_road_trigger_rotates_with_board(self):
        from evaluations.goal_v3race import Candidate, Frozen, opening
        from evaluations.r_elite import project_setup
        from evaluations.hexbridge.position import point

        trace = []
        for player, home, tip in (
            ('red', (2, -1, 0), (2, -1, 1)), ('blue', (-1, 2, 0), (-1, 2, 1)),
            ('white', (1, -1, 2), (1, -1, 1)), ('orange', (2, 0, -1), (2, 1, -1)),
            ('orange', (-2, 2, 1), (-2, 3, 1)), ('white', (-1, 1, 1), (0, 1, 1)),
            ('blue', (0, 1, 0), (0, 1, 1)), ('red', (0, 0, 2), (0, -1, 2)),
        ):
            trace.append([0, player, dict(type='placeInitialSettlement', vertex=point(home))])
            trace.append([0, player, dict(type='placeInitialRoad', edge=[point(home), point(tip)])])
        game = dict(seed=131006240, trace=trace,
                    board_id='ac793a1e34196176179602f9215a8fee80b384296b859fb3b7093515fc9abd9d')
        for rotated, expected_edge in [(False, (5, 16)), (True, (3, 12))]:
            for i, (position, actual) in enumerate(project_setup(opening(game, rotated))):
                if i not in (0, 1, 14, 15):
                    continue
                actions = position.playable_actions
                base = Frozen(actual.color).decide(position, actions)
                chosen = Candidate(actual.color).decide(position, actions)
                self.assertIn(chosen, actions)
                if i == 15:
                    self.assertEqual(base, actual)
                    self.assertEqual(chosen.value, expected_edge)
                else:
                    self.assertEqual(chosen, base)
