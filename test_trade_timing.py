"""Trade timing through the same player and action prompts used by the browser."""
import unittest

from catanatron.models.enums import Action, ActionType as T

from test_trades import decide, opening, set_hand, set_public_points


class TradeTiming(unittest.TestCase):
    def position(self, hand=(2, 0, 0, 2, 3)):
        game = opening()
        actor, *others = game.state.colors
        set_hand(game, actor, hand)
        for other in others:
            set_hand(game, other, (0, 2, 2, 1, 2))
        return game, actor

    def test_trade_surplus_then_build_city(self):
        game, actor = self.position()
        offer = decide(game)
        self.assertEqual(offer.action_type, T.OFFER_TRADE)
        self.assertEqual(offer.value[:5], (1, 0, 0, 0, 0))
        game.execute(offer)
        for kind in (T.ACCEPT_TRADE, T.REJECT_TRADE, T.REJECT_TRADE):
            game.execute(next(a for a in game.playable_actions if a.action_type == kind))
        confirm = decide(game)
        self.assertEqual(confirm.action_type, T.CONFIRM_TRADE)
        game.execute(confirm)
        self.assertEqual(decide(game).action_type, T.BUILD_CITY)

    def test_same_opponent_accepts_before_city_and_declines_after(self):
        game, actor = self.position()
        set_public_points(game, actor, 8)
        for other in game.state.colors[1:]:
            set_hand(game, other, (0,0,3,1,2))
        later = game.copy()
        offer = decide(game)
        self.assertEqual(offer.action_type, T.OFFER_TRADE)
        game.execute(offer)
        self.assertEqual(decide(game).action_type, T.ACCEPT_TRADE)

        later.execute(next(a for a in later.playable_actions if a.action_type == T.BUILD_CITY))
        later.execute(offer)
        self.assertEqual(decide(later).action_type, T.REJECT_TRADE)

    def test_trade_then_settle_reachable_site(self):
        game, actor = self.position()
        for edge in ((13,34), (33,34)):
            game.state.board.build_road(actor, edge)
        set_hand(game, actor, (3,1,1,1,0))
        offer = decide(game)
        self.assertEqual(offer.action_type, T.OFFER_TRADE)
        game.execute(offer)
        for kind in (T.ACCEPT_TRADE, T.REJECT_TRADE, T.REJECT_TRADE):
            game.execute(next(a for a in game.playable_actions if a.action_type == kind))
        confirm = decide(game)
        self.assertEqual(confirm.action_type, T.CONFIRM_TRADE)
        game.execute(confirm)
        self.assertEqual(decide(game).action_type, T.BUILD_SETTLEMENT)

    def test_counter_cannot_spend_ore_reserved_for_city(self):
        game, actor = self.position()
        offer = decide(game)
        game.execute(offer)
        terms = (0, 0, 0, 0, 1) + tuple(offer.value[5:])
        game.execute(Action(game.state.current_color(), T.COUNTER_TRADE, terms))
        for _ in range(2):
            game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
        self.assertEqual(decide(game).action_type, T.CANCEL_TRADE)
        game.execute(decide(game))
        self.assertEqual(decide(game).action_type, T.BUILD_CITY)

    def test_take_winning_city_or_build_without_surplus(self):
        game, actor = self.position()
        set_public_points(game, actor, 9)
        self.assertEqual(decide(game).action_type, T.BUILD_CITY)
        game, _ = self.position((0, 0, 0, 2, 3))
        self.assertEqual(decide(game).action_type, T.BUILD_CITY)
