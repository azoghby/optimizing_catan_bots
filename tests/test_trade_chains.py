"""Reproduce domestic -> bank -> build and bounded repeat negotiation."""
from importlib import import_module
import sys
from tempfile import TemporaryDirectory
import unittest

from catanatron import Game, Color
from catanatron.models.enums import Action, ActionRecord, ActionType as T
from bots.land_strategy import CITY
from bots.player import BotPlayer
from .test_trades import decide, opening, set_hand
from bots.trade_policy import build_premium
from versions import export_policy


def one_supplier(game, hand, supplier):
    actor, partner, *others = game.state.colors
    for other in others:
        set_hand(game, other, (0,) * 5)
    set_hand(game, partner, supplier)
    set_hand(game, actor, hand)
    return actor


def finish_turn(game):
    moves = []
    for _ in range(30):
        action = decide(game)
        moves.append(action)
        game.execute(action)
        if action.action_type == T.END_TURN:
            return moves
    raise AssertionError('negotiation did not terminate')


class TradeChainTests(unittest.TestCase):
    def test_fifth_sheep_pays_four_and_still_leaves_one_for_settlement(self):
        for brick in (0, 6):
            with self.subTest(brick=brick):
                game = opening()
                c = game.state.current_color()
                for edge in ((13, 34), (33, 34)):
                    game.state.board.build_road(c, edge)
                one_supplier(game, (2, 0, 4, 2, 0), (0, brick, 6, 0, 0))
                own = [a for a in finish_turn(game) if a.color == c]
                self.assertEqual(own[0].value, ((1, 0, 0, 0, 0, 0, 1, 0, 0, 0) if brick
                                                else (1, 0, 0, 0, 0, 0, 0, 1, 0, 0)))
                kinds = [a.action_type for a in own]
                self.assertEqual(kinds[:2], [T.OFFER_TRADE, T.CONFIRM_TRADE])
                if brick:
                    self.assertEqual(kinds[2], T.BUILD_SETTLEMENT)
                else:
                    self.assertEqual(own[2].value, ('SHEEP',) * 4 + ('BRICK',))
                    self.assertEqual(kinds[3], T.BUILD_SETTLEMENT)

    def test_owned_port_changes_the_number_of_sheep_needed_for_a_city(self):
        for port, ratio in ((None, 3), ('SHEEP', 2)):
            with self.subTest(ratio=ratio):
                game = Game([BotPlayer(c) for c in Color], seed=0)
                game.execute(next(a for a in game.playable_actions if a.value in game.state.board.map.port_nodes[port]))
                while game.state.is_initial_build_phase:
                    game.execute(game.playable_actions[0])
                roll = Action(game.state.current_color(), T.ROLL, None)
                game.execute(roll, action_record=ActionRecord(roll, (1, 1)))
                c = one_supplier(game, (0, 1, ratio - 1, 2, 2), (0, 0, 6, 0, 0))
                own = [a for a in finish_turn(game) if a.color == c]
                self.assertEqual([a.action_type for a in own[:4]],
                                 [T.OFFER_TRADE, T.CONFIRM_TRADE, T.MARITIME_TRADE, T.BUILD_CITY])
                self.assertEqual(own[2].value, ('SHEEP',) * ratio + (None,) * (4-ratio) + ('ORE',))

    def test_unavailable_ore_has_no_immediate_city_premium(self):
        hand = (0, 0, 4, 2, 2)
        goals = [(CITY, 2.5)]
        self.assertGreater(build_premium(hand, goals, (4,) * 5, (10,) * 5), 0.)
        self.assertEqual(build_premium(hand, goals, (4,) * 5, (10, 10, 10, 10, 0)), 0.)

    def test_followup_must_still_pay_for_build_and_cannot_start_a_third_offer(self):
        for counter in (False, True):
            with self.subTest(counter=counter):
                game = opening()
                actor = one_supplier(game, (0, 2, 0, 0, 5), (0, 0, 0, 6, 0))
                game.execute(Action(actor, T.OFFER_TRADE, (0, 0, 0, 0, 1, 0, 0, 0, 1, 0)))
                for kind in (T.ACCEPT_TRADE, T.REJECT_TRADE, T.REJECT_TRADE, T.CONFIRM_TRADE, T.OFFER_TRADE):
                    move = decide(game)
                    self.assertEqual(move.action_type, kind)
                    game.execute(move)
                self.assertEqual(move.value, (0, 1, 0, 0, 0, 0, 0, 0, 1, 0))
                if counter:
                    # The partner now proposes ore instead of the wheat needed
                    # to build. This would simply leave more unspendable ore.
                    game.execute(Action(game.state.current_color(), T.COUNTER_TRADE, (0, 1, 0, 0, 0, 0, 0, 0, 0, 1)))
                rest = [a.action_type for a in finish_turn(game) if a.color == actor]
                self.assertNotIn(T.OFFER_TRADE, rest)
                self.assertIn(T.CANCEL_TRADE if counter else T.BUILD_CITY, rest)

    def test_frozen_wheat_port_position_needs_a_premium_to_gain_a_city(self):
        # Replay an archived trajectory without requiring the user's game data.
        with TemporaryDirectory() as directory:
            export_policy(directory, 'v_15', 'premium_test_v15')
            sys.path.insert(0, directory)
            try:
                frozen = import_module('premium_test_v15.player').BotPlayer
                game = Game([frozen(c) for c in Color], seed=564232)
                for _ in range(103):
                    game.play_tick()
                white = game.state.current_color()
                self.assertEqual(white, Color.WHITE)
                game.state.players = [BotPlayer(c) if c == white else frozen(c) for c in game.state.colors]
                premium = decide(game)
                self.assertEqual(premium, Action(white, T.OFFER_TRADE, (0, 0, 2, 0, 0, 0, 0, 0, 1, 0)))
                cheaper = game.copy()
                cheaper.execute(Action(white, T.OFFER_TRADE, (0, 0, 1, 0, 0, 0, 0, 0, 1, 0)))
                self.assertNotIn(T.BUILD_CITY, [a.action_type for a in finish_turn(cheaper)])
                game.execute(premium)
                own = [a.action_type for a in finish_turn(game) if a.color == white]
                self.assertEqual(own, [T.CONFIRM_TRADE, T.MARITIME_TRADE, T.BUILD_CITY, T.END_TURN])
            finally:
                sys.path.remove(directory)
