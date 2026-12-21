"""Negotiation tests using public positions rather than personal saves."""

import unittest
from dataclasses import replace
from itertools import pairwise

from catanatron import Color, Game
from catanatron.models.enums import Action
from catanatron.models.enums import ActionType as T
from catanatron.models.player import HumanPlayer
from catanatron.serialization import state_to_json

from bots.trade_policy import PublicSeat, TradeTable
from bots.v23 import TradeExpert, TradeNormal, reviewer, shortage
from tests.test_trades import opening, set_hand, set_public_points

WOOD = (1, 0, 0, 0, 0)
SHEEP = (0, 0, 1, 0, 0)
WHEAT = (0, 0, 0, 1, 0)
RED, WHITE = Color.RED, Color.WHITE


class PriceTests(unittest.TestCase):
    def setUp(self):
        board = Game([HumanPlayer(c) for c in Color], seed=1).state.board
        for color, nodes in [
            (WHITE, (49, 22, 23, 52, 53, 24, 25)),
            (RED, (39, 17, 18, 40, 44)),
        ]:
            board.build_settlement(color, nodes[0], initial_build_phase=True)
            for edge in pairwise(nodes):
                board.build_road(color, edge)
        self.board = board
        board.player_port_resources_cache = {WHITE: set(), RED: set()}
        self.rival = PublicSeat(
            RED,
            6,
            6,
            road_length=4,
            dev_count=2,
            race_bonus=1.9,
            hand_worlds=((2, 3, 1, 0, 0),),
        )
        self.hero = PublicSeat(WHITE, 7, 2, road_length=6, has_road=True)
        self.table = TradeTable(
            (self.rival, self.hero), RED, own_points=7, bank=(12,) * 5
        )
        self.cards = (2, 0, 0, 0, 0)

    def test_price_the_award_and_recheck_brick_counter(self):
        price = reviewer(self.board, self.table, WHITE, self.cards, True)
        # A third paid road takes the award. Taking a brick back removes it.
        self.assertGreater(
            price(RED, WOOD, SHEEP), price(RED, WOOD, (0, 1, 1, 0, 0)) + 1
        )
        self.assertEqual(self.board.road_color, WHITE)

    def test_only_compatible_hands_count(self):
        rival = replace(
            self.rival, hand_worlds=self.rival.hand_worlds + ((3, 3, 0, 0, 0),) * 10
        )
        changed = replace(self.table, seats=(rival, self.hero))

        def risk(t):
            return reviewer(self.board, t, WHITE, self.cards, True)(RED, WOOD, SHEEP)

        self.assertEqual(risk(changed), risk(self.table))
        already = replace(self.rival, hand_size=7, hand_worlds=((3, 3, 1, 0, 0),))
        self.assertLess(
            risk(replace(self.table, seats=(already, self.hero))), risk(changed)
        )

    def test_converting_at_port_requires_bank_stock(self):
        cards = (0, 3, 0, 0, 0)
        self.assertEqual(shortage(cards, (1, 1, 0, 0, 0), (4, 2, 4, 4, 4), (1,) * 5), 0)
        self.assertEqual(shortage(cards, (1, 1, 0, 0, 0), (4, 2, 4, 4, 4), (0,) * 5), 1)
        self.assertEqual(shortage(cards, (1, 1, 0, 0, 0), (4, 3, 4, 4, 4), (1,) * 5), 1)

    def test_active_finish_is_preserved(self):
        active = replace(self.table, turn_color=WHITE, own_points=9)
        price = reviewer(self.board, active, WHITE, (1, 0, 0, 1, 3), True)
        self.assertEqual(price(RED, WOOD, WHEAT), 0)

    def test_quiet_payment_costs_more_than_unlocking_city(self):
        rival = replace(self.rival, hand_worlds=())
        table = replace(self.table, seats=(rival, self.hero))

        def risk(hand):
            return reviewer(self.board, table, WHITE, hand, True)(RED, WOOD, WHEAT)

        self.assertGreater(risk(WOOD), risk((1, 0, 0, 1, 3)))

    def test_discard_exposure_is_a_surcharge(self):
        price = reviewer(self.board, self.table, WHITE, (7, 0, 0, 0, 0), False)
        higher = reviewer(
            self.board,
            replace(self.table, discard_limit=8),
            WHITE,
            (7, 0, 0, 0, 0),
            False,
        )
        args = (RED, WOOD, (0, 0, 2, 0, 0))
        self.assertAlmostEqual(price(*args) - higher(*args), 0.12)


class TradeIntegrationTests(unittest.TestCase):
    def decision(self, hand, give, want, points=2):
        g = opening()
        c, hero = g.state.colors[:2]
        set_public_points(g, c, points)
        set_hand(g, c, give)
        set_hand(g, hero, hand)
        g.execute(Action(c, T.OFFER_TRADE, give + want))
        before = state_to_json(g)
        a = TradeNormal(hero).decide(g, g.playable_actions)
        self.assertEqual(a, TradeExpert(hero).decide(g, g.playable_actions))
        self.assertEqual(before, state_to_json(g))
        g.state.development_listdeck.reverse()
        self.assertEqual(a, TradeNormal(hero).decide(g, g.playable_actions))
        g.execute(a)
        return a.action_type

    def test_mutual_trade_can_be_worthwhile(self):
        self.assertEqual(
            self.decision((2, 0, 3, 1, 2), (0, 0, 0, 1, 1), (1, 0, 1, 0, 0)),
            T.ACCEPT_TRADE,
        )

    def test_do_not_surrender_a_city(self):
        self.assertNotEqual(
            self.decision((2, 0, 3, 2, 3), (1, 0, 1, 0, 0), (0, 0, 0, 1, 1)),
            T.ACCEPT_TRADE,
        )

    def test_risk_changes_the_same_price(self):
        deal = ((0, 0, 3, 0, 0), WHEAT, SHEEP)
        self.assertEqual(self.decision(*deal), T.ACCEPT_TRADE)
        self.assertNotEqual(self.decision(*deal, points=9), T.ACCEPT_TRADE)

    def test_confirm_with_safer_partner_at_same_price(self):
        g = opening()
        actor, leader, trailer, _ = g.state.colors
        set_hand(g, actor, (0, 3, 0, 0, 2))
        for c in (leader, trailer):
            set_hand(g, c, (0, 0, 0, 2, 0))
        set_public_points(g, leader, 9)
        g.execute(Action(actor, T.OFFER_TRADE, (0, 1, 0, 0, 0) + WHEAT))
        for kind in (T.ACCEPT_TRADE, T.ACCEPT_TRADE, T.REJECT_TRADE):
            g.execute(next(a for a in g.playable_actions if a.action_type == kind))
        for cls in (TradeNormal, TradeExpert):
            choice = cls(actor).decide(g, g.playable_actions)
            self.assertEqual(choice.action_type, T.CONFIRM_TRADE)
            self.assertEqual(choice.value[-1], trailer)


class ForecastTests(unittest.TestCase):
    def test_forecast_can_preserve_an_investment_without_discounting_rival_risk(self):
        from unittest.mock import patch

        g = opening()
        hero, rival = g.state.colors[:2]
        cards = (3, 1, 0, 0, 1)
        seats = (PublicSeat(hero, 2, 5), PublicSeat(rival, 2, 1, hand_worlds=(WHEAT,)))
        table = TradeTable(seats, hero, own_points=2, bank=(10,) * 5)

        def price(invest):
            return reviewer(g.state.board, table, hero, cards, True, invest=invest)(
                rival, (1, 1, 0, 0, 0), WHEAT
            )

        with patch(
            "bots.v23.RoundForecast.chance",
            side_effect=lambda hand, cost: float(hand[3] > 0),
        ):
            self.assertLess(price(True), price(False))
            self.assertGreaterEqual(price(True), 0)

    def test_incomplete_board_is_not_counted(self):
        from evaluations.v23_trades import report

        row = {"seed": 4, "swap": 0, "baseline": {}, "trial": {}, "trial_win": True}
        with self.assertRaises(ValueError):
            report([row])
        with self.assertRaises(ValueError):
            report([row, row])
        paired = report([row, dict(row, swap=1, trial_win=False)])
        self.assertEqual(
            (paired["split"], paired["trial_wins"], paired["two_sided_p"]), (1, 1, 1.0)
        )
