"""Auction value experiments run without local traces or an OpenHex connection."""

import unittest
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
