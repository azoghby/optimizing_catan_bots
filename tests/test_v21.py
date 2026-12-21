import itertools
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.enums import RESOURCES, Action
from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json
from catanatron.state_functions import player_key

from bots.trade_policy import PublicSeat, TradeTable
from bots.v20 import candidates, search
from bots.v21 import (
    V21,
    Evidence,
    IntentPlan,
    IntentTable,
    Journal,
    Profile,
    V21Expert,
    belief,
    finish_reserve,
    immediate,
    profile,
    rollout,
    sampler,
    site_denial,
)
from browser.engine import Normal
from evaluations.v21_learn import fit
from evaluations.v21_review import recorded_reply, screen


class Beliefs(unittest.TestCase):
    def test_strategy_only_rewards_denying_a_better_site(self):
        # Our node 0 eliminates neighboring node 1. Node 2 stays open.
        board = SimpleNamespace(
            buildable_subgraph={0: [1]},
            buildable_node_ids=lambda c: [1, 2],
            get_player_port_resources=lambda c: set(),
            map=SimpleNamespace(
                node_production={1: {"WOOD": 0.2}, 2: {"ORE": 0.2}},
                port_nodes={"SHEEP": [1, 3]},
            ),
        )
        self.assertGreater(site_denial(board, 0, Color.BLUE, "road"), 0)
        self.assertGreater(site_denial(board, 0, Color.BLUE, "port"), 0)
        for style in ("uncertain", "development", "hybrid"):
            self.assertEqual(site_denial(board, 0, Color.BLUE, style), 0)
        board.map.node_production[2] = {"WOOD": 0.2}
        self.assertEqual(site_denial(board, 0, Color.BLUE, "road"), 0)

    def test_opponent_styles_break_a_close_settlement_choice(self):
        board = Game([V21(c) for c in Color], seed=1).state.board
        red, blue, white = Color.RED, Color.BLUE, Color.WHITE
        for c, n in ((red, 1), (blue, 21), (white, 7)):
            board.build_settlement(c, n, initial_build_phase=True)
        for c, path in (
            (red, [1, 0, 20]),
            (red, [1, 2, 9]),
            (blue, [21, 19, 20]),
            (white, [7, 8, 9]),
        ):
            for edge in itertools.pairwise(path):
                board.build_road(c, tuple(sorted(edge)))
        actions = [
            Action(red, T.BUILD_SETTLEMENT, n) for n in board.buildable_node_ids(red)
        ]
        self.assertEqual([a.value for a in actions], [9, 20])

        def preferred(styles):
            profiles = tuple(
                (c, Profile(style, (), (), (), None, 0))
                for c, style in zip((blue, white), styles)
            )
            table = IntentTable(
                tuple(PublicSeat(c, 4, 4) for c in Color), red, profiles=profiles
            )
            plan = IntentPlan(
                red, (1, 1, 1, 1, 0), board, table, dict.fromkeys(RESOURCES, 0.0)
            )
            return max(actions, key=plan.score).value

        self.assertEqual(preferred(("road", "development")), 9)
        self.assertEqual(preferred(("development", "road")), 20)

    def test_card_conservation_and_no_already_won_hands(self):
        pool = (1, 1, 1, 0, 0)
        p, both = belief(pool, 1, 4, (1.0,) * 5)
        self.assertAlmostEqual(sum(p), 1)
        self.assertEqual(both, 0)
        p, both = belief(pool, 2, 1, (1.0,) * 5)
        self.assertEqual(p, (1.0, 0.0, 1.0, 0.0, 0.0))
        self.assertEqual(both, 1.0)
        p, both = belief(pool, 1, 4, (0.2, 1.0, 1.0, 1.0, 1.0))
        self.assertLess(p[0], p[1])

    def test_style_and_unplayable_card(self):
        board = Game([Normal(c) for c in Color], seed=41).state.board
        seat = PublicSeat(Color.BLUE, 4, 6, dev_count=1)
        table = TradeTable(
            (seat,), Color.BLUE, unseen_development=(4, 2, 1, 1, 1), playable_hidden=1
        )
        history = Evidence()
        for _ in range(2):
            history.observe(
                Action(
                    Color.BLUE, T.MARITIME_TRADE, ("WOOD", "WOOD", None, None, "ORE")
                )
            )
        history.observe(
            Action(Color.BLUE, T.OFFER_TRADE, (4, 0, 0, 0, 0, 0, 0, 0, 1, 0))
        )
        live = profile(history, board, seat, table)
        self.assertEqual(live.style, "port")
        locked = profile(history, board, seat, replace(table, playable_hidden=0))
        self.assertGreater(live.chances[3], locked.chances[3])
        for kind, style in (
            (T.BUILD_ROAD, "road"),
            (T.BUY_DEVELOPMENT_CARD, "development"),
        ):
            history = Evidence()
            for _ in range(2):
                history.observe(Action(Color.BLUE, kind, None))
            self.assertEqual(profile(history, board, seat, table).style, style)

    def test_expensive_defense_can_cost_a_finish(self):
        board = Game([Normal(c) for c in Color], seed=2).state.board
        c = Color.BLUE
        board.build_settlement(c, 0, initial_build_phase=True)
        table = TradeTable(
            (), c, own_points=9, bank=(12,) * 5, unseen_development=(1, 0, 0, 0, 0)
        )
        with patch("bots.v21.yield_resources", return_value=({}, [])):
            # An exchange consuming wheat would erase a city purchase.
            self.assertAlmostEqual(
                finish_reserve(
                    c,
                    (1, 0, 0, 3, 3),
                    board,
                    table,
                    ((0, 0, 0, 0, 3), table.bank, None),
                ),
                1,
            )
            self.assertEqual(
                finish_reserve(
                    c, (1, 0, 0, 3, 3), board, replace(table, own_points=8), None
                ),
                0,
            )

    def test_learning_requires_independent_games(self):
        row = {
            "game": "same",
            "context": "race/A/B",
            "move": 5,
            "worlds": 128,
            "gained": 40,
            "lost": 0,
            "followed_offer": False,
        }
        self.assertFalse(fit([row] * 50)[row["context"]]["enabled"])
        self.assertEqual(fit([dict(row, followed_offer=True)]), {})
        self.assertTrue(
            fit([dict(row, game=i) for i in range(10)])[row["context"]]["enabled"]
        )

    def test_older_game_can_match_candidate(self):
        row = {
            "game": "old",
            "context": "last/MARITIME_TRADE/END_TURN",
            "move": 340,
            "worlds": 32,
            "gained": 0,
            "lost": 10,
            "reason": "live",
            "followed_offer": False,
        }
        rule = fit([row])[row["context"]]
        self.assertAlmostEqual(rule["mean"], 10 / 32)
        self.assertFalse(rule["enabled"])

    def test_do_not_follow_private_or_future_moves(self):
        self.assertEqual(
            recorded_reply([[["RED", "BUY_DEVELOPMENT_CARD", "KNIGHT"], "KNIGHT"]], 0),
            (),
        )
        self.assertEqual(recorded_reply([[["RED", "ROLL", [3, 4]], [3, 4]]], 0), ())


class Fork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        g = Game([Normal(c) for c in Color], seed=421)
        while not g.winning_color():
            a = g.state.current_player().decide(g, g.playable_actions)
            if candidates(g, a):
                cls.game = g
                cls.choices = candidates(g, a)
                return
            g.execute(a)
        raise AssertionError("missing fork")

    def test_public_reconstruction_and_search_isolation(self):
        g = self.game.copy()
        original = state_to_json(g)
        hero = g.state.current_color()
        player = V21(hero)
        action = player.decide(g, g.playable_actions)
        j = Journal(g)
        j.update(g.state.action_records)
        j.update(g.state.action_records)
        self.assertEqual(j.seats, player.journal.seats)
        expert = V21Expert(hero)
        expert.budget = 0
        self.assertEqual(expert.decide(g, g.playable_actions), action)
        samples = search(
            g,
            self.choices,
            2,
            1,
            float("inf"),
            rollout=rollout,
            sample=sampler(player.profiles),
        )
        self.assertTrue(all(len(row) == 2 for row in samples))
        self.assertEqual(state_to_json(g), original)
        g.state.development_listdeck.reverse()
        self.assertEqual(V21(hero).decide(g, g.playable_actions), action)
        self.assertEqual(
            search(
                g,
                self.choices,
                2,
                1,
                float("inf"),
                rollout=rollout,
                sample=sampler(player.profiles),
            ),
            samples,
        )

    def test_incomplete_save_not_used_for_training(self):
        data = state_to_json(self.game)
        with self.assertRaises(ValueError):
            list(screen({"head": data, "base": data, "payouts": {}, "mode": "NORMAL"}))

    def test_immediate_winning_build_preserves_live_state(self):
        g = self.game.copy()
        while not g.winning_color():
            build = next(
                (a for a in g.playable_actions if a.action_type == T.BUILD_CITY), None
            )
            if build:
                g.state.player_state[
                    player_key(g.state, build.color) + "_ACTUAL_VICTORY_POINTS"
                ] = 9
                before = state_to_json(g)
                self.assertEqual(immediate(g, [build]), build)
                self.assertEqual(state_to_json(g), before)
                return
            g.play_tick()
        self.fail("Missing city")
