"""Execute real actions with a fresh actor at each deterministic finish step."""

import unittest
from unittest.mock import patch

from catanatron import state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionType as T, RESOURCES
from catanatron.serialization import state_to_json

from evaluations.goal_auction import Candidate as Auction
from evaluations.goal_v2win import Candidate, secure
from tests.test_trades import opening, set_hand, set_public_points

SHEEP_WOOD = (0, 0, 1, 0, 0, 1, 0, 0, 0, 0)
SHEEP_ORE = (0, 0, 1, 0, 0, 0, 0, 0, 0, 1)


def answer(game, seller, counter=None):
    while game.state.current_color() != game.state.colors[game.state.current_turn_index]:
        c = game.state.current_color()
        if c == seller and counter:
            game.execute(Action(c, T.COUNTER_TRADE, counter))
        else:
            kind = T.ACCEPT_TRADE if c == seller else T.REJECT_TRADE
            game.execute(next(a for a in game.playable_actions if a.action_type == kind))


def road_position(extra=3, points=8):
    g = opening()
    h, rival, a, b = g.state.colors
    set_hand(g, h, (6, 6, 0, 0, 0))
    for edge in [(1, 2), (0, 20), (19, 20)][:extra]:
        g.execute(Action(h, T.BUILD_ROAD, edge))
    set_public_points(g, h, points)
    set_public_points(g, rival, 9)
    set_hand(g, h, (0, 1, 1, 0, 0))
    set_hand(g, rival, (1, 0, 0, 0, 0))
    set_hand(g, a, (0, 0, 0, 0, 0))
    set_hand(g, b, (0, 0, 0, 0, 0))
    return g, h, rival


def observed(game, hero, events=None):
    if events is None:
        resources = [r.lower() for r in RESOURCES]
        payout = {c.name.lower(): dict(zip(resources, sf.get_player_freqdeck(game.state, c)))
                  for c in game.state.colors}
        events = [dict(type="resourcesProduced", production=payout)]
    bot = Candidate(hero)
    bot.observe_openhex(game, events)
    return bot


class ProvenFinish(unittest.TestCase):
    def play(self, g, h, *expected):
        with patch.object(Auction, "decide", side_effect=AssertionError("proof interrupted")):
            for kind in expected:
                move = Candidate(h).decide(g, g.playable_actions)
                self.assertEqual(move.action_type, kind)
                self.assertTrue(is_valid_action(g.playable_actions, g.state, move))
                g.execute(move)
        self.assertEqual(g.winning_color(), h)

    def test_no_posterior_needed_to_rescue_winning_offer(self):
        g, h, rival = road_position()
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, rival)
        self.assertEqual(Auction(h).decide(g, g.playable_actions).action_type, T.CANCEL_TRADE)
        self.assertIsNone(observed(g, h, [])._observed)
        self.play(g, h, T.CONFIRM_TRADE, T.BUILD_ROAD)

    def test_propose_only_under_supported_supply(self):
        g, h, rival = road_position()
        before = state_to_json(g)
        rng = g.random.getstate()
        with patch.object(Auction, "decide", side_effect=AssertionError("router")):
            move = observed(g, h).decide(g, g.playable_actions)
        self.assertEqual(move, Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        self.assertEqual(before, state_to_json(g))
        self.assertEqual(rng, g.random.getstate())
        no_supply = observed(g, h)
        no_supply.limit = 0
        self.assertIsNone(secure(no_supply, g, g.playable_actions))
        self.assertIsNone(secure(observed(g, h, []), g, g.playable_actions))
        g.execute(move)
        answer(g, None)
        self.assertIsNone(secure(observed(g, h), g, g.playable_actions))

    def test_offer_limit_respects_an_earlier_bid(self):
        g, h, _ = road_position()
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_ORE))
        answer(g, None)
        bot = observed(g, h)
        self.assertEqual(secure(bot, g, g.playable_actions), Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        bot.limit = 1
        self.assertIsNone(secure(bot, g, g.playable_actions))

    def test_winning_counter_beats_a_different_direct_acceptance(self):
        g, h, rival = road_position()
        other = g.state.colors[2]
        set_hand(g, other, (0, 0, 0, 0, 1))
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_ORE))
        g.execute(Action(rival, T.COUNTER_TRADE, SHEEP_WOOD))
        answer(g, other)
        chosen = Candidate(h).decide(g, list(reversed(g.playable_actions)))
        self.assertEqual(chosen.value[-1], rival)
        self.play(g, h, T.CONFIRM_TRADE, T.BUILD_ROAD)

    def test_two_road_capture(self):
        g, h, rival = road_position(extra=2)
        set_hand(g, h, (1, 2, 1, 0, 0))
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, rival)
        self.play(g, h, T.CONFIRM_TRADE, T.BUILD_ROAD, T.BUILD_ROAD)

    def test_trade_for_road_then_city_counts_own_hidden_point(self):
        g, h, rival = road_position(points=6)
        key = sf.player_key(g.state, h)
        g.state.player_state[key + "_ACTUAL_VICTORY_POINTS"] = 7
        g.state.player_state[key + "_VICTORY_POINT_IN_HAND"] = 1
        set_hand(g, h, (0, 1, 1, 2, 3))
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, rival)
        self.play(g, h, T.CONFIRM_TRADE, T.BUILD_ROAD, T.BUILD_CITY)

    def test_two_cities(self):
        g, h, _ = road_position(extra=0)
        set_hand(g, h, (0, 0, 0, 4, 6))
        self.play(g, h, T.BUILD_CITY, T.BUILD_CITY)

    def test_existing_win_precedes_bidding_or_confirmation(self):
        g, h, rival = road_position()
        set_hand(g, h, (1, 1, 1, 0, 0))
        self.assertEqual(observed(g, h).decide(g, g.playable_actions).action_type, T.BUILD_ROAD)
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, rival)
        self.play(g, h, T.CANCEL_TRADE, T.BUILD_ROAD)

    def test_two_port_exchanges_then_upgrade(self):
        g, h, rival = road_position(points=9, extra=0)
        g.state.board.player_port_resources_cache[h] = {"WOOD"}
        set_hand(g, h, (3, 0, 1, 2, 1))
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, rival)
        self.play(g, h, T.CONFIRM_TRADE, T.MARITIME_TRADE, T.MARITIME_TRADE, T.BUILD_CITY)

    def test_empty_bank_cannot_fund_upgrade(self):
        g, h, rival = road_position(points=9, extra=0)
        g.state.board.player_port_resources_cache[h] = {"WOOD"}
        set_hand(g, h, (3, 0, 1, 2, 1))
        set_hand(g, rival, (1, 0, 0, 0, 18))
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, rival)
        self.assertIsNone(secure(Candidate(h), g, g.playable_actions))

    def test_knight_plus_road_win_without_rolling(self):
        g, h, rival = road_position(points=6)
        key = sf.player_key(g.state, h)
        state = g.state.player_state
        state[key + "_PLAYED_KNIGHT"] = 2
        state[key + "_KNIGHT_IN_HAND"] = 1
        state[key + "_KNIGHT_OWNED_AT_START"] = False
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, rival)
        self.assertIsNone(secure(Candidate(h), g, g.playable_actions))
        state[key + "_KNIGHT_OWNED_AT_START"] = True
        self.play(g, h, T.CONFIRM_TRADE, T.BUILD_ROAD, T.PLAY_KNIGHT_CARD)

    def test_offturn_decisions_are_unmodified(self):
        g, h, rival = road_position()
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        self.assertIsNone(secure(Candidate(rival), g, g.playable_actions))
        self.assertIsNone(secure(Candidate(h), g, g.playable_actions))

    def test_pre_roll_army_claim(self):
        g, h, _ = road_position()
        key = sf.player_key(g.state, h)
        state = g.state.player_state
        state[key + "_PLAYED_KNIGHT"] = 2
        state[key + "_KNIGHT_IN_HAND"] = 1
        state[key + "_KNIGHT_OWNED_AT_START"] = True
        state[key + "_HAS_ROLLED"] = False
        g.playable_actions = generate_playable_actions(g.state)
        self.play(g, h, T.PLAY_KNIGHT_CARD)
