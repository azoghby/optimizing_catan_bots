"""Victory budgets reconstructed from board state, own cards and public history."""

import itertools
import unittest

from catanatron import Color, Game
from catanatron.models.enums import RESOURCES, Action, ActionRecord
from catanatron.models.enums import ActionType as T
from catanatron.models.player import HumanPlayer
from catanatron.serialization import state_from_json, state_to_json
from catanatron.state_functions import player_key

from bots.v22_paths import Planner, _commitment, _draws

RED, WHITE = Color.RED, Color.WHITE


def players():
    return [HumanPlayer(c) for c in Color]


class AwardPosition:
    def setUp(self):
        self.g = Game(players(), seed=1)
        s = self.g.state
        self.board = b = s.board
        s.is_initial_build_phase = False
        s.current_turn_index = s.current_player_index = s.colors.index(RED)
        for c, nodes in [
            (WHITE, (49, 22, 23, 52, 53, 24, 25)),
            (RED, (39, 17, 18, 40, 44)),
        ]:
            b.build_settlement(c, nodes[0], initial_build_phase=True)
            for edge in itertools.pairwise(nodes):
                b.build_road(c, edge)
        b.player_port_resources_cache = {WHITE: {None}, RED: {"WOOD", "BRICK"}}
        self.set_seat(
            RED,
            VICTORY_POINTS=6,
            ACTUAL_VICTORY_POINTS=6,
            PLAYED_KNIGHT=2,
            KNIGHT_IN_HAND=1,
            KNIGHT_OWNED_AT_START=True,
            ROAD_BUILDING_IN_HAND=1,
            ROAD_BUILDING_OWNED_AT_START=True,
        )
        self.set_seat(WHITE, HAS_ROAD=True, VICTORY_POINTS=7, ACTUAL_VICTORY_POINTS=7)
        for card in ("KNIGHT", "KNIGHT", "KNIGHT", "ROAD_BUILDING"):
            s.development_listdeck.remove(card)
        self.hand(2, 5, 0, 0, 3)

    def hand(self, *cards):
        self.set_seat(
            RED, **{r + "_IN_HAND": n for r, n in zip(RESOURCES, cards, strict=True)}
        )

    def set_seat(self, color, **changes):
        s = self.g.state
        key = player_key(s, color)
        s.player_state.update(
            {key + "_" + name: value for name, value in changes.items()}
        )


class PathTests(AwardPosition, unittest.TestCase):
    def test_six_to_ten_requires_paying_for_roads(self):
        plan = Planner().update(self.g, RED)
        p = plan.paths[0]
        self.assertEqual(
            (p.road, p.army, p.roads, p.knights, p.draws), (True, True, 3, 1, 0)
        )
        self.assertEqual(plan.turns, 0)
        self.assertFalse(p.road_card)
        self.assertEqual(p.cost, (3, 3, 0, 0, 0))
        self.assertGreater(plan.bonus(Action(RED, T.PLAY_KNIGHT_CARD, None)), 0)
        self.assertEqual(plan.bonus(Action(RED, T.PLAY_ROAD_BUILDING, None)), 0)
        self.assertGreater(plan.bonus(Action(RED, T.BUILD_ROAD, p.edges[0])), 0)
        self.assertEqual(self.board.road_color, WHITE)

    def test_one_card_per_turn_and_new_knight_cannot_be_played(self):
        planner = Planner()
        self.hand(2, 2, 0, 0, 3)
        path = next(x for x in planner.update(self.g, RED).paths if x.road and x.army)
        self.assertTrue(path.road_card)
        self.assertEqual(path.turns, 1)
        self.hand(2, 5, 0, 0, 3)
        self.set_seat(RED, KNIGHT_OWNED_AT_START=False)
        self.assertGreater(planner.update(self.g, RED).turns, 0)

    def test_bank_and_road_changes_trigger_replanning(self):
        planner = Planner()
        self.assertEqual(planner.update(self.g, RED).turns, 0)
        self.g.state.resource_freqdeck[0] = 0
        self.assertGreater(planner.update(self.g, RED).turns, 0)
        self.g.state.resource_freqdeck[0] = 17
        self.board.build_road(WHITE, (25, 26))
        self.assertGreater(planner.update(self.g, RED).turns, 0)

    def test_sites_and_roads_are_buildable_and_score_the_gap(self):
        plan = Planner().update(self.g, RED)
        self.assertTrue(any(p.settlements > 0 for p in plan.paths))
        for p in plan.paths:
            self.assertGreaterEqual(
                2 * (p.army + p.road) + p.cities + p.settlements + p.hidden, 4
            )
            self.assertLessEqual(p.cities, 1 + p.settlements)
            board = self.board.copy()
            for e in p.edges:
                board.build_road(RED, e)
            if p.road:
                self.assertEqual(board.road_color, RED)
            for n in p.sites:
                self.assertIn(n, board.buildable_node_ids(RED))
                board.build_settlement(RED, n)

    def test_hidden_opponent_cards_and_deck_order_do_not_change_plan(self):
        self.set_seat(WHITE, KNIGHT_IN_HAND=1)
        p = Planner()
        plan = p.update(self.g, RED)
        self.g.state.development_listdeck.reverse()
        self.set_seat(
            WHITE, KNIGHT_IN_HAND=0, VICTORY_POINT_IN_HAND=1, ACTUAL_VICTORY_POINTS=8
        )
        self.assertEqual(p.update(self.g, RED), plan)

    def test_never_count_an_owned_award_twice(self):
        self.set_seat(RED, HAS_ARMY=True, PLAYED_KNIGHT=3)
        plans = Planner().update(self.g, RED).paths
        self.assertTrue(plans)
        self.assertFalse(any(p.army for p in plans))
        self.assertFalse(any(p.road for p in Planner().update(self.g, WHITE).paths))

    def test_card_draw_budget_uses_distinct_cards_and_deck_bound(self):
        self.assertIsNone(_draws((1, 1, 0, 0, 0), 1, 1, 1))
        self.assertEqual(_draws((1, 1, 0, 0, 0), 2, 1, 1), (2, 1))
        self.assertEqual(_draws((1, 1, 0, 0, 0), 2, 0, 1), (1, 0.5))

    def test_save_and_resume_produce_same_plan(self):
        g = Game(players(), seed=245)
        p = Planner()
        self.assertFalse(p.update(g, RED).paths)
        for _ in range(16):
            g.execute(g.playable_actions[0])
        p.update(g, RED)
        for _ in range(6):
            g.execute(g.playable_actions[0])
        snapshot = state_to_json(g)
        expected = p.update(g, RED)
        self.assertEqual(state_to_json(g), snapshot)
        self.assertEqual(
            expected, Planner().update(state_from_json(snapshot, players()), RED)
        )

    def test_commitment_decays_only_on_own_turns(self):
        def record(c, kind):
            return ActionRecord(Action(c, kind, None), None)

        records = [record(RED, T.BUY_DEVELOPMENT_CARD), record(WHITE, T.END_TURN)]
        self.assertEqual(_commitment(records, RED)["development"], 1.0)
        records.extend([record(RED, T.END_TURN)] * 2)
        self.assertLess(_commitment(records, RED)["development"], 1.0)
        records.extend([record(RED, T.END_TURN)] * 5)
        self.assertFalse(_commitment(records, RED))
