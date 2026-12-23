"""OpenHex public-bank tactics, including full action sequences after a reload."""

import unittest

from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import player_key

from bots.trade_policy import PublicSeat, TradeTable
from evaluations.goal_tactics import Candidate, public_pool
from .test_trades import opening, set_hand, set_public_points


class OpenHexTactics(unittest.TestCase):
    def position(self, points, hand, rivals, *, port=False, chain=False):
        game = opening()
        state = game.state
        hero = state.current_color()
        if chain:
            for edge in ((0, 20), (19, 20)):
                set_hand(game, hero, (1, 1, 0, 0, 0))
                game.execute(Action(hero, T.BUILD_ROAD, edge))
        if port:
            state.board.player_port_resources_cache[hero] = {"SHEEP"}
        set_public_points(game, hero, points)
        for suffix in ("IN_HAND", "OWNED_AT_START"):
            state.player_state[f"{player_key(state, hero)}_MONOPOLY_{suffix}"] = 1
        state.development_listdeck.remove("MONOPOLY")
        for player, cards in zip(state.colors, (hand, *rivals), strict=True):
            set_hand(game, player, cards)
        return game

    def finish(self, game, target, sequence):
        hero = game.state.current_color()
        for i, kind in enumerate(sequence):
            action = Candidate(hero).decide(game, game.playable_actions)
            self.assertEqual(action.action_type, kind)
            if not i:
                self.assertEqual(action.value, target)
            game.execute(action)
        self.assertEqual(game.winning_color(), hero)

    def test_city_from_three_port_exchanges(self):
        game = self.position(
            9, (0, 0, 0, 1, 1),
            ((0, 0, 0, 1, 0), (0, 0, 3, 0, 0), (0, 0, 3, 0, 0)),
            port=True,
        )
        self.finish(game, "SHEEP", [T.PLAY_MONOPOLY] + [T.MARITIME_TRADE] * 3 + [T.BUILD_CITY])

    def test_two_brick_win_before_six_ore_regardless_of_hidden_owners(self):
        for a, b in ((1, 1), (2, 0), (0, 2)):
            with self.subTest(a=a):
                game = self.position(
                    8, (2, 0, 0, 0, 0),
                    ((0, 0, 0, 1, 0), (0, a, 0, 0, 5-a), (0, b, 0, 0, 3-b)),
                    chain=True,
                )
                self.finish(game, "BRICK", [T.PLAY_MONOPOLY, T.BUILD_ROAD, T.BUILD_ROAD])

    def test_count_only_rivals_cards_and_require_consistency(self):
        hero, other = opening().state.colors[:2]
        seats = (PublicSeat(hero, 5, 3), PublicSeat(other, 7, 2))
        table = TradeTable(seats, hero, bank=(19, 19, 19, 17, 16))
        self.assertEqual(public_pool(hero, (0, 0, 0, 0, 3), table), (0, 0, 0, 2, 0))
        self.assertIsNone(public_pool(hero, (0, 0, 0, 0, 1), table))
        self.assertIsNone(public_pool(hero, (1, 0, 0, 0, 2), table))
