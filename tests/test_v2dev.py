"""Test post-roll Monopoly sequencing using the roll 21 economic position."""
import unittest

from catanatron import Color, Game, state_functions as sf
from catanatron.game import is_valid_action
from catanatron.models.actions import generate_playable_actions
from catanatron.models.enums import Action, ActionPrompt, ActionType as T
from catanatron.models.player import HumanPlayer

from bots.endgame import rates
from bots.v23 import shortage
from evaluations.goal_v2dev import Candidate, proposal
from .test_trades import set_hand, set_public_points

R, B, W, O = Color.RED, Color.BLUE, Color.WHITE, Color.ORANGE
BID = Action(R, T.OFFER_TRADE, (0, 0, 0, 0, 3, 0, 0, 0, 1, 0))
HAUL = Action(R, T.PLAY_MONOPOLY, "ORE")


def turn21():
    """OpenHex d59a0f00d5b743ed, public bank and Red position before offer 93."""
    game = Game([HumanPlayer(c) for c in Color], seed=1)
    s = game.state
    for n in (10, 39, 28):
        s.board.build_settlement(R, n, True)
        sf.build_settlement(s, R, n, True)
    s.board.build_city(R, 10)
    sf.build_city(s, R, 10)
    for edge in ((10, 29), (39, 41), (28, 29)):
        s.board.build_road(R, edge)
        sf.build_road(s, R, edge, True)
    s.board.player_port_resources_cache[R] = {"WOOD", "BRICK"}
    s.current_prompt = ActionPrompt.PLAY_TURN
    s.current_turn_index = s.current_player_index = s.colors.index(R)
    s.is_initial_build_phase = False
    key = sf.player_key(s, R) + "_"
    s.player_state[key + "HAS_ROLLED"] = True
    s.player_state[key + "MONOPOLY_OWNED_AT_START"] = True
    s.player_state[key + "MONOPOLY_IN_HAND"] = 1
    s.development_listdeck.remove("MONOPOLY")
    for c, cards in ((R, (0, 0, 5, 2, 6)), (B, (0, 1, 0, 1, 0)),
                     (W, (1, 0, 1, 0, 2)), (O, (0, 0, 3, 0, 5))):
        set_hand(game, c, cards)
    s.resource_freqdeck = [18, 18, 10, 16, 6]
    return game


def choose(game, limit=None):
    # OpenHex creates a new instance at each request.
    bot = Candidate(R)
    bot.budget = 0
    bot.limit = limit
    action = bot.decide(game, game.playable_actions)
    assert is_valid_action(game.playable_actions, game.state, action)
    return action


def answer(game, accept):
    game.execute(BID)
    while game.state.current_color() != R:
        kind = T.ACCEPT_TRADE if accept and game.state.current_color() == B else T.REJECT_TRADE
        game.execute(next(a for a in game.playable_actions if a.action_type == kind))


class Development(unittest.TestCase):
    def test_sale_increases_affordable_purchases(self):
        game = turn21()
        s = game.state
        self.assertEqual(choose(game), BID)
        answer(game, True)
        confirmation = choose(game)
        self.assertEqual(confirmation, Action(R, T.CONFIRM_TRADE, BID.value + (B,)))
        game.execute(confirmation)
        self.assertEqual(choose(game, limit=0), HAUL)
        game.execute(HAUL)
        hand = tuple(sf.get_player_freqdeck(s, R))
        self.assertEqual(hand, (0, 0, 5, 3, 13))
        self.assertEqual(sum(sf.get_player_freqdeck(s, c)[4] for c in (B, W, O)), 0)
        cost = (0, 0, 1, 5, 7)  # Two upgrades and one development card.
        self.assertEqual(shortage(hand, cost, rates(s.board, R), s.resource_freqdeck), 0)
        self.assertEqual(shortage((0, 0, 5, 2, 13), cost, rates(s.board, R), s.resource_freqdeck), 1)

    def test_convert_no_further_bids(self):
        game = turn21()
        answer(game, True)
        game.execute(choose(game))
        game.execute(choose(game))
        purchases = []
        for _ in range(5):
            move = choose(game)
            purchases.append(move.action_type)
            game.execute(move)
        self.assertCountEqual(purchases, [T.BUILD_CITY] * 2 + [T.MARITIME_TRADE] * 2
                              + [T.BUY_DEVELOPMENT_CARD])

    def test_daddy_o_loss_roll_29(self):
        # 319ab9757f6f4561. Blue has a generic port and a site at node 43.
        game = Game([HumanPlayer(c) for c in Color], seed=1)
        s = game.state
        for n in (19, 32):
            s.board.build_settlement(B, n, True)
            sf.build_settlement(s, B, n, True)
        s.board.build_city(B, 19)
        sf.build_city(s, B, 19)
        for edge in ((19, 21), (11, 32), (21, 43)):
            s.board.build_road(B, edge)
        s.board.player_port_resources_cache[B] = {None}
        s.resource_freqdeck = [19, 4, 17, 18, 17]
        self.assertEqual(proposal(s, B, (0, 5, 1, 0, 1)), (0, 3, 0, 0, 0, 0, 0, 0, 1, 0))
        cost = (0, 0, 1, 3, 4)  # City and one draw.
        for wheat in (0, 1):
            cards = (0, 15, 1, wheat, 1)
            self.assertEqual(shortage(cards, cost, rates(s.board, B), s.resource_freqdeck),
                             1 - wheat)

    def test_no_repeat_after_decline(self):
        game = turn21()
        answer(game, False)
        if any(a.action_type == T.CANCEL_TRADE for a in game.playable_actions):
            game.execute(choose(game))
        self.assertEqual(choose(game), HAUL)
        game.execute(HAUL)
        self.assertEqual(tuple(sf.get_player_freqdeck(game.state, R)), (0, 0, 5, 2, 13))

    def test_do_not_confirm_different_payment(self):
        game = turn21()
        answer(game, True)
        other = (0, 0, 1, 0, 2, 0, 0, 0, 1, 0)
        game.playable_actions = [Action(R, T.CANCEL_TRADE, None),
                                 Action(R, T.CONFIRM_TRADE, other + (B,))]
        self.assertEqual(choose(game).action_type, T.CANCEL_TRADE)

    def test_public_equivalence(self):
        game = turn21()
        first = choose(game)
        set_hand(game, B, (0, 0, 1, 0, 1))
        set_hand(game, W, (1, 1, 0, 1, 1))
        self.assertEqual(choose(game), first)

    def test_no_sale_before_roll_or_with_new_card(self):
        for flag in ("HAS_ROLLED", "MONOPOLY_OWNED_AT_START"):
            game = turn21()
            s = game.state
            s.player_state[sf.player_key(s, R) + "_" + flag] = False
            game.playable_actions = generate_playable_actions(s)
            self.assertNotEqual(choose(game), BID)

    def test_deadline_and_closeout(self):
        game = turn21()
        self.assertNotEqual(choose(game, limit=0), BID)
        set_public_points(game, R, 8)
        self.assertIsNone(proposal(game.state, R, sf.get_player_freqdeck(game.state, R)))
