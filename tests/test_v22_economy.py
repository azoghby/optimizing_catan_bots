"""Public market and opening tests with legal Catanatron actions."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionRecord
from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json
from catanatron.state_functions import get_player_freqdeck

from bots.v22_economy import market_power, negotiate, opening, pair_security
from browser.engine import Normal

from .test_trades import opening as fixture
from .test_trades import set_hand, set_public_points

WOOD = (1, 0, 0, 0, 0)
BRICK = (0, 1, 0, 0, 0)
TWO_BRICK = (0, 2, 0, 0, 0)
EMPTY = (0, 0, 0, 0, 0)


class OpeningTests(unittest.TestCase):
    def test_single_robber_can_cut_both_sites(self):
        from collections import namedtuple

        Tile = namedtuple("Tile", "resource number index")
        shared, alternate = Tile("ORE", 6, 1), Tile("ORE", 6, 2)
        terrain = SimpleNamespace(
            adjacent_tiles={0: [shared], 1: [shared], 2: [alternate]}
        )
        self.assertEqual(pair_security(terrain, 0, 1), 0.0)
        self.assertAlmostEqual(pair_security(terrain, 0, 2), 5 / 36)

    def test_legal_snake_placements_without_mutation(self):
        changed = set()
        for seed in (0, 2, 4):
            game = Game([Normal(c) for c in Color], seed=seed)
            while game.state.is_initial_build_phase:
                actions = game.playable_actions
                base = game.state.current_player().decide(game, actions)
                before = state_to_json(game)
                selected = opening(game, actions, base)
                self.assertIn(selected, actions)
                self.assertEqual(before, state_to_json(game))
                if selected != base:
                    changed.add(base.action_type)
                game.execute(selected)
        self.assertEqual(changed, {T.BUILD_SETTLEMENT, T.BUILD_ROAD})


class MarketTests(unittest.TestCase):
    def setUp(self):
        self.game = fixture()
        self.state = self.game.state
        self.actor, self.partner, self.other, self.last = self.state.colors
        for c in self.state.colors:
            set_hand(self.game, c, EMPTY)
        self.rates = {c: [0.0] * 5 for c in self.state.colors}
        mock = patch("bots.v22_economy.production_rates", return_value=self.rates)
        mock.start()
        self.addCleanup(mock.stop)

    def respond(self, hand=BRICK, proposer=(2, 0, 0, 0, 0)):
        self.rates[self.partner][1] = 5 / 36
        set_hand(self.game, self.actor, proposer)
        set_hand(self.game, self.partner, hand)
        self.game.execute(Action(self.actor, T.OFFER_TRADE, WOOD + BRICK))
        return next(
            a for a in self.game.playable_actions if a.action_type == T.ACCEPT_TRADE
        )

    def test_reprice_to_an_affordable_counter_and_keep_rival_hands_hidden(self):
        accept = self.respond(proposer=(2, 0, 1, 0, 0))
        set_hand(self.game, self.other, (0, 0, 2, 0, 0))
        counter = negotiate(self.game, self.game.playable_actions, accept, "road")
        self.assertEqual(
            counter, Action(self.partner, T.COUNTER_TRADE, (2, 0, 0, 0, 0) + BRICK)
        )
        self.assertTrue(
            is_valid_action(self.game.playable_actions, self.state, counter)
        )
        # Same public supply and seat counts, but now Blue holds just one wood.
        set_hand(self.game, self.actor, (1, 0, 2, 0, 0))
        set_hand(self.game, self.other, (1, 0, 1, 0, 0))
        self.assertEqual(
            negotiate(self.game, self.game.playable_actions, accept, "road"), counter
        )

    def test_competition_and_inventory_reduce_pricing_power(self):
        accept = self.respond()

        def strength():
            return market_power(
                self.state,
                self.partner,
                get_player_freqdeck(self.state, self.partner),
                1,
            )

        single = strength()
        self.state.action_records.append(
            ActionRecord(Action(self.actor, T.OFFER_TRADE, WOOD + BRICK), None)
        )
        self.assertEqual(single, strength())
        self.state.action_records.append(
            ActionRecord(Action(self.other, T.OFFER_TRADE, WOOD + BRICK), None)
        )
        self.assertGreater(strength(), single)
        set_hand(self.game, self.other, (0, 3, 0, 0, 0))
        self.assertLess(strength(), single)
        self.rates[self.last][1] = 7 / 36
        self.assertEqual(
            negotiate(self.game, self.game.playable_actions, accept, "road"), accept
        )

    def test_keep_a_deal_that_completes_a_build(self):
        self.rates[self.partner][3] = 5 / 36
        set_hand(self.game, self.actor, (0, 0, 2, 0, 0))
        set_hand(self.game, self.partner, (0, 0, 0, 2, 1))
        self.game.execute(
            Action(self.actor, T.OFFER_TRADE, (0, 0, 1, 0, 0, 0, 0, 0, 1, 0))
        )
        accept = next(
            a for a in self.game.playable_actions if a.action_type == T.ACCEPT_TRADE
        )
        self.assertEqual(
            negotiate(self.game, self.game.playable_actions, accept, "development"),
            accept,
        )

    def test_port_backstop_and_insufficient_public_supply(self):
        accept = self.respond(proposer=(1, 0, 1, 0, 0))
        self.assertEqual(
            negotiate(self.game, self.game.playable_actions, accept, "road"), accept
        )
        set_hand(self.game, self.actor, (2, 0, 0, 0, 0))
        self.state.board.player_port_resources_cache[self.actor] = {"WOOD"}
        self.assertEqual(
            negotiate(self.game, self.game.playable_actions, accept, "road"), accept
        )

    def test_open_firm_then_allow_price_concessions_and_preserve_own_finish(self):
        self.rates[self.actor][1] = 5 / 36
        set_hand(self.game, self.actor, TWO_BRICK)
        set_hand(self.game, self.partner, WOOD)
        initial = Action(self.actor, T.OFFER_TRADE, TWO_BRICK + WOOD)
        revised = negotiate(self.game, self.game.playable_actions, initial, "road")
        self.assertEqual(revised.value, BRICK + WOOD)
        self.assertTrue(
            is_valid_action(self.game.playable_actions, self.state, revised)
        )
        set_public_points(self.game, self.actor, 6)
        self.assertEqual(
            negotiate(self.game, self.game.playable_actions, initial, "road"), initial
        )
        set_public_points(self.game, self.actor, 3)
        self.game.execute(revised)
        for _ in range(3):
            self.game.execute(
                next(
                    a
                    for a in self.game.playable_actions
                    if a.action_type == T.REJECT_TRADE
                )
            )
        self.assertEqual(self.state.current_color(), self.actor)
        self.assertEqual(
            negotiate(self.game, self.game.playable_actions, initial, "road"), initial
        )
