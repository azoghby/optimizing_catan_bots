from dataclasses import replace
from datetime import datetime
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from evaluations import v3_style as style
from tests.test_opening_races import replay_setup


class StyleTest(TestCase):
    def test_horizon_and_order(self):
        end = {'type': 'turnEnded'}
        road = {'type': 'roadBuilt', 'player': 'red'}
        house = dict(road, type='settlementBuilt')
        dev = dict(road, type='devCardBought')
        events = [dict(road, type='setupSettlementPlaced'), dict(house, player='blue'),
                  road, dev, dev] + [end] * 23 + [house, end, dev]
        self.assertEqual(style.labels(events, 'red'), (0, (2, 0, 1), True, 6))
        self.assertEqual(style.labels(events, 'orange'), (3, (0, 0, 0), False, None))
        self.assertEqual(style.labels([dict(road, type='freeRoadPlaced'), dev, road] + [end] * 24,
                                      'red'), (0, (1, 0, 0), False, None))
        with self.assertRaises(ValueError):
            style.labels(events[:-2], 'red')

    def test_hidden_cards_and_future_never_reach_features(self):
        game = replay_setup(7, [])
        while game.state.is_initial_build_phase:
            game.execute(game.playable_actions[0])
        order = [c.name.lower() for c in game.state.colors]
        draft = [{'type': 'setupSettlementPlaced'}, {'type': 'setupRoadPlaced'}] * 8
        replay = dict(board={}, turnOrder=order, events=draft, winnerBotId='before')
        with patch.object(style, 'project_setup', return_value=[(game, None)] * 16) as project:
            x = style.opening(replay)
            after = dict(replay, events=draft + [dict(type='devCardBought', card='VP')],
                         winnerBotId='after', hands={'red': {'ore': 10}})
            self.assertEqual(x, style.opening(after))
            project.assert_called_with(dict(events=draft, board={}, turnOrder=order))
        self.assertEqual(set(x), set(order))
        self.assertTrue(all(len(v) == 16 for v in x.values()))

    def test_disjoint_and_no_label_leakage(self):
        a = style.Row('a', 'x', datetime(2026, 12, 20), 'A', '1', (2, 0), 0, (1, 0, 0), False, None)
        b = style.Row('b', 'y', datetime(2026, 12, 25), 'B', '2', (1, 0), 2, (0, 0, 1), True, 3)
        for field in ('game', 'board', 'at', 'name', 'bot'):
            with self.assertRaises(ValueError):
                style.check_split([a], [replace(b, **{field: getattr(a, field)})])
        p, prior = style.predict([a], [b, replace(b, first=0, totals=(1, 0, 0), growth_turn=None)])
        self.assertTrue(np.all(p > 0))
        np.testing.assert_allclose(p.sum(axis=1), 1)
        np.testing.assert_allclose(p[0], p[1])
        self.assertAlmostEqual(prior.sum(), 1)
        draws = style.residuals([b, replace(b, first=0)], p, np.random.default_rng(7), 10)
        np.testing.assert_allclose(draws + p[0], np.tile([.5, 0, .5, 0], (10, 1)))
