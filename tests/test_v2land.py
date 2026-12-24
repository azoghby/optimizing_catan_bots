"""Regression checks for the Auction second-settlement experiment."""
from random import getstate
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from evaluations.goal_auction import Candidate as Auction
from evaluations.goal_v2land import Candidate, return_adjustment
from tests.test_opening_races import replay_setup


class ReturnSettlementTest(TestCase):
    def test_shared_hex_and_shared_roll_differ_even_for_same_resource(self):
        ore = SimpleNamespace(id=1, number=6, resource="ORE")
        other = SimpleNamespace(id=2, number=6, resource="ORE")
        first = (ore,)
        blocked = return_adjustment(first, (ore,))
        burst = return_adjustment(first, (other,))
        # Two ore tiles can pay at once, but a single robber can block only one.
        self.assertLess(blocked, burst)
        self.assertGreater(return_adjustment(first, (other, ore)), blocked)

    def test_return_pick_avoids_putting_both_homes_on_the_nine_ore(self):
        game = replay_setup(1, [15, (15, 17), 16, (16, 21), 22, (22, 23),
                                8, (7, 8), 13, (12, 13)])
        s = game.state
        hero = s.current_color()
        self.assertEqual(Auction(hero).decide(game, game.playable_actions).value, 0)
        public = SimpleNamespace(board=s.board, colors=s.colors, is_initial_build_phase=True)
        view = SimpleNamespace(state=public, vps_to_win=10)
        before = getstate()
        move = Candidate(hero).decide(view, game.playable_actions)
        self.assertEqual(getstate(), before)
        self.assertEqual(move.value, 3)
        self.assertIn(move, game.playable_actions)
        self.assertEqual(move, Candidate(hero).decide(game, game.playable_actions))
        tiles = s.board.map.adjacent_tiles
        self.assertTrue(set(tiles[22]).intersection(tiles[0]))
        self.assertFalse(set(tiles[22]).intersection(tiles[move.value]))

    def test_three_immediate_cards_can_beat_two_on_the_coast(self):
        game = replay_setup(14, [18, (17, 18), 21, (19, 21), 11, (10, 11),
                                 8, (8, 9), 5, (0, 5), 20, (0, 20), 15, (14, 15)])
        hero = game.state.current_color()
        prior = Auction(hero).decide(game, game.playable_actions)
        chosen = Candidate(hero).decide(game, game.playable_actions)
        tiles = game.state.board.map.adjacent_tiles
        self.assertEqual(sum(bool(t.resource) for t in tiles[prior.value]), 2)
        self.assertEqual(sum(bool(t.resource) for t in tiles[chosen.value]), 3)

    def test_other_placement_decisions_stay_with_auction(self):
        for steps in ([], [15], [15, (15, 17), 16, (16, 21), 22, (22, 23), 8]):
            game = replay_setup(1, steps)
            with patch.object(Auction, "decide", return_value=game.playable_actions[0]) as base:
                Candidate(game.state.current_color()).decide(game, game.playable_actions)
                base.assert_called_once_with(game, game.playable_actions)
