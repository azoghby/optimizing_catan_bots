"""Auction value experiments run without local traces or an OpenHex connection."""

import unittest
from hashlib import blake2b
from time import monotonic
from unittest.mock import patch

from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json
from catanatron.state_functions import player_key

from evaluations.goal_auction import Candidate as Auction
from evaluations.goal_v2value import Candidate, value
from evaluations.hexbridge.position import TERRAIN, point
from evaluations.v2value import leaf
from evaluations.v2value_fit import public_snapshots
from tests.test_trades import opening, set_hand, set_public_points


class AuctionValue(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.hero, self.left, self.right, _ = self.game.state.colors
        set_hand(self.game, self.hero, (2, 2, 1, 0, 1))
        set_public_points(self.game, self.hero, 5)
        self.choices = [
            (next(a for a in self.game.playable_actions if a.action_type == kind), None)
            for kind in (T.END_TURN, T.BUILD_ROAD)
        ]

    def test_leaves_ignore_actual_rival_cards_and_deck(self):
        s = self.game.state
        keys = [player_key(s, c) for c in (self.left, self.right)]
        for c, key, card, hand in zip(
            (self.left, self.right), keys, ("VICTORY_POINT", "KNIGHT"),
            ((0, 0, 1, 0, 0), (0, 0, 0, 1, 0)),
        ):
            s.player_state[key + "_" + card + "_IN_HAND"] += 1
            s.development_listdeck.remove(card)
            set_hand(self.game, c, hand)
        s.player_state[keys[0] + "_ACTUAL_VICTORY_POINTS"] += 1
        old = [fn(self.game, self.hero) for fn in (value, leaf)]
        self.assertTrue(all(-10 < v < 10 for v in old))
        for key, delta in zip(keys, (1, -1)):
            for field in ("VICTORY_POINT_IN_HAND", "ACTUAL_VICTORY_POINTS", "SHEEP_IN_HAND"):
                s.player_state[key + "_" + field] -= delta
            for field in ("KNIGHT_IN_HAND", "WHEAT_IN_HAND"):
                s.player_state[key + "_" + field] += delta
        s.development_listdeck.reverse()
        self.assertEqual(old, [fn(self.game, self.hero) for fn in (value, leaf)])

    def test_search_is_paired_and_timeouts_leave_the_last_complete_world(self):
        bot = Candidate(self.hero)
        bot.budget = float("inf")
        with patch("evaluations.goal_v2value.simulate", side_effect=[1., 3., 10., None]) as sim:
            result = bot.compare(self.game, self.choices, monotonic())
        self.assertEqual(result, [[0.], [2.]])
        first, second = sim.call_args_list[:2]
        self.assertIs(first.args[0], second.args[0])
        self.assertEqual(first.args[2], second.args[2])
        self.assertEqual(first.args[3], 2)
        self.assertIs(first.kwargs["evaluator"], value)

    def test_real_search_does_not_modify_game_or_randomness(self):
        before = state_to_json(self.game)
        rng = self.game.random.getstate()
        bot = Candidate(self.hero)
        bot.budget = float("inf")
        values = bot.compare(self.game, self.choices, monotonic())
        self.assertEqual([len(x) for x in values], [4, 4])
        self.assertEqual(before, state_to_json(self.game))
        self.assertEqual(rng, self.game.random.getstate())
        self.assertIs(Candidate.decide, Auction.decide)
        self.assertEqual(Auction.rounds, 1)

    def test_public_replay_drops_private_and_future_information(self):
        terrain = {r: t for t, r in TERRAIN.items()}
        tiles = [
            dict(location=point((x, z, y)), number=t.number, terrain=terrain[t.resource])
            for (x, y, z), t in self.game.state.board.map.land_tiles.items()
        ]
        board = dict(tiles=tiles, ports=[], robber=next(
            t["location"] for t in tiles if t["terrain"] == "desert"))
        events = [
            dict(type="setupSettlementPlaced", player="red", vertex=point(v))
            for v in ((1, 0, 0), (0, 1, 1))
        ]
        events.extend([
            dict(type="resourcesProduced", production={"red": {"ore": 7, "wheat": 5, "sheep": 1},
                                                       "blue": {"wood": 1}}),
            dict(type="cityBuilt", player="red", vertex=point((1, 0, 0))),
            dict(type="cityBuilt", player="red", vertex=point((0, 1, 1))),
            dict(type="devCardBought", player="red", card="knight"),
            dict(type="resourceStolen", player="red", target="blue", resource="wood"),
            dict(type="turnEnded", player="red"),
        ])
        doc = dict(board=board, turnOrder=["red", "blue", "white", "orange"], events=events)
        first = next(public_snapshots(doc))
        self.assertEqual((first[0][0], first[0][12], first[0][14]), (4, 1, 1))
        self.assertTrue(all(not any(r[48:58] + r[72:82]) for r in first))
        events[-3]["card"] = "victoryPoint"
        events[-2]["resource"] = "brick"
        events.append(dict(type="gameWon", player="blue"))
        self.assertEqual(first, next(public_snapshots(doc)))


class BalancedRollouts(unittest.TestCase):
    def test_balanced_groups_preserve_original_root_worlds(self):
        from collections import Counter
        from evaluations.goal_v2stratified import Candidate as Balanced, GROUP, strata

        hero = opening().state.current_color()
        bot = Balanced(hero)
        roots = [int.from_bytes(blake2b(f"v20/122/{hero.name}/{i}".encode(), digest_size=8).digest(), "big")
                 for i in range(6)]
        self.assertEqual(Counter(GROUP.values()), {i: 6 for i in range(6)})
        self.assertEqual({sum(p) for p, g in GROUP.items() if g == 5}, {7})
        pairs = list(bot.streams(122))
        self.assertEqual([r for r, _ in pairs], roots)
        self.assertEqual(pairs, list(bot.streams(122)))
        for j in (0, 1):
            self.assertEqual(sorted(strata(seed)[j] for _, seed in pairs), list(range(6)))

    def test_incomplete_stratified_batch_cannot_select_a_move(self):
        from evaluations.goal_v2stratified import Candidate as Balanced

        game = opening()
        bot = Balanced(game.state.current_color())
        bot.budget = float("inf")
        set_hand(game, bot.color, (2, 2, 1, 0, 1))
        moves = [(a, None) for a in game.playable_actions[:2]]
        self.assertEqual(len(moves), 2)
        with patch("evaluations.goal_v2stratified.simulate", side_effect=[1., 3., None]):
            self.assertEqual(bot.compare(game, moves, monotonic()), [[] for _ in moves])

    def test_all_six_groups_complete_through_two_rounds(self):
        from evaluations.goal_v2stratified import Candidate as Balanced

        g = opening()
        hero = g.state.current_color()
        set_hand(g, hero, (2, 2, 1, 0, 1))
        set_public_points(g, hero, 6)
        moves = [(next(a for a in g.playable_actions if a.action_type == kind), None)
                 for kind in (T.END_TURN, T.BUILD_ROAD)]
        bot = Balanced(hero)
        bot.budget = float("inf")
        before = state_to_json(g)
        scores = bot.compare(g, moves, monotonic())
        self.assertEqual([len(row) for row in scores], [6, 6])
        self.assertEqual(state_to_json(g), before)

    def test_take_the_army_win_before_rolling(self):
        from catanatron.models.actions import generate_playable_actions
        from evaluations.goal_v2stratified import tactical

        game = opening()
        s = game.state
        c = s.current_color()
        key = player_key(s, c) + "_"
        set_public_points(game, c, 8)
        s.player_state[key + "HAS_ROLLED"] = False
        s.player_state[key + "PLAYED_KNIGHT"] = 2
        s.player_state[key + "KNIGHT_OWNED_AT_START"] = True
        s.player_state[key + "KNIGHT_IN_HAND"] = 1
        game.playable_actions = generate_playable_actions(s)
        self.assertIn(T.ROLL, [a.action_type for a in game.playable_actions])
        move = tactical(game, None, [], None)
        self.assertEqual(move.action_type, T.PLAY_KNIGHT_CARD)
        game.execute(move)
        self.assertEqual(game.winning_color(), c)

    def test_pair_an_army_capture_with_an_affordable_city(self):
        from evaluations.goal_v2stratified import tactical

        game = opening()
        s = game.state
        hero = s.current_color()
        key = player_key(s, hero) + "_"
        set_public_points(game, hero, 7)
        s.player_state[key + "PLAYED_KNIGHT"] = 2
        s.player_state[key + "KNIGHT_OWNED_AT_START"] = True
        s.player_state[key + "KNIGHT_IN_HAND"] = 1
        set_hand(game, hero, (0, 0, 0, 2, 3))
        moves = []
        for _ in range(3):
            move = tactical(game, None, [], None)
            moves.append(move.action_type)
            game.execute(move)
        self.assertEqual(moves, [T.PLAY_KNIGHT_CARD, T.MOVE_ROBBER, T.BUILD_CITY])
        self.assertEqual(game.winning_color(), hero)
