"""Opening decisions and counterfactuals on seeded public boards."""
import unittest
from collections import Counter

from catanatron import Color, Game
from catanatron.models.player import SimplePlayer

from bots.opening_plan import OpeningDraft
from bots.land_strategy import LandPlan
from bots.trade_policy import PublicSeat, TradeTable


class OpeningSearch(unittest.TestCase):
    def setUp(self):
        self.game = Game([SimplePlayer(c) for c in Color], seed=4)
        self.board = self.game.state.board
        self.seats = tuple(PublicSeat(c, 0, 0) for c in self.game.state.colors)
        self.draft = OpeningDraft(self.board, self.game.state.colors[0], self.seats)

    def test_first_pick_values_the_likely_return_and_fallbacks(self):
        game = Game([SimplePlayer(c) for c in Color], seed=3)
        seats = tuple(PublicSeat(c, 0, 0) for c in game.state.colors)
        land = LandPlan(seats[0].color, [0] * 5, game.state.board,
                        TradeTable(seats, seats[0].color, initial=True), Counter())
        self.assertEqual(max(sorted(land.draft.available), key=land.site), 15)
        self.assertEqual(max(sorted(land.draft.available), key=land.opening_site), 23)
        picks = Counter(n for n, _ in land.draft.return_options(23))
        self.assertEqual(picks, {21: 5, 3: 1, 13: 1})

    def test_snake_replies_remove_an_attractive_return_pick(self):
        d = self.draft
        remaining = d.available - d.excludes[18]
        scores = d.economy.pair[18]
        immediate = max(remaining, key=lambda n: scores[n])
        self.assertEqual(immediate, 8)
        for style in d.scenarios:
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

    def test_last_pick_changes_when_rival_points_its_road_elsewhere(self):
        from bots.player import BotPlayer
        for rival_road, expected in (((10, 11), 29), ((11, 12), 20)):
            with self.subTest(rival_road=rival_road):
                game = Game([BotPlayer(c) for c in Color], seed=5)
                setup = (8, (8, 9), 18, (16, 18), 21, (16, 21), 5, (0, 5),
                         23, (22, 23), 11, rival_road, 2, (1, 2))
                for target in setup:
                    game.execute(next(a for a in game.playable_actions if a.value == target))
                choice = game.state.current_player().decide(game, game.playable_actions)
                self.assertEqual(choice.value, expected)

    def test_last_pick_trades_five_resource_coverage_for_a_working_port(self):
        from bots.player import BotPlayer
        for port_available, expected in ((True, 29), (False, 23)):
            with self.subTest(port_available=port_available):
                game = Game([BotPlayer(c) for c in Color], seed=14)
                if not port_available:
                    game.state.board.map.port_nodes[None] = (
                        game.state.board.map.port_nodes[None] - {28, 29})
                setup = (18, (16, 18), 11, (10, 11), 21, (16, 21), 8, (7, 8),
                         5, (0, 5), 15, (14, 15), 20, (0, 20))
                for target in setup:
                    game.execute(next(a for a in game.playable_actions if a.value == target))
                self.assertEqual(game.state.current_player().decide(game, game.playable_actions).value,
                                 expected)

    def test_swing_seat_has_no_intervening_rivals(self):
        for _ in range(6):
            self.game.execute(self.game.playable_actions[0])
        color = self.game.state.current_color()
        d = OpeningDraft(self.board, color, self.seats)
        node = min(d.available)
        remaining = d.available - d.excludes[node]
        self.assertEqual(d.replies(4, remaining, {**d.first, color:node}, d.scenarios[0]), remaining)
