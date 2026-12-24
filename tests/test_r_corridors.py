"""Checks for public opening forecasts, early trade accounting and legal routes."""
from collections import Counter
from random import getstate
from types import SimpleNamespace
from unittest import TestCase

import numpy as np
from catanatron.models.enums import ActionType as T

from bots.opening_plan import OpeningDraft
from bots.trade_policy import PublicSeat
from evaluations.goal_rcorridor import AlignedDraft, Candidate, Sites
from evaluations.r_corridors import (
    RESOURCES, account, bank_cost, complete_pair, domestic, fit_routes, parity_routes, route_budget,
    targets, update_bank,
)
from tests.test_opening_races import replay_setup


class AlignedTest(TestCase):
    def test_public_first_pick_only(self):
        game = replay_setup(2, [])
        s = game.state
        hero = s.current_color()
        public = SimpleNamespace(board=s.board, colors=s.colors, is_initial_build_phase=True)
        view = SimpleNamespace(state=public, vps_to_win=10)
        base = Sites(hero).decide(game, game.playable_actions)
        before = getstate()
        trial = Candidate(hero).decide(view, game.playable_actions)
        self.assertEqual(before, getstate())
        self.assertEqual((22, 19), (base.value, trial.value))
        self.assertIn(trial, game.playable_actions)
        self.assertEqual(base, Sites(hero).decide(game, game.playable_actions))

    def test_adjustment_never_writes_through_shared_economy(self):
        game = replay_setup(2, [])
        s = game.state
        hero = s.current_color()
        seats = tuple(PublicSeat(c, 0, 0) for c in s.colors)
        draft = OpeningDraft(s.board, hero, seats)
        updated = AlignedDraft(s.board, hero, seats)
        matrix = draft.economy.local_return.copy()
        old = draft.return_options(22)
        self.assertEqual(len(old), len(updated.return_options(22)))
        np.testing.assert_array_equal(matrix, draft.economy.local_return)
        self.assertEqual(old, draft.return_options(22))

    def test_delegates_roads_return_choices_and_first_roll(self):
        game = replay_setup(7, [])
        for _ in range(17):
            s = game.state
            hero = s.current_color()
            move = Candidate(hero).decide(game, game.playable_actions)
            if len(s.board.buildings) >= 4 or move.action_type != T.BUILD_SETTLEMENT:
                self.assertEqual(move, Sites(hero).decide(game, game.playable_actions))
            game.execute(move)


class CorridorTest(TestCase):
    def test_complete_pair_respects_price_exit_and_coverage(self):
        def pair(node, pips=20, all_five=True, shared=0, roads=1, score=1):
            return dict(nodes=[node, 4], production=dict(pips=pips, all_five=all_five),
                        shared=shared, roads=roads, **{"24": {"flexible": score}})
        rows = [pair(1, all_five=False), pair(2, pips=19), pair(3, shared=2), pair(5, roads=2)]
        self.assertEqual(complete_pair(rows, [1, 4]), [1, 4])
        rows.extend([pair(6, score=.4), pair(7, score=.5)])
        self.assertEqual(complete_pair(rows, [1, 4]), [7, 4])
        self.assertEqual(complete_pair(rows, [6, 4]), [6, 4])

    def test_enemy_junction_cuts_off_extension(self):
        board = SimpleNamespace(
            buildings={1: ("b", "SETTLEMENT")}, roads={(0, 1): "a"},
            board_buildable_ids={2, 3}, buildable_subgraph={0: {3}, 1: {2}},
            get_edge_color=lambda _: None,
        )
        self.assertEqual(targets(board, "a"), {3})

    def test_premium_is_distinct_from_a_cheaper_available_bank_payment(self):
        offer = dict(player="red", partner="orange", offering={"wood": 3}, requesting={"ore": 1})
        self.assertTrue(domestic("red", offer, set(), {"ore": 1}, "red")["premium"])
        self.assertFalse(domestic("red", offer, set(), {"ore": 1}, "red")["cheaper"])
        self.assertTrue(domestic("red", offer, {"WOOD"}, {"ore": 1}, "red")["cheaper"])
        self.assertFalse(domestic("red", offer, {"WOOD"}, {"ore": 1}, "orange")["cheaper"])
        self.assertIsNone(bank_cost(offer["offering"], offer["requesting"], {"WOOD"}, {"ore": 0}))
        self.assertTrue(domestic("orange", offer, set(), {"ore": 1}, "red")["road"])

    def test_no_suppliers_even_with_a_spare_card(self):
        hand = Counter(wood=3, sheep=1, wheat=2, ore=1)
        stock = Counter({r: 19-hand[r] for r in RESOURCES})
        prices = dict.fromkeys(RESOURCES, 4)
        self.assertEqual(route_budget(hand, stock, prices, 0), (1, 4))
        self.assertEqual(list(parity_routes(hand, stock, prices, 0)), [])
        stock["brick"] -= 1
        self.assertIn(("wood", "brick"), parity_routes(hand, stock, prices, 0))

    def test_ledger_updates_private_transfers_but_only_public_bank_flows(self):
        hands = {"red": Counter(), "blue": Counter()}
        stock = Counter({r: 19 for r in RESOURCES})
        for event in (dict(type="setupResourcesGranted", player="red", resources={"wood": 4}),
                      dict(type="bankTradeExecuted", player="red",
                           offering={"wood": 4}, requesting={"brick": 1}),
                      dict(type="resourceStolen", player="blue", target="red", resource="brick")):
            account(hands, event)
            update_bank(stock, event)
        self.assertEqual(+hands["blue"], Counter(brick=1))
        self.assertEqual((stock["wood"], stock["brick"]), (19, 18))

    def test_holdout_label_cannot_change_fitted_weights(self):
        def route(n):
            return dict(value=n, pips=n, new=0, safe=True, port=False, useful=False)

        rows = [dict(game=str(i), date=f"{i:02d}", group="public",
                     first={"node": 2}, candidates={1: route(2), 2: route(3)})
                for i in range(36)]
        prior = fit_routes(rows)
        rows[-1]["first"]["node"] = 1
        changed = fit_routes(rows)
        self.assertEqual(prior["weights"], changed["weights"])
        self.assertNotEqual(prior["holdout"], changed["holdout"])
