"""Settlement bottlenecks from OpenHex 5453c2fea56e41d7, turns 30 and 50."""

import unittest

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionRecord, ActionType as T

from bots.card_memory import HandMemory
from bots.trade_policy import PublicSeat, TradeTable
from evaluations.goal_settle import Candidate, bundle_offer
from .test_trades import opening, set_hand, set_public_points

BUNDLE = (0, 0, 0, 2, 0, 1, 1, 0, 0, 0)
SINGLE = (0, 0, 0, 1, 0, 0, 1, 0, 0, 0)


class SettlementTrade(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.state = self.game.state
        self.hero, self.supplier, *_ = self.state.colors
        set_public_points(self.game, self.hero, 5)
        self.road = Action(self.hero, T.BUILD_ROAD, (13, 34))
        self.state.board.player_port_resources_cache[self.hero] = set()
        self.offer = Action(self.hero, T.OFFER_TRADE, BUNDLE)
        self.single = Action(self.hero, T.OFFER_TRADE, SINGLE)

    def check(self, hand, alternative, *, split=False):
        # Known public production. Keep totals and player sizes identical
        # when switching from one supplier to two incompatible suppliers.
        a, b = (int(not split), int(split))
        cards = dict(zip(self.state.colors, (hand, (1, a, b, 0, 0),
                                              (0, b, a, 0, 0), (0, 0, 0, 0, 0)), strict=True))
        for player, counts in cards.items():
            set_hand(self.game, player, counts)
        memory = HandMemory(self.game, self.hero)
        memory.worlds = [cards]
        seats = tuple(PublicSeat(c, 5 if c == self.hero else 3, sum(h), holdings=h)
                      for c, h in cards.items())
        table = TradeTable(seats, self.hero, own_points=5, bank=tuple(self.state.resource_freqdeck))
        return bundle_offer(self.game, alternative, table, memory)

    def test_turn_50_fund_the_road_and_house(self):
        offer = self.check((1, 1, 1, 3, 0), self.road)
        self.assertEqual(offer, self.offer)
        self.assertTrue(is_valid_action(self.game.playable_actions, self.state, offer))
        self.game.execute(offer)
        while self.state.current_color() != self.hero:
            response = T.ACCEPT_TRADE if self.state.current_color() == self.supplier else T.REJECT_TRADE
            self.game.execute(next(a for a in self.game.playable_actions if a.action_type == response))
        for kind in (T.CONFIRM_TRADE, T.BUILD_ROAD, T.BUILD_SETTLEMENT):
            move = Candidate(self.hero).decide(self.game, self.game.playable_actions)
            self.assertEqual(move.action_type, kind)
            self.game.execute(move)
        self.assertIn(34, self.state.board.buildings)

    def test_turn_30_fallback_after_cheaper_attempt(self):
        self.assertIsNone(self.check((1, 1, 1, 6, 0), self.single))
        self.state.action_records.append(ActionRecord(self.single, None))
        self.assertIsNone(self.check((1, 1, 1, 6, 0), self.road))
        self.game.execute(self.road)
        trade = Action(self.hero, T.MARITIME_TRADE, ("WHEAT",) * 4 + ("ORE",))
        self.assertEqual(self.check((0, 0, 1, 6, 0), trade), self.offer)
        self.state.action_records.append(ActionRecord(self.offer, None))
        self.assertIsNone(self.check((0, 0, 1, 6, 0), trade))

    def test_no_single_supplier_or_no_surplus(self):
        self.assertIsNone(self.check((1, 1, 1, 3, 0), self.road, split=True))
        self.assertIsNone(self.check((1, 1, 1, 2, 0), self.road))

    def test_no_trade_if_port_already_funds_build(self):
        self.state.board.player_port_resources_cache[self.hero] = {"WHEAT"}
        self.assertIsNone(self.check((1, 1, 1, 5, 0), self.road))
