"""Exercise Expert's actual search boundary around V23 domestic negotiation."""

import json
import unittest
from unittest.mock import patch

from catanatron.game import is_valid_action
from catanatron.models.enums import Action
from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json, web_view

from bots.practice import Expert
from bots.v20 import select
from bots.v23 import InvestmentExpert, TradeExpert
from tests.test_trades import opening, set_hand, set_public_points


class ExpertTradeSearchTests(unittest.TestCase):
    def setUp(self):
        # A real decision between giving a brick for wheat, a road and a pass.
        self.game = g = opening()
        self.hero, self.left, self.right, other = g.state.colors
        set_public_points(g, self.hero, 5)
        set_hand(g, self.hero, (2, 3, 1, 0, 1))
        set_hand(g, self.left, (0, 0, 0, 3, 0))
        set_hand(g, self.right, (0, 0, 3, 0, 0))
        set_hand(g, other, (0, 0, 0, 0, 3))

    def test_candidate_keeps_published_expert_limits(self):
        for policy in (TradeExpert, InvestmentExpert):
            self.assertEqual(
                (policy.budget, policy.worlds, policy.rounds),
                (Expert.budget, Expert.worlds, Expert.rounds),
            )

    def test_real_offer_search_does_not_peek_or_modify_live_state(self):
        g = self.game

        def trial():
            p = TradeExpert(self.hero)
            p.budget = float("inf")
            p.worlds = 2
            before = json.dumps(state_to_json(g), sort_keys=True)
            rng = g.random.getstate()
            seats = tuple(g.state.players)
            with patch("bots.practice.select", wraps=select) as selection:
                move = p.decide(g, g.playable_actions)
            self.assertEqual(p.last_search[0], 2)
            self.assertTrue(is_valid_action(g.playable_actions, g.state, move))
            self.assertEqual(before, json.dumps(state_to_json(g), sort_keys=True))
            self.assertEqual(seats, tuple(g.state.players))
            self.assertEqual(rng, g.random.getstate())
            return move, selection.call_args.args[0]

        visible = web_view(g, self.hero)
        result = trial()
        set_hand(g, self.left, (0, 0, 3, 0, 0))
        set_hand(g, self.right, (0, 0, 0, 3, 0))
        g.state.development_listdeck.reverse()
        self.assertEqual(visible, web_view(g, self.hero))
        self.assertEqual(result, trial())

    def test_partial_world_cannot_displace_reviewed_offer(self):
        g = self.game
        p = TradeExpert(self.hero)
        p.budget = 0
        base = p.decide(g, g.playable_actions)
        self.assertEqual(base.action_type, T.OFFER_TRADE)
        self.assertIsNone(p.last_search)
        p.budget = float("inf")
        # One favorable sample for every alternative, then an interrupted pair.
        with patch("bots.v20.simulate", side_effect=[0.0, 10.0, 10.0, 0.0, None]):
            self.assertEqual(p.decide(g, g.playable_actions), base)
        self.assertEqual(p.last_search, (1, 0))

    def test_search_cannot_introduce_an_unpriced_offer(self):
        g = self.game
        p = TradeExpert(self.hero)
        p.budget = float("inf")
        synthetic = Action(self.hero, T.OFFER_TRADE, (1, 0, 0, 0, 0, 0, 0, 0, 0, 1))

        def alternatives(game, base):
            self.assertNotEqual(base, synthetic)
            return [(base, None), (synthetic, None)]

        with (
            patch("bots.practice.candidates", side_effect=alternatives),
            patch("bots.practice.search") as search,
        ):
            move = p.decide(g, g.playable_actions)
        self.assertEqual(move.action_type, T.OFFER_TRADE)
        self.assertNotEqual(move, synthetic)
        search.assert_not_called()

    def test_trade_replies_and_confirmation_bypass_rollouts(self):
        g = self.game
        g.execute(Action(self.hero, T.OFFER_TRADE, (0, 1, 0, 0, 0, 0, 0, 0, 1, 0)))
        with patch(
            "bots.practice.search", side_effect=AssertionError("unexpected rollout")
        ):
            for kind in (T.ACCEPT_TRADE, T.REJECT_TRADE, T.REJECT_TRADE, None):
                p = TradeExpert(g.state.current_color())
                p.budget = float("inf")
                move = p.decide(g, g.playable_actions)
                self.assertTrue(is_valid_action(g.playable_actions, g.state, move))
                self.assertIsNone(p.last_search)
                if kind:
                    g.execute(
                        next(a for a in g.playable_actions if a.action_type == kind)
                    )
                else:
                    self.assertIn(move.action_type, (T.CONFIRM_TRADE, T.CANCEL_TRADE))
                    g.execute(move)
            self.assertFalse(g.state.is_resolving_trade)
