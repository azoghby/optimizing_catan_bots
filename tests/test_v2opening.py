"""Auction's market projection must respect public information and resource budgets."""

from random import getstate
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from catanatron import Color, Game

from bots.land_strategy import CITY
from bots.trade_policy import PublicSeat
from evaluations.goal_auction import Candidate as Auction
from evaluations.goal_v2opening import Candidate, MarketDraft, readiness
from tests.test_opening_races import replay_setup


def draft_for(game):
    state = game.state
    return MarketDraft(state.board, state.current_color(),
                       tuple(PublicSeat(c, 0, 0) for c in state.colors))


class MarketOpeningTest(TestCase):
    def test_trade_needs_one_rival_on_both_sides(self):
        # One ore short of a city, with an extra wood. The first table has
        # spare ore and a buyer for wood, but they are two different seats.
        hand = np.array([1, 0, 0, 2, 2])
        seller = [1, 1, 1, 1, 2]
        buyer = [0, 1, 1, 1, 1]
        match = [0, 1, 1, 1, 2]
        rivals = np.array([[seller, buyer], [seller, match], [match, match]])
        np.testing.assert_allclose(readiness(hand, rivals, 4, CITY), [0., .55, .70])

    def test_bank_and_domestic_trade_cannot_spend_same_wood(self):
        rivals = np.array([[0, 0, 0, 0, 3]])
        port = np.array([2, 4, 4, 4, 4])
        # Two ore short. The second hand can port twice. Only the third
        # has wood left after one port sale to fund the final domestic trade.
        hands = np.array([[2, 0, 0, 2, 1], [4, 0, 0, 2, 1], [3, 0, 0, 2, 1]])
        np.testing.assert_allclose(readiness(hands, rivals, port, CITY), [0., 1., .55])

    def test_fresh_public_board_only_and_no_game_randomness(self):
        game = replay_setup(2, [18])
        state = game.state
        public = SimpleNamespace(board=state.board, colors=state.colors, is_initial_build_phase=True)
        view = SimpleNamespace(state=public, vps_to_win=10)
        player = Candidate(state.current_color())
        before = getstate()
        action = player.decide(view, game.playable_actions)
        self.assertEqual(getstate(), before)
        self.assertEqual(action, player.decide(game, game.playable_actions))
        self.assertEqual(action.value, (17, 18))

    def test_free_road_direction_and_consumed_sites(self):
        game = replay_setup(91, [15, (15, 17), 22, (20, 22), 16, (16, 18), 8, (7, 8),
                                 12, (11, 12), 39, (38, 39), 10, (9, 10), 0])
        draft = draft_for(game)
        self.assertEqual(draft.paths(0, (0, 1)), {2, 6})
        self.assertEqual(draft.paths(0, (0, 5)), set())
        self.assertEqual(draft.growth(15, 0, set(), (0, 1)), 0.)
        self.assertGreater(draft.growth(15, 0, {6}, (0, 1)), 0.)

    def test_full_draft_and_auction_fallback(self):
        game = Game([Candidate(c) for c in Color], seed=42)
        for i in range(16):
            player = Candidate(game.state.current_color())
            move = player.decide(game, game.playable_actions)
            self.assertIn(move, game.playable_actions)
            draft = draft_for(game)
            for style in draft.scenarios:
                seq, remaining = draft.complete(move.value if i % 2 == 0 else None, style)
                self.assertEqual(seq[:i // 2 + 1], draft.known if i % 2 else draft.known + (move.value,))
                self.assertEqual(len(set(seq)), 8)
                legal = draft.available
                for n in seq[len(draft.known):]:
                    self.assertIn(n, legal)
                    legal = legal - draft.excludes[n]
                self.assertEqual(legal, remaining)
            game.execute(move)
        self.assertFalse(game.state.is_initial_build_phase)
        with patch.object(Auction, "decide", return_value=game.playable_actions[0]) as base:
            Candidate(game.state.current_color()).decide(game, game.playable_actions)
            base.assert_called_once_with(game, game.playable_actions)
