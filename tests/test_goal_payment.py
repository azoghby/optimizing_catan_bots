"""Check that a feasible final price is spent and cannot create a bargaining loop."""
from dataclasses import replace
import unittest

from catanatron.models.enums import Action, ActionType as T

from bots.card_memory import HandMemory
from bots.practice import Expert
from bots.trade_policy import PublicSeat, TradeTable
from bots.v20_5 import PlanningBoard
from evaluations.goal_guarded import Candidate as Guarded
from evaluations.goal_payment import Candidate, payment_offer, projects
from .test_trades import opening, set_hand

EMPTY = (0,) * 5
ORE = (0, 0, 0, 0, 1)
WOOD = (1, 0, 0, 0, 0)
BRICK = (0, 1, 0, 0, 0)


class Combined(Candidate, Guarded):
    pass


class PaymentTests(unittest.TestCase):
    def deal(self, hand, supplier=(0, 0, 0, 0, 3), other=EMPTY, threat=2):
        self.game = opening()
        self.hero, self.supplier, *_ = self.game.state.colors
        self.cards = dict(zip(self.game.state.colors, (hand, supplier, other, EMPTY)))
        for c, h in self.cards.items():
            set_hand(self.game, c, h)
        self.table = TradeTable(tuple(PublicSeat(c, threat if c == self.supplier else 2, sum(h), holdings=h)
                                      for c,h in self.cards.items()), self.hero, own_points=2,
                                bank=tuple(self.game.state.resource_freqdeck))
        self.memory = HandMemory(self.game, self.hero)
        self.memory.worlds = [self.cards]

    def decide(self, cls=Candidate):
        bot = cls(self.hero)
        bot.budget = 0
        memory = bot._hand_memory = HandMemory(self.game, self.hero)
        memory.read(self.game)
        memory.worlds = [self.cards]
        return bot.decide(self.game, self.game.playable_actions)

    def respond(self, offer, supplier_accepts=False):
        self.game.execute(offer)
        while self.game.state.current_color() != self.hero:
            accept = supplier_accepts and self.game.state.current_color() == self.supplier
            response = T.ACCEPT_TRADE if accept else T.REJECT_TRADE
            self.game.execute(next(a for a in self.game.playable_actions if a.action_type == response))

    def test_retry_then_confirm_and_upgrade(self):
        self.deal((1,0,0,2,2))
        self.respond(Action(self.hero, T.OFFER_TRADE, WOOD + (0,0,0,0,2)))
        self.assertEqual(self.decide(Expert).action_type, T.END_TURN)
        offer = self.decide(Combined)
        self.assertEqual(offer, Action(self.hero, T.OFFER_TRADE, WOOD + ORE))
        self.respond(offer, True)
        confirm = self.decide(Combined)
        self.assertEqual(confirm.action_type, T.CONFIRM_TRADE)
        self.game.execute(confirm)
        self.assertEqual(Combined(self.hero).decide(self.game, self.game.playable_actions).action_type,
                         T.BUILD_CITY)

    def test_only_one_revision_after_a_refusal(self):
        self.deal((1,1,0,2,2))
        self.respond(Action(self.hero, T.OFFER_TRADE, WOOD + ORE))
        offer = payment_offer(self.game, self.hero, self.table, self.memory)
        self.assertEqual(offer.value, BRICK + ORE)
        self.respond(offer)
        self.assertIsNone(payment_offer(self.game, self.hero, self.table, self.memory))

    def test_no_repetition_or_premium(self):
        self.deal((1,0,0,2,2))
        self.respond(Action(self.hero, T.OFFER_TRADE, WOOD + ORE))
        self.assertIsNone(payment_offer(self.game, self.hero, self.table, self.memory))

    def test_cannot_pool_two_suppliers(self):
        self.deal((0,2,0,2,1), ORE, ORE)
        self.assertIsNone(payment_offer(self.game, self.hero, self.table, self.memory))
        self.deal((0,2,0,2,1), (0,0,0,0,2))
        self.assertEqual(payment_offer(self.game, self.hero, self.table, self.memory).value,
                         (0,2,0,0,0,0,0,0,0,2))

    def test_do_not_offer_to_leader_unless_we_can_win(self):
        self.deal((1,0,0,2,2), threat=8)
        self.assertIsNone(payment_offer(self.game, self.hero, self.table, self.memory))
        table = replace(self.table, own_points=9)
        self.assertEqual(payment_offer(self.game, self.hero, table, self.memory).value, WOOD + ORE)

    def test_development_only_if_in_stock(self):
        self.deal((1,0,1,1,0))
        self.assertEqual(payment_offer(self.game, self.hero, self.table, self.memory).value, WOOD + ORE)
        self.game.state.development_listdeck.clear()
        self.assertIsNone(payment_offer(self.game, self.hero, self.table, self.memory))

    def test_unknown_hand_swap_cannot_change_price(self):
        self.deal((1,0,0,2,2), ORE, BRICK)
        first = payment_offer(self.game, self.hero, self.table, self.memory)
        self.assertIsNotNone(first)
        set_hand(self.game, self.supplier, BRICK)
        set_hand(self.game, self.game.state.colors[2], ORE)
        self.assertEqual(payment_offer(self.game, self.hero, self.table, self.memory), first)

    def test_original_development_purchase_is_preserved(self):
        self.deal((0,1,1,2,1))
        self.respond(Action(self.hero, T.OFFER_TRADE, BRICK + (0,0,0,0,3)))
        self.assertEqual(self.decide().action_type, T.BUY_DEVELOPMENT_CARD)

    def test_search_only_roads_that_change_the_award(self):
        self.deal((1,0,1,1,0))
        board = PlanningBoard.snapshot(self.game.state.board)
        self.assertFalse(any(p == 2 for _, p in projects(board, self.hero, 4, False)))
        from .test_goal_swing import turn68, W
        board = PlanningBoard.snapshot(turn68()[0].state.board)
        self.assertIn(((1,1,0,0,0),2), list(projects(board, W, 2, False)))
