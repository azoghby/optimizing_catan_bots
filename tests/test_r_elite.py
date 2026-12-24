"""Check the paired-opening experiment and the interpretation of its replay sample."""
from collections import Counter
from random import getstate
from types import SimpleNamespace
from unittest import TestCase

from catanatron.models.enums import ActionType as T

from evaluations.goal_relite import Candidate, Sites, expansion_credit
from evaluations.goal_rport import Candidate as Port, options, roll_counts
from evaluations.r_elite import affordable, compare, complete, early_play, features, funding
from tests.test_opening_races import replay_setup


class PairedOpeningTest(TestCase):
    def test_pair_credit_requires_two_different_sources(self):
        unpaired = expansion_credit(Counter(WOOD=6))
        self.assertEqual(unpaired, expansion_credit(Counter(BRICK=6)))
        self.assertGreater(expansion_credit(Counter(WOOD=3, BRICK=3)), unpaired)

    def test_prefers_wood_and_brick_with_a_public_board_only(self):
        game = replay_setup(2, [])
        state = game.state
        hero = state.current_color()
        bare = SimpleNamespace(board=state.board, colors=state.colors, is_initial_build_phase=True)
        view = SimpleNamespace(state=bare, vps_to_win=10)
        baseline = Sites(hero).decide(game, game.playable_actions)
        before = getstate()
        trial = Candidate(hero).decide(view, game.playable_actions)
        self.assertEqual(getstate(), before)
        self.assertEqual((baseline.value, trial.value), (22, 8))
        self.assertEqual(features(state.board, [trial.value])["paired"], 3)
        self.assertEqual(features(state.board, [baseline.value])["paired"], 0)
        self.assertEqual(trial, Candidate(hero).decide(game, game.playable_actions))
        self.assertIn(trial, game.playable_actions)

    def test_roads_return_picks_and_regular_play_match_sites(self):
        game = replay_setup(7, [])
        first_picks = 0
        for i in range(17):
            hero = game.state.current_color()
            actions = game.playable_actions
            trial = Candidate(hero).decide(game, actions)
            self.assertIn(trial, actions)
            if i < 8 and trial.action_type == T.BUILD_SETTLEMENT:
                first_picks += 1
            else:
                self.assertEqual(trial, Sites(hero).decide(game, actions))
            game.execute(trial)
        self.assertEqual(first_picks, 4)


class AuditTest(TestCase):
    def test_count_both_trade_roles_and_include_entire_final_turn(self):
        roll = {"type": "diceRolled", "player": "red"}
        trade = dict(type="tradeExecuted", player="red", partner="white",
                     offering={"wood": 2}, requesting={"brick": 1})
        settlement = dict(type="settlementBuilt", player="red")
        replay = {"events": [roll, trade, dict(trade, player="white", partner="red"),
                             settlement, roll, settlement]}
        summary = early_play(replay, "red", horizon=1)
        self.assertEqual(summary["deals"], 2)
        self.assertEqual(summary["received"], {"wood": 2, "brick": 1})
        self.assertEqual(summary["paid"], summary["received"])
        self.assertEqual(summary["settlements"], 1)

    def test_export_cannot_spend_reserved_cards(self):
        import numpy as np

        hands = np.array([[4, 1, 1, 1, 0], [5, 1, 1, 1, 0]])
        price = np.array([3, 4, 4, 4, 4])
        self.assertEqual(affordable(hands, price, (2, 2, 1, 1, 0)).tolist(), [False, True])

    def test_redraft_resolves_rivals_and_preserves_original(self):
        import numpy as np

        game = replay_setup(2, [])
        hero = game.state.current_color()
        board = complete(game, hero, Candidate)
        self.assertEqual(len(board.buildings), 8)
        self.assertEqual(board.buildings[8][0], hero)
        self.assertFalse(game.state.board.buildings)
        initial = funding(board, hero, {"empty": np.zeros((1, 13), dtype=np.int16)})
        self.assertEqual(initial["nodes"][0], 8)
        self.assertEqual(sum(initial["initial"]), initial["production"]["startups"])
        self.assertEqual(initial["empty"]["either"], 0)
        self.assertGreaterEqual(initial["roads"], 1)

    def test_denominator_includes_unplayed_identical_openings(self):
        trial = dict(seed=10, seat=2, matched=True, hero="red", winner="red",
                     hero_moves={}, hero_max_ms=4, hero_p95_ms=3)
        row = dict(seed=10, seat=2, trial=trial, sites=dict(trial, winner="blue"))
        report = compare([row, {"seed": 11, "seat": 3}])
        self.assertEqual(report["delta_pp"], 50)
        self.assertEqual(report["changed"], 1)
        self.assertEqual(report["exact_p"], 1)
        with self.assertRaises(ValueError):
            compare([dict(row, sites=dict(trial, seat=1))])
        with self.assertRaises(ValueError):
            compare([dict(row, trial=None)])
        with self.assertRaises(ValueError):
            compare([row, row])

class FlexibleReturnTest(TestCase):
    def test_can_choose_either_build_without_funding_both_together(self):
        import numpy as np

        # Wheat can be part of either hypothetical recipe. Grouping
        # unrelated dice paths would incorrectly call the second row flexible.
        hands = np.array([[[1, 1, 1, 1, 0], [0, 0, 0, 2, 3]],
                          [[2, 2, 1, 2, 3], [0, 0, 0, 2, 3]]])
        self.assertEqual(options(hands, np.full(5, 4), 1), (.5, .5))
        self.assertEqual(options(hands, np.full(5, 4), 2), (.5, 0.))

    def test_general_port_can_supply_missing_brick(self):
        import numpy as np

        hands = np.array([[[2, 1, 1, 1, 3]], [[2, 1, 1, 1, 3]]])
        self.assertEqual(options(hands, np.full(5, 4), 1), (0., 0.))
        self.assertEqual(options(hands, np.full(5, 3), 1), (1., 0.))

    def test_returns_are_deterministic_and_need_only_public_information(self):
        g = replay_setup(5, [18, (17, 18), 8, (7, 8), 21, (19, 21), 10, (10, 11),
                             23, (22, 23), 2, (2, 3), 5, (4, 5)])
        s = g.state
        hero = s.current_color()
        state = SimpleNamespace(board=s.board, colors=s.colors, is_initial_build_phase=True)
        view = SimpleNamespace(state=state, vps_to_win=10)
        normal = Sites(hero).decide(g, g.playable_actions)
        before = getstate()
        trial = Port(hero).decide(view, g.playable_actions)
        self.assertEqual(getstate(), before)
        self.assertEqual((normal.value, trial.value), (20, 49))
        self.assertIn(trial, g.playable_actions)
        self.assertEqual(trial, Port(hero).decide(g, g.playable_actions))
        self.assertFalse(roll_counts().flags.writeable)

    def test_port_preserves_first_settlement_and_road(self):
        game = replay_setup(2, [])
        for _ in range(2):
            hero = game.state.current_color()
            move = Port(hero).decide(game, game.playable_actions)
            self.assertEqual(move, Sites(hero).decide(game, game.playable_actions))
            game.execute(move)
