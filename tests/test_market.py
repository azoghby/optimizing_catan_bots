import unittest

from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import state_to_json, state_from_json

from bots.practice import repeated_counter
from bots.v25 import market
from browser.engine import Normal, Expert
from tests.test_trades import opening, set_hand


class NegotiationMemory(unittest.TestCase):
    def setUp(self):
        g = self.game = opening()
        p, c, other, last = g.state.colors
        self.hero = c
        set_hand(g, p, (1, 1, 0, 2, 2))
        set_hand(g, c, (0, 0, 0, 0, 1))
        for seat in (other, last):
            set_hand(g, seat, (0,) * 5)
        self.offer = Action(p, T.OFFER_TRADE, (1,0,0,0,0, 0,0,0,0,1))
        self.counter = Action(c, T.COUNTER_TRADE, (1,1,0,0,0, 0,0,0,0,1))
        g.execute(self.offer)

    def close(self, kind):
        g = self.game
        g.execute(self.counter)
        for k in (T.REJECT_TRADE, T.REJECT_TRADE, kind):
            g.execute(next(a for a in g.playable_actions if a.action_type == k))

    def test_resend_after_cancel_and_reload(self):
        g = self.game
        for cls in Normal, Expert:
            self.assertEqual(cls(self.hero).decide(g, g.playable_actions), self.counter)
        self.close(T.CANCEL_TRADE)
        for _ in range(2):
            g.execute(self.offer)
            for cls in Normal, Expert:
                restored = state_from_json(state_to_json(g), [cls(c) for c in g.state.colors])
                reply = cls(self.hero).decide(restored, restored.playable_actions)
                self.assertEqual(reply.action_type, T.REJECT_TRADE)
            for _ in range(3):
                g.execute(next(a for a in g.playable_actions if a.action_type == T.REJECT_TRADE))

    def test_fresh_prices_and_changed_position(self):
        self.close(T.CANCEL_TRADE)
        g = self.game
        g.execute(self.offer)
        alternate = Action(self.hero, T.COUNTER_TRADE, (0,1,0,0,0, 0,0,0,0,1))
        self.assertFalse(repeated_counter(g.state, alternate))
        self.close(T.CONFIRM_TRADE)
        self.assertFalse(repeated_counter(g.state, self.counter))

    def test_competitor_and_conditional_supply(self):
        s = self.game.state
        p, c, other, last = s.colors
        worlds = {p: [(1,0,0,2,2), (0,1,0,2,2)], other: [(0,0,0,0,1)]*2,
                  last: [(0,)*5]*2}
        quote = market(s, c, worlds)
        self.assertEqual(quote.competition, .5)
        self.assertLess(quote.fill_factor(self.counter.value), .5)
        self.game.execute(next(a for a in self.game.playable_actions if a.action_type == T.ACCEPT_TRADE))
        self.assertEqual(market(s, other, worlds).competition, 1)
