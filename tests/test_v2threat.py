"""Auction V2 public threat inference, including game 24 turn 60."""
import unittest
from unittest.mock import patch

from catanatron import Color, Game, state_functions as sf
from catanatron.models.enums import Action, ActionRecord, ActionType as T
from catanatron.models.player import HumanPlayer

from bots.card_memory import HandMemory
from bots.player import unseen_development
from evaluations.goal_auction import Candidate as Auction
from evaluations.goal_v2threat import (
    Candidate, added_risk, army_possible, deals, disrupt, finish_model,
    playable_count, repeated_request, wins_now,
)
from .test_goal_swing import ACCEPT, ALTERNATIVE, COUNTER, turn68
from .test_trades import set_hand, set_public_points

R, B, O, W = Color.RED, Color.BLUE, Color.ORANGE, Color.WHITE
PRICE = Action(W, T.CONFIRM_TRADE, (2, 0, 0, 0, 0, 0, 1, 0, 0, 0, O))


def turn60():
    """b2758fa9e9094621, White's two possible worlds before trade 185."""
    game = Game([HumanPlayer(c) for c in Color], seed=1)
    s, b = game.state, game.state.board
    for c, nodes in ((O, (22, 18, 6, 0)), (R, (12, 32, 4)),
                     (B, (14, 10, 34, 38, 36)), (W, (21, 8, 2, 46, 26))):
        for n in nodes:
            b.build_settlement(c, n, True)
            sf.build_settlement(s, c, n, True)
            if n in (12, 4, 14, 10, 21):
                b.build_city(c, n)
                sf.build_city(s, c, n)
    for c, edges in (
        (O, [(22, 23), (16, 18), (6, 23), (1, 6), (0, 1), (5, 16), (0, 5), (18, 40), (40, 42)]),
        (R, [(3, 12), (31, 32), (3, 4), (4, 5), (11, 12), (11, 32), (30, 31), (29, 30)]),
        (B, [(14, 15), (10, 11), (13, 14), (13, 34), (14, 37), (37, 38), (36, 37)]),
        (W, [(19, 21), (8, 9), (2, 9), (19, 46), (8, 27), (26, 27)]),
    ):
        for edge in edges:
            b.build_road(c, edge)
            sf.build_road(s, c, edge, True)
        s.player_state[sf.player_key(s, c) + "_LONGEST_ROAD_LENGTH"] = b.road_lengths[c]
    b.player_port_resources_cache.update({O: set(), R: {"SHEEP"}, B: {None, "WOOD"}, W: {"ORE", None}})
    s.current_turn_index = s.current_player_index = s.colors.index(W)
    s.is_initial_build_phase = False
    s.player_state[sf.player_key(s, R) + "_HAS_ARMY"] = True
    s.player_state[sf.player_key(s, O) + "_HAS_ROAD"] = True
    set_public_points(game, R, 7)
    set_public_points(game, O, 6)
    del s.development_listdeck[7:]
    s.resource_freqdeck = [19] * 5
    for c, played, held in ((O, 4, 2), (R, 4, 1), (B, 1, 0), (W, 0, 0)):
        key = sf.player_key(s, c) + "_"
        s.player_state[key + "PLAYED_KNIGHT"] = played
        s.player_state[key + "KNIGHT_IN_HAND"] = held  # Placeholders.
        for resource in ("WHEAT", "ORE"):
            s.player_state[key + resource + "_IN_HAND"] = 0
    for c, name in ((O, "MONOPOLY"), (R, "MONOPOLY"), (O, "YEAR_OF_PLENTY")):
        s.player_state[sf.player_key(s, c) + "_PLAYED_" + name] = 1
    key = sf.player_key(s, W) + "_"
    s.player_state[key + "VICTORY_POINT_IN_HAND"] = 2
    s.player_state[key + "ROAD_BUILDING_IN_HAND"] = 1
    s.player_state[key + "ACTUAL_VICTORY_POINTS"] = 8
    worlds = [{O: (2, 3, 1, 5, 1), W: (4, 0, 0, 0, 0),
               R: (0, 3 + i, 0, 4 - i, 0), B: (2, 5 - i, 0, 2 + i, 0)} for i in range(2)]
    for c, cards in worlds[0].items():
        set_hand(game, c, cards)
    memory = HandMemory(game, W)
    memory.worlds = worlds
    return game, memory


class Threat(unittest.TestCase):
    def test_24_threat_predates_trade(self):
        game, memory = turn60()
        s = game.state
        self.assertEqual(s.board.buildable_node_ids(O), [42])
        self.assertEqual(s.board.road_color, O)
        self.assertEqual(unseen_development(s, W), (5, 3, 1, 0, 1))
        self.assertTrue(army_possible(s, O))
        chance = finish_model(game, W, O, memory)
        # A Knight and a VP can take Army and win at node 42.
        self.assertAlmostEqual(chance((1, 1, 1, 1, 0)), 15 / 45)
        self.assertAlmostEqual(chance(memory.worlds[0][O]), 15 / 45)
        self.assertAlmostEqual(added_risk(game, PRICE, memory), 0.)
        # Red having one additional Knight would retain the tie.
        s.player_state[sf.player_key(s, R) + "_PLAYED_KNIGHT"] += 1
        self.assertFalse(army_possible(s, O))
        self.assertEqual(finish_model(game, W, O, memory)((1, 1, 1, 1, 0)), 0.)

    def test_18_hidden_swaps_and_draw(self):
        game, memory = turn68()
        self.assertAlmostEqual(added_risk(game, COUNTER, memory), 10 / 220 / 3)
        self.assertEqual(added_risk(game, ALTERNATIVE, memory), 0.)
        risk = added_risk(game, ACCEPT, memory)
        self.assertGreater(risk, 0.)
        key = sf.player_key(game.state, W) + "_"
        game.state.player_state[key + "KNIGHT_IN_HAND"] = 0
        game.state.player_state[key + "VICTORY_POINT_IN_HAND"] = 2
        game.state.player_state[key + "ACTUAL_VICTORY_POINTS"] += 2
        set_hand(game, W, memory.worlds[-1][W])
        set_hand(game, B, memory.worlds[-1][B])
        self.assertAlmostEqual(added_risk(game, ACCEPT, memory), risk)

    def test_fresh_knight_and_prior(self):
        pool = (1, 1, 0, 0, 0)
        self.assertEqual(deals(pool, 2, 1, 3, 1.), ((1, True, False, False, .5), (1, False, False, False, .5)))
        self.assertEqual(deals(pool, 2, 0, 3, 1.), ((1, False, False, False, 1.),))
        self.assertAlmostEqual(sum(w for _, k, _, _, w in deals(pool, 1, 1, 3, .25) if k), .2)
        game, _ = turn68()
        s = game.state
        s.action_records.append(ActionRecord(Action(W, T.BUY_DEVELOPMENT_CARD, None), None))
        self.assertEqual(playable_count(s, W, 2), 1)
        s.player_state[sf.player_key(s, W) + "_HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"] = True
        self.assertEqual(playable_count(s, W, 2), 0)

    def test_prevent_immediate_win(self):
        game, memory = turn60()
        s = game.state
        s.current_turn_index = s.colors.index(O)
        set_public_points(game, O, 9)
        s.player_state[sf.player_key(s, O) + "_KNIGHT_IN_HAND"] = 0
        for world in memory.worlds:
            world[O] = (0, 1, 1, 3, 0)
            world[W] = (1, 0, 0, 0, 3)
        for color in (O, W):
            set_hand(game, color, memory.worlds[0][color])
        # Giving wood lets Orange finish its settlement, even though White
        # could then afford a city on its own next turn.
        price = (0, 0, 0, 2, 0, 1, 0, 0, 0, 0)
        actions = [Action(W, kind, price) for kind in (T.REJECT_TRADE, T.ACCEPT_TRADE)]
        bot = Candidate(W)
        bot._hand_memory = memory
        self.assertEqual(Auction(W).decide(game, actions), actions[1])
        self.assertEqual(bot.decide(game, actions), actions[0])

    def test_no_knight_plus_free_road_double_play(self):
        game, memory = turn68()
        s = game.state
        set_public_points(game, W, 6)
        s.player_state[sf.player_key(s, W) + "_PLAYED_KNIGHT"] = 2
        # Only Knight and Road Building remain unseen, both held by White.
        with patch("evaluations.goal_v2threat.unseen_development", return_value=(1, 0, 1, 0, 0)):
            chance = finish_model(game, R, W, memory)
        self.assertEqual(chance((0, 0, 0, 0, 0)), 0.)
        self.assertEqual(chance((1, 1, 0, 0, 0)), 1.)

    def test_confirm_own_army_plus_settlement(self):
        game, _ = turn60()
        s = game.state
        s.current_turn_index = s.current_player_index = s.colors.index(O)
        set_hand(game, O, (0, 2, 1, 1, 0))
        key = sf.player_key(s, O) + "_"
        s.player_state[key + "ACTUAL_VICTORY_POINTS"] = 7
        s.player_state[key + "KNIGHT_OWNED_AT_START"] = True
        deal = Action(O, T.CONFIRM_TRADE, (0, 1, 0, 0, 0, 1, 0, 0, 0, 0, W))
        self.assertTrue(wins_now(game, deal))
        s.player_state[key + "HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"] = True
        self.assertFalse(wins_now(game, deal))

    def test_steal_target(self):
        game, memory = turn60()
        s = game.state
        for world in memory.worlds:
            world[O] = (1, 1, 1, 1, 0)
        set_hand(game, O, memory.worlds[0][O])

        def target(color):
            for coord, tile in s.board.map.land_tiles.items():
                owners = {s.board.buildings.get(n, (None,))[0] for n in tile.nodes.values()}
                if color in owners and W not in owners and coord != s.board.robber_coordinate:
                    return Action(W, T.MOVE_ROBBER, (coord, color))

        actions = [target(B), target(O)]
        self.assertEqual(disrupt(game, actions, actions[0], memory), actions[1])

    def test_request_evidence(self):
        game, _ = turn68()
        s = game.state
        for action in (ACCEPT, ACCEPT, COUNTER):
            s.action_records.append(ActionRecord(Action(W, T.OFFER_TRADE, action.value), None))
        self.assertFalse(repeated_request(s, ACCEPT))
        s.action_records.append(ActionRecord(Action(W, T.OFFER_TRADE, (1, 0, 0, 0, 0) + ACCEPT.value[5:]), None))
        self.assertTrue(repeated_request(s, ACCEPT))
        s.action_records.append(ActionRecord(Action(W, T.END_TURN, None), None))
        self.assertFalse(repeated_request(s, ACCEPT))
