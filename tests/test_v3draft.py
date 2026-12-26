from unittest import TestCase
from unittest.mock import patch

import numpy as np
from catanatron import Color, Game
from catanatron.models.player import Player

from evaluations.goal_v3draft import (Candidate, Frozen, CITY, DICE, T, board_data,
                                       funding, hands, options, utility)
from evaluations.goal_v3draft_audit import profile, reach


class DraftTests(TestCase):
    def test_synchronized_payouts_startup_and_seat_order(self):
        pay = np.zeros((13, 3, 5), dtype=np.int16)
        pay[6, 0, 4] = pay[6, 1, 3] = pay[8, 2, 3] = 1
        dice = np.array([[6, 8, 7, 7]])
        first = hands(pay, 0, [1, 2], 0, dice)
        self.assertEqual(first.tolist(), [[[[0, 0, 0, 2, 1], [0, 0, 0, 1, 1]]]])
        np.testing.assert_array_equal(hands(pay, 0, [1, 2], 1, dice)[0, 0, :, 3], [2, 2])

    def test_ports_export_only_surplus(self):
        h = np.array([[2, 0, 0, 2, 2], [0, 0, 0, 2, 3], [0, 0, 0, 3, 2]])
        direct, ready, _ = funding(h, np.array([2, 4, 4, 2, 4]), CITY)
        self.assertEqual(direct.tolist(), [False, True, False])
        self.assertEqual(ready.tolist(), [True, True, False])

    def test_scarce_missing_card_reduces_partial_credit(self):
        h = np.broadcast_to([0, 0, 0, 2, 2], (1, 4, 1, 5))
        prices = np.full((1, 5), 4)
        self.assertGreater(utility(h, prices, np.ones(5))[0],
                           utility(h, prices, [1, 1, 1, 1, 2])[0])
        self.assertFalse(DICE.flags.writeable)
        self.assertEqual(profile(dict(wood=7, wheat=2, sheep=2)), (True, True))

    def test_setup_only_deterministic_and_held_out_dice_never_used(self):
        game = Game([Player(c) for c in Color], seed=129)
        for i in range(16):
            hero = game.state.current_color()
            acts = game.playable_actions
            base = Frozen(hero).decide(game, acts)
            chosen = Candidate(hero).decide(game, acts)
            self.assertIn(chosen, acts)
            if acts[0].action_type == T.BUILD_SETTLEMENT and i >= 8:
                scores = options(game.state, hero, acts, ablate=True)
                self.assertEqual(max(scores, key=lambda row: row[1])[0], base)
                self.assertEqual(max(scores, key=lambda row: row[2])[0], chosen)
                b = game.state.board
                first, = [n for n, (c, _) in b.buildings.items() if c == hero]
                payouts, _, _ = board_data(b, hero)
                self.assertEqual(payouts[:, first].sum(),
                                 sum(bool(t.resource) for t in b.map.adjacent_tiles[first]))
                metrics = reach(b, hero, first, [chosen.value], 0, np.full((1, 16), 7))
                self.assertEqual(metrics[0, 0], 0.)
                self.assertEqual(Candidate(hero).decide(game, acts), chosen)
            else:
                self.assertEqual(base, chosen)
            game.execute(chosen)
        with patch.object(Frozen, 'decide', return_value=game.playable_actions[0]) as call:
            Candidate(game.state.current_color()).decide(game, game.playable_actions)
            call.assert_called_once()
