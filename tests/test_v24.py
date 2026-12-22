"""Exercise timing, simulated negotiation and cross-turn opportunity costs."""

import unittest
from unittest.mock import patch

from catanatron.game import is_valid_action
from catanatron.models.enums import Action
from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json

from bots.trade_policy import PublicSeat, TradeTable
from bots.v23 import reviewer
from bots.v24 import AdaptiveExpert, Negotiator, negotiation_rollout
from tests.test_trades import opening, set_hand, set_public_points


class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.g = g = opening()
        self.hero, self.left, self.right, _ = g.state.colors
        set_public_points(g, self.hero, 5)
        for c, cards in zip(
            g.state.colors,
            [(2, 3, 1, 0, 1), (0, 0, 0, 3, 0), (0, 0, 3, 0, 0), (0, 0, 0, 0, 3)],
        ):
            set_hand(g, c, cards)
        self.p = AdaptiveExpert(self.hero)
        self.offer = Action(self.hero, T.OFFER_TRADE, (0, 1, 0, 0, 0, 0, 0, 0, 1, 0))

    def test_budget_uses_public_race_and_choice_type(self):
        pair = [
            (Action(self.hero, k, None), None)
            for k in [T.END_TURN, T.BUY_DEVELOPMENT_CARD]
        ]
        routine = self.p.search_settings(self.g, pair)
        ordinary = self.p.search_settings(self.g, [(self.offer, None), pair[0]])
        set_public_points(self.g, self.left, 8)
        urgent = self.p.search_settings(self.g, pair)
        self.assertLess(routine[0], ordinary[0])
        self.assertLess(ordinary[0], urgent[0])
        self.assertEqual((routine[1], urgent[1]), (1, 2))
        self.assertEqual(urgent[0], self.p.budget)
        self.assertIs(urgent[2], negotiation_rollout)

    def test_trade_rollout_reuses_local_seats_and_cannot_recurse(self):
        branch = self.g.copy()
        branch.execute(self.offer)
        with patch(
            "bots.practice.search", side_effect=AssertionError("recursive search")
        ):
            move = negotiation_rollout(branch, {}, [self.offer], None)
            seats = tuple(branch.state.players)
            self.assertTrue(all(type(p) is Negotiator for p in seats))
            self.assertTrue(
                is_valid_action(branch.playable_actions, branch.state, move)
            )
            branch.execute(move)
            negotiation_rollout(branch, None, [self.offer], None)
            self.assertEqual(tuple(branch.state.players), seats)
        self.assertFalse(any(isinstance(p, Negotiator) for p in self.g.state.players))

    def test_real_search_preserves_game_and_ignores_deck_order(self):
        self.p.worlds = 2
        self.p.budget = float("inf")
        g = self.g
        before = state_to_json(g)
        rng = g.random.getstate()
        move = self.p.decide(g, g.playable_actions)
        self.assertEqual(self.p.last_search[0], 2)
        self.assertEqual(before, state_to_json(g))
        self.assertEqual(rng, g.random.getstate())
        g.state.development_listdeck.reverse()
        self.assertEqual(move, self.p.decide(g, g.playable_actions))

    def test_forecast_uses_responder_distance_and_caps_credit(self):
        s = self.g.state
        cards = (1, 0, 0, 0, 0)
        table = TradeTable(
            tuple(PublicSeat(c, 3, 1) for c in s.colors), self.hero, bank=(12,) * 5
        )

        def price(enable):
            return reviewer(
                s.board,
                table,
                self.right,
                cards,
                True,
                invest=True,
                forecast_replies=enable,
            )(self.hero, cards, (0, 0, 0, 1, 0))

        with patch("bots.v23.RoundForecast") as forecast:
            forecast.return_value.chance.side_effect = lambda hand, cost: float(
                hand[3] > 0
            )
            old = price(False)
            forecast.assert_not_called()
            new = price(True)
            forecast.assert_called_once_with(s.board, self.right, 2)
            self.assertGreater(old, new)
            self.assertGreaterEqual(new, 0)
            self.assertLessEqual(old - new, 0.25)

    def test_partial_deeper_search_preserves_complete_shallow_pairs(self):
        choices = [(self.offer, None), (Action(self.hero, T.END_TURN, None), None)]
        short = [[0.0, 0.0], [1.0, 2.0]]
        for deep, expected in [
            ([[0.0], [-3.0]], short),
            ([[0.0, 0.0], [-3.0, -2.0]], [[0.0, 0.0], [-3.0, -2.0]]),
        ]:
            with (
                patch("bots.v24.monotonic", side_effect=[10.0, 10.1]),
                patch("bots.v24.search", side_effect=[short, deep]) as search,
            ):
                self.assertEqual(self.p.compare(self.g, choices, 10.0), expected)
                self.assertEqual(
                    [call.args[2:4] for call in search.call_args_list], [(2, 1), (8, 2)]
                )

    def test_no_time_to_extend(self):
        choices = [(self.offer, None), (Action(self.hero, T.END_TURN, None), None)]
        short = [[0.0, 0.0], [0.5, 1.0]]
        with (
            patch("bots.v24.monotonic", side_effect=[10.0, 10.9]),
            patch("bots.v24.search", return_value=short) as search,
        ):
            self.assertEqual(self.p.compare(self.g, choices, 10.0), short)
            search.assert_called_once()

    def test_road_cache_depends_on_topology_not_cards(self):
        from bots.v20_5 import PlanningBoard
        from bots.v23 import cached_distance

        b = PlanningBoard.snapshot(self.g.state.board)
        with patch("bots.v23.capture_distance", side_effect=[None, 2, 1]) as distance:
            self.assertIsNone(cached_distance(b, self.hero, 3))
            self.assertIsNone(cached_distance(b.copy(), self.hero, 3))
            b.build_road(self.hero, next(iter(b.buildable_edges(self.hero))))
            self.assertEqual(cached_distance(b, self.hero, 3), 2)
            node = next(iter(b.buildings))
            b.buildings[node] = (self.left, "CITY")
            self.assertEqual(cached_distance(b, self.hero, 3), 1)
            self.assertEqual(distance.call_count, 3)
