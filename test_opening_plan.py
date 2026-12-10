"""Opening decisions and counterfactuals on seeded public boards."""
import unittest
from collections import Counter

from catanatron import Color, Game
from catanatron.models.player import SimplePlayer

from opening_plan import OpeningDraft
from land_strategy import LandPlan
from trade_policy import PublicSeat, TradeTable


class OpeningSearch(unittest.TestCase):
    def setUp(self):
        self.game = Game([SimplePlayer(c) for c in Color], seed=4)
        self.board = self.game.state.board
        self.seats = tuple(PublicSeat(c, 0, 0) for c in self.game.state.colors)
        self.draft = OpeningDraft(self.board, self.game.state.colors[0], self.seats)

    def test_reliable_wheat_and_sheep_pair_beats_a_third_wheat_hex(self):
        game = Game([SimplePlayer(c) for c in Color], seed=2)
        seats = tuple(PublicSeat(c, 0, 0) for c in game.state.colors)
        land = LandPlan(seats[0].color, [0] * 5, game.state.board,
                        TradeTable(seats, seats[0].color, initial=True), Counter())
        self.assertEqual(max(sorted(land.draft.available), key=land.site), 19)
        self.assertEqual(max(sorted(land.draft.available), key=land.opening_site), 21)

    def test_snake_replies_remove_an_attractive_return_pick(self):
        d = self.draft
        remaining = d.available - d.excludes[18]
        scores = d.economy.pair[18]
        immediate = max(remaining, key=lambda n: scores[n])
        self.assertEqual(immediate, 8)
        for style in range(len(d.economy.styles)):
            after = d.replies(1, remaining, {d.color: 18}, style)
            self.assertNotIn(immediate, after)
            self.assertTrue(after < remaining)
        self.assertEqual(self.board.buildings, {})

    def test_second_settlement_payout_makes_order_matter(self):
        # Both orders own the same terrain. Only the second draws free cards.
        d = self.draft
        self.assertGreater(d.economy.pair[8, 0], d.economy.pair[0, 8])

    def test_turn_order_changes_early_build_readiness(self):
        economy = self.draft.economy
        first = economy.early_build_readiness(18, 0, 4)
        fourth = economy.early_build_readiness(18, 3, 4)
        # The fourth drafter sees three more dice rolls by its first turn.
        self.assertGreater(fourth[8], first[8])
        self.assertTrue((fourth >= first - 1e-12).all())

    def test_swing_seat_has_no_intervening_rivals(self):
        for _ in range(6):
            self.game.execute(self.game.playable_actions[0])
        color = self.game.state.current_color()
        d = OpeningDraft(self.board, color, self.seats)
        node = min(d.available)
        remaining = d.available - d.excludes[node]
        self.assertEqual(d.replies(4, remaining, {**d.first, color:node}, 0), remaining)
