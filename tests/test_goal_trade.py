"""Public-supply negotiation tests for Expert's OpenHex trial."""

import unittest

from catanatron.models.enums import Action, ActionType as T

from bots.trade_policy import PublicSeat, TradeTable
from evaluations.goal_trade import Candidate, reconcile_supply, targeted_offer
from .test_trades import opening, set_hand, set_public_points


class TestGoalTrade(unittest.TestCase):
    def position(self):
        game = opening()
        hero, peer, other, third = game.state.colors
        # Final Expert hand on roll 52 in OpenHex game 3218543055a24830.
        # The other seats are a synthetic test of supply and acceptance.
        set_hand(game, peer, (0, 0, 0, 3, 1))
        set_hand(game, other, (2, 0, 1, 0, 0))
        set_hand(game, third, (0, 0, 0, 1, 0))
        set_hand(game, hero, (0, 1, 0, 1, 3))
        set_public_points(game, hero, 5)
        return game, hero, peer

    def test_exchange_for_city_uses_only_spare_brick(self):
        game, hero, peer = self.position()
        offer = Candidate(hero).decide(game, game.playable_actions)
        self.assertEqual(offer.action_type, T.OFFER_TRADE)
        self.assertEqual(offer.value, (0, 1, 0, 0, 0, 0, 0, 0, 1, 0))
        game.execute(offer)
        for _ in range(3):
            response = T.ACCEPT_TRADE if game.state.current_color() == peer else T.REJECT_TRADE
            game.execute(next(a for a in game.playable_actions if a.action_type == response))
        confirm = Candidate(hero).decide(game, game.playable_actions)
        self.assertEqual(confirm.action_type, T.CONFIRM_TRADE)
        game.execute(confirm)
        self.assertEqual(Candidate(hero).decide(game, game.playable_actions).action_type, T.BUILD_CITY)

    def test_no_retry_after_everyone_declines(self):
        game, hero, _ = self.position()
        game.execute(Candidate(hero).decide(game, game.playable_actions))
        for _ in range(3):
            game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
        self.assertNotEqual(Candidate(hero).decide(game, game.playable_actions).action_type, T.OFFER_TRADE)

    def test_no_offer_for_absent_supply_or_unavailable_project(self):
        game, hero, peer = self.position()
        hand = (1, 0, 1, 0, 1)
        seats = (PublicSeat(hero, 3, 3), PublicSeat(peer, 3, 2, holdings=(0, 0, 0, 2, 0)))
        for deck, bank in ((False, (18, 19, 18, 17, 18)), (True, (16, 19, 18, 19, 18))):
            table = TradeTable(seats, hero, own_points=3, bank=bank)
            self.assertIsNone(targeted_offer(game.state.board, hero, hand, table, deck, None,
                                             Action(hero, T.END_TURN, None)))

    def test_supply_fit_respects_hand_sizes_and_absent_resources(self):
        game, hero, peer = self.position()
        other = game.state.colors[2]
        seats = (PublicSeat(hero, 4, 5), PublicSeat(peer, 2, 2, holdings=(1, 1, 0, 0, 0)),
                 PublicSeat(other, 2, 4, holdings=(2, 2, 0, 0, 0)))
        table = TradeTable(seats, hero, bank=(16, 18, 19, 15, 16))
        fitted = reconcile_supply(hero, (0, 1, 0, 1, 3), table)
        for seat in fitted.seats[1:]:
            self.assertAlmostEqual(sum(seat.holdings), seat.hand_size)
            self.assertEqual(seat.holdings[1], 0)
        self.assertAlmostEqual(sum(s.holdings[3] for s in fitted.seats[1:]), 3)
        self.assertEqual(table.seats[1].holdings[3], 0)
