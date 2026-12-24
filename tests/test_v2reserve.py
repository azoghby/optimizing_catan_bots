"""Check public exposure, proposal direction, payment and inherited finishes."""
import unittest

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionType as T

from evaluations.goal_v2reserve import Candidate, discard_loss, exposure, payout_weights, reserve
from tests.test_trades import opening, set_hand, set_public_points
from tests.test_v2win import SHEEP_WOOD, answer, road_position

WHEAT = (0, 0, 0, 1, 0)
WOOD = (1, 0, 0, 0, 0)
BRICK = (0, 1, 0, 0, 0)
ORE = (0, 0, 0, 0, 1)
TWO_WOOD = (2, 0, 0, 0, 0)
TWO_ORE = (0, 0, 0, 0, 2)


def offer(hand, take, pay):
    game = opening()
    active, _, _, hero = game.state.colors
    game.state.board.player_port_resources_cache[hero] = set()
    set_hand(game, active, take)
    set_hand(game, hero, hand)
    game.execute(Action(active, T.OFFER_TRADE, take + pay))
    while game.state.current_color() != hero:
        game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
    return game, hero


def review(game, kind):
    move = next(a for a in game.playable_actions if a.action_type == kind)
    return reserve(game, game.playable_actions, move)


class ReserveTests(unittest.TestCase):
    def test_first_dangerous_seven(self):
        dry = ((0, 30),)
        self.assertEqual(discard_loss(7, 4, dry), 0)
        self.assertAlmostEqual(discard_loss(8, 4, dry), 4 * (1 - (5 / 6) ** 4))
        # Start on seven. Every non-seven pays one card before the next roll.
        self.assertAlmostEqual(discard_loss(7, 2, ((1, 30),)), 4 * (5 / 6) * (1 / 6))

    def test_robber_removes_production(self):
        game = opening()
        board = game.state.board
        hero = game.state.current_color()
        before = payout_weights(board, hero)
        self.assertEqual(sum(w for _, w in before), 30)
        board.robber_coordinate = next(coord for coord, tile in board.map.land_tiles.items()
                                        if tile.resource and any(board.buildings.get(n, (None,))[0] == hero
                                                                 for n in tile.nodes.values()))
        after = payout_weights(board, hero)
        self.assertLess(sum(x * w for x, w in after), sum(x * w for x, w in before))

    def test_development_identity_is_private_and_spent_cards_leave_the_pool(self):
        game = opening()
        s = game.state
        h, rival = s.colors[:2]
        key = sf.player_key(s, rival)
        hand = (4, 0, 0, 1, 0)
        base = exposure(s, h)(hand)
        s.player_state[key + "_KNIGHT_IN_HAND"] = 1
        unknown = exposure(s, h)(hand)
        self.assertAlmostEqual(unknown - base, .5 * 3 * 2 / 25)
        s.player_state[key + "_KNIGHT_IN_HAND"] = 0
        s.player_state[key + "_MONOPOLY_IN_HAND"] = 1
        self.assertEqual(unknown, exposure(s, h)(hand))
        s.player_state[key + "_MONOPOLY_IN_HAND"] = 0
        s.player_state[key + "_KNIGHT_IN_HAND"] = 1
        s.player_state[key + "_PLAYED_MONOPOLY"] = 2
        self.assertEqual(base, exposure(s, h)(hand))

    def test_active_rival_cannot_play_two_development_cards(self):
        g, h = offer((1, 1, 0, 2, 3), TWO_WOOD, ORE)
        s = g.state
        key = sf.player_key(s, s.colors[s.current_turn_index])
        s.player_state[key + "_KNIGHT_IN_HAND"] = 1
        before = exposure(s, h)(TWO_WOOD)
        s.player_state[key + "_HAS_PLAYED_DEVELOPMENT_CARD_IN_TURN"] = True
        self.assertLess(exposure(s, h)(TWO_WOOD), before)

    def test_refuse_a_larger_hand_that_loses_a_city(self):
        g, h = offer((1, 1, 0, 2, 3), TWO_WOOD, ORE)
        self.assertEqual(review(g, T.ACCEPT_TRADE).action_type, T.REJECT_TRADE)
        counter = Action(h, T.COUNTER_TRADE, TWO_WOOD + WHEAT)
        self.assertEqual(reserve(g, g.playable_actions, counter).action_type, T.REJECT_TRADE)

    def test_keep_risk_that_funds_a_city(self):
        g, _ = offer((3, 1, 0, 2, 1), TWO_ORE, WOOD)
        move = review(g, T.ACCEPT_TRADE)
        self.assertEqual(move.action_type, T.ACCEPT_TRADE)
        g.execute(move)

    def test_protect_two_probes_before_spending(self):
        g = opening()
        h = g.state.current_color()
        g.state.board.player_port_resources_cache[h] = set()
        set_hand(g, h, (1, 1, 0, 2, 4))
        move = Action(h, T.OFFER_TRADE, WHEAT + TWO_WOOD)
        for terms in (WOOD + BRICK, BRICK + WOOD):
            self.assertEqual(reserve(g, g.playable_actions, move), move)
            g.execute(Action(h, T.OFFER_TRADE, terms))
            answer(g, None)
        choice = reserve(g, g.playable_actions, move)
        self.assertEqual(choice.action_type, T.BUILD_CITY)
        g.execute(choice)

    def test_pay_only_for_a_funded_purchase(self):
        g = opening()
        h, r = g.state.colors[:2]
        g.state.board.player_port_resources_cache[h] = set()
        set_hand(g, h, (4, 0, 0, 2, 2))
        g.state.development_listdeck = []
        for c in g.state.colors[1:]:
            set_hand(g, c, (0,) * 5)
        set_hand(g, r, (0, 0, 0, 0, 17))
        self.assertEqual(review(g, T.END_TURN).action_type, T.END_TURN)
        set_hand(g, r, (0,) * 5)
        trade = review(g, T.END_TURN)
        self.assertEqual(trade.action_type, T.MARITIME_TRADE)
        self.assertEqual(trade.value, ("WOOD",) * 4 + ("ORE",))
        g.execute(trade)
        self.assertIn(T.BUILD_CITY, {a.action_type for a in g.playable_actions})

    def test_preserve_late_price(self):
        g, h = offer((1, 1, 0, 2, 3), TWO_WOOD, ORE)
        set_public_points(g, h, 8)
        self.assertEqual(review(g, T.ACCEPT_TRADE).action_type, T.ACCEPT_TRADE)

    def test_sites_still_confirms_and_builds_a_winning_road(self):
        g, h, rival = road_position()
        g.execute(Action(h, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, rival)
        for kind in (T.CONFIRM_TRADE, T.BUILD_ROAD):
            move = Candidate(h).decide(g, g.playable_actions)
            self.assertEqual(move.action_type, kind)
            g.execute(move)
        self.assertEqual(g.winning_color(), h)
