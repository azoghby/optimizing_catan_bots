"""Matched spending paths and decisions on a seeded four-seat board."""
import unittest

import numpy as np
from catanatron.models.enums import ActionType as T
from catanatron.state_functions import player_key

from bots.v18 import BotPlayer as Challenger
from bots.v18_plan import BotPlayer, city_windows, reserve_city
from .test_trades import opening, set_hand, set_public_points


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.color = self.game.state.current_color()
        set_hand(self.game, self.color, (0, 0, 1, 2, 1))
        self.buy = next(a for a in self.game.playable_actions if a.action_type == T.BUY_DEVELOPMENT_CARD)

    def test_second_turn_preserves_ore_after_failed_trade(self):
        game = self.game
        incumbent = Challenger(self.color)
        before = incumbent.decide(game, game.playable_actions)
        if before.action_type == T.OFFER_TRADE:
            game.execute(before)
            for _ in range(3):
                game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
        self.assertEqual(incumbent.decide(game, game.playable_actions), self.buy)
        rng = game.random.getstate()
        move = BotPlayer(self.color).decide(game, game.playable_actions)
        self.assertEqual(game.random.getstate(), rng)
        self.assertEqual(move.action_type, T.END_TURN)
        game.execute(move)

    def test_discard_breaks_only_unfinished_plans(self):
        hand = np.array([0, 0, 1, 2, 1])
        income = np.zeros((3, 8, 5), dtype=int)
        income[0, 2:, 4] = 2
        income[1, 6:, 4] = 2
        income[2, 1:, 4] = 2
        income[:, 1:, 0] = 2
        rolls = np.full((3, 8), 5)
        rolls[0, 5] = 7  # City already paid for on the first turn.
        rolls[2, 2] = 7  # Discard before the first opportunity.
        self.assertEqual(city_windows(hand, income, rolls, np.full(5, 4), 7), (1/3, 1/3))

    def test_two_for_one_port_matters(self):
        hand = np.array([2, 0, 1, 2, 2])
        income = np.zeros((1, 8, 5), dtype=int)
        rolls = np.full((1, 8), 6)
        self.assertEqual(city_windows(hand, income, rolls, [2,4,4,4,4], 7), (1, 0))
        self.assertEqual(city_windows(hand, income, rolls, [4,4,4,4,4], 7), (0, 0))

    def test_endgame_and_immediate_build_preserved(self):
        game = self.game
        set_public_points(game, self.color, 9)
        self.assertEqual(reserve_city(game, game.playable_actions, self.buy), self.buy)
        set_hand(game, self.color, (0, 0, 1, 2, 3))
        move = BotPlayer(self.color).decide(game, game.playable_actions)
        self.assertEqual(move.action_type, T.BUILD_CITY)
        game.execute(move)
        self.assertEqual(game.winning_color(), self.color)

    def test_unseen_cards_do_not_change_plan(self):
        game = self.game
        choice = reserve_city(game, game.playable_actions, self.buy)
        rival = game.state.colors[1]
        set_hand(game, rival, (0, 0, 0, 0, 5))
        key = player_key(game.state, rival)
        game.state.player_state[f"{key}_ACTUAL_VICTORY_POINTS"] = 9
        game.state.development_listdeck.reverse()
        self.assertEqual(reserve_city(game, game.playable_actions, self.buy), choice)
        set_public_points(game, rival, 8)
        self.assertEqual(reserve_city(game, game.playable_actions, self.buy), self.buy)
