"""Development financing and Army timing in the Auction engine challenger."""
from math import comb
import unittest
from unittest.mock import patch

from catanatron import Color, Game, state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionPrompt, ActionType as T
from catanatron.models.player import HumanPlayer

from bots.card_memory import HandMemory
from evaluations.goal_v2engine import Auction, Candidate, Economy, knight_now, race
from .test_trades import set_hand, set_public_points

R, B, O, W = Color.RED, Color.BLUE, Color.ORANGE, Color.WHITE


def turn18(expanded=True):
    """ba7e80c2324c4ed7, White's position ahead of its third purchase."""
    game = Game([HumanPlayer(c) for c in Color], seed=1)
    s, b = game.state, game.state.board
    for c, nodes in ((R, (17, 23)), (W, (7, 5, 3)), (O, (13, 49)), (B, (19, 11))):
        for n in nodes:
            if not expanded and n == 3:
                continue
            b.build_settlement(c, n, True)
            sf.build_settlement(s, c, n, True)
    for c, edges in ((R, [(17, 18), (23, 52)]), (B, [(19, 46), (10, 11), (9, 10)]),
                     (O, [(13, 34), (22, 49)]), (W, [(7, 24), (4, 5), (3, 4)])):
        for edge in edges:
            if not expanded and edge == (3, 4):
                continue
            b.build_road(c, edge)
            sf.build_road(s, c, edge, True)
    b.player_port_resources_cache[W] = set()
    s.current_prompt = ActionPrompt.PLAY_TURN
    s.is_initial_build_phase = False
    s.current_turn_index = s.current_player_index = s.colors.index(W)
    for c, played, held in ((W, 1, 1), (R, 1, 1), (B, 0, 2), (O, 0, 0)):
        key = sf.player_key(s, c) + "_"
        s.player_state[key + "PLAYED_KNIGHT"] = played
        s.player_state[key + "KNIGHT_IN_HAND"] = held
    key = sf.player_key(s, W) + "_"
    s.player_state[key + "HAS_ROLLED"] = True
    s.player_state[key + "KNIGHT_OWNED_AT_START"] = True
    del s.development_listdeck[19:]
    for c, cards in ((R, (0, 1, 1, 0, 0)), (B, (2, 0, 3, 0, 0)),
                     (O, (2, 0, 0, 0, 2)), (W, (0, 0, 5, 0, 1))):
        set_hand(game, c, cards)
    s.resource_freqdeck = [15, 18, 10, 19, 16]
    return game


def decide(game):
    bot = Candidate(W)
    bot.budget = 0
    return bot.decide(game, game.playable_actions)


class Engine(unittest.TestCase):
    def setUp(self):
        self.g = turn18()
        self.s = self.g.state

    def test_recorded_draw_funding_across_requests(self):
        plan = race(self.s, W)
        self.assertTrue(plan.established)
        self.assertEqual((plan.target, plan.missing, plan.remaining), (3, 1, 3))
        self.assertAlmostEqual(plan.chance, 1 - comb(11, 3) / comb(22, 3))
        # Exercise the challenger when Auction would pass instead of paying.
        with patch.object(Auction, "decide", return_value=Action(W, T.END_TURN, None)):
            payment = decide(self.g)
            self.assertEqual(payment, Action(W, T.MARITIME_TRADE, ("SHEEP",) * 4 + ("WHEAT",)))
            self.g.execute(payment)
            draw = decide(self.g)
            self.assertEqual(draw.action_type, T.BUY_DEVELOPMENT_CARD)
            self.g.execute(draw)
        self.assertEqual(sf.get_player_freqdeck(self.s, W), [0] * 5)

    def test_start_clock(self):
        key = sf.player_key(self.s, W) + "_"
        self.s.player_state[key + "HAS_ROLLED"] = False
        self.g.playable_actions = generate_playable_actions(self.s)
        self.assertEqual(decide(self.g).action_type, T.PLAY_KNIGHT_CARD)
        self.s.player_state[key + "KNIGHT_OWNED_AT_START"] = False
        actions = generate_playable_actions(self.s)
        self.assertIsNone(knight_now(self.s, W, race(self.s, W), actions))

    def test_knight_does_not_displace_monopoly(self):
        actions = [Action(W, T.PLAY_KNIGHT_CARD, None), Action(W, T.ROLL, None),
                   Action(W, T.PLAY_MONOPOLY, "WOOD")]
        self.assertIsNone(knight_now(self.s, W, race(self.s, W), actions))

    def test_budget_and_award_pivots(self):
        key = sf.player_key(self.s, W) + "_"
        self.s.player_state[key + "HAS_ARMY"] = True
        self.assertIsNone(race(self.s, W))
        self.s.player_state[key + "HAS_ARMY"] = False
        self.s.player_state[key + "VICTORY_POINT_IN_HAND"] = 3
        self.assertIsNone(race(self.s, W))
        self.s.player_state[key + "VICTORY_POINT_IN_HAND"] = 0
        self.s.player_state[sf.player_key(self.s, B) + "_HAS_ARMY"] = True
        self.s.player_state[sf.player_key(self.s, B) + "_PLAYED_KNIGHT"] = 5
        self.assertIsNone(race(self.s, W))

    def test_hidden_swap(self):
        plan = race(self.s, W)
        key = sf.player_key(self.s, B) + "_"
        self.s.player_state[key + "KNIGHT_IN_HAND"] = 0
        self.s.player_state[key + "VICTORY_POINT_IN_HAND"] = 2
        self.s.player_state[key + "ACTUAL_VICTORY_POINTS"] += 2
        self.s.development_listdeck.reverse()
        self.assertEqual(race(self.s, W), plan)

    def test_direct_price_and_clock(self):
        set_hand(self.g, R, (0, 1, 0, 1, 0))
        set_hand(self.g, W, (1, 0, 1, 0, 1))
        with patch.object(Auction, "decide", return_value=Action(W, T.END_TURN, None)):
            price = decide(self.g)
            self.assertEqual(price, Action(W, T.OFFER_TRADE, (1, 0, 0, 0, 0, 0, 0, 0, 1, 0)))
            self.assertTrue(is_valid_action(self.g.playable_actions, self.s, price))
            bot = Candidate(W)
            bot.limit = 0
            self.assertEqual(bot.decide(self.g, self.g.playable_actions).action_type, T.END_TURN)

    def test_sell_only_spare_card(self):
        set_hand(self.g, W, (1, 0, 1, 0, 1))
        econ = Economy(self.s, W, race(self.s, W))
        wheat = (0, 0, 0, 1, 0)
        reject = Action(W, T.REJECT_TRADE, None)
        useful = Action(W, T.ACCEPT_TRADE, wheat + (1, 0, 0, 0, 0))
        costly = Action(W, T.ACCEPT_TRADE, wheat + (1, 0, 0, 0, 1))
        self.s.current_turn_index = self.s.colors.index(R)
        self.assertEqual(econ.close([reject, useful]), useful)
        self.assertEqual(econ.close([reject, costly]), reject)

    def test_city_over_draw_and_late_return(self):
        set_hand(self.g, W, (0, 0, 1, 2, 3))
        draw = next(a for a in self.g.playable_actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
        with patch.object(Auction, "decide", return_value=draw):
            self.assertEqual(decide(self.g).action_type, T.BUILD_CITY)
            set_public_points(self.g, O, 8)
            self.assertEqual(decide(self.g), draw)

    def test_fully_funded_third_site_precedes_draw(self):
        game = turn18(expanded=False)
        set_hand(game, W, (2, 2, 1, 1, 1))
        draw = next(a for a in game.playable_actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
        with patch.object(Auction, "decide", return_value=draw):
            road = decide(game)
            self.assertEqual(road.action_type, T.BUILD_ROAD)
            game.execute(road)
            house = decide(game)
            self.assertEqual(house.action_type, T.BUILD_SETTLEMENT)
            self.assertIn(house.value, road.value)

    def test_bank_after_two_unanswered_prices(self):
        set_hand(self.g, R, (0, 1, 0, 1, 0))
        with patch.object(Auction, "decide", return_value=Action(W, T.END_TURN, None)):
            for n in (1, 2):
                bid = decide(self.g)
                self.assertEqual(bid.action_type, T.OFFER_TRADE)
                self.assertEqual(bid.value[2], n)
                self.assertEqual(bid.value[8], 1)
                self.g.execute(bid)
                while self.s.current_color() != W:
                    self.g.execute(next(a for a in self.g.playable_actions if a.action_type == T.REJECT_TRADE))
                if self.g.playable_actions[0].action_type == T.CANCEL_TRADE:
                    self.g.execute(self.g.playable_actions[0])
            self.assertEqual(decide(self.g).action_type, T.MARITIME_TRADE)

    def test_rival_pressure_from_hidden_count(self):
        unopposed = race(self.s, W)
        self.s.player_state[sf.player_key(self.s, R) + "_PLAYED_KNIGHT"] += 1
        contested = race(self.s, W)
        self.assertLess(contested.chance, unopposed.chance)
        self.assertEqual(contested.target, 3)
        self.s.development_listdeck.clear()
        self.assertIsNone(race(self.s, W))

    def test_pay_market_price_instead_of_chasing_premium(self):
        # Synthetic supply scenario, using the same posterior for both bots.
        self.s.player_state[sf.player_key(self.s, W) + "_KNIGHT_OWNED_AT_START"] = False
        set_hand(self.g, R, (0, 1, 0, 1, 0))
        set_hand(self.g, W, (2, 0, 1, 0, 1))
        moves = []
        for policy in (Auction, Candidate):
            bot = policy(W)
            bot.budget = 0
            bot._hand_memory = HandMemory(self.g, W)
            bot._hand_memory.worlds = [{W: (2, 0, 1, 0, 1), R: (0, 1, 0, 1, 0),
                                        O: (2, 0, 0, 0, 2), B: (2, 0, 3, 0, 0)}]
            moves.append(bot.decide(self.g, self.g.playable_actions))
        self.assertEqual(moves[0], Action(W, T.OFFER_TRADE, (1, 0, 0, 0, 0, 0, 1, 0, 1, 0)))
        self.assertEqual(moves[1], Action(W, T.OFFER_TRADE, (1, 0, 0, 0, 0, 0, 0, 0, 1, 0)))
