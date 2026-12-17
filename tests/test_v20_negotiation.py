import unittest
from unittest.mock import patch

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T
from catanatron.state_functions import get_player_freqdeck

from bots.counter_value import confirmation
from bots.land_strategy import CITY
from bots.v20_7 import Fast27
from bots.v20_negotiation import Credible, Consistent, Fast211, revised_terms, possible
from evaluations.fit_counter_value import examples
from evaluations.v20_cycle import trade_stats
from .test_trades import opening, set_hand


class NegotiationTests(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.hero, self.partner, self.other, self.last = self.game.state.colors
        for c in self.game.state.colors:
            set_hand(self.game, c, (0,)*5)
        set_hand(self.game, self.hero, (1, 1, 0, 2, 2))
        set_hand(self.game, self.partner, (0, 0, 0, 0, 1))
        self.original = (1,0,0,0,0, 0,0,0,0,1)
        self.revised = (0,1,0,0,0, 0,0,0,0,1)

    def test_confirmed_counter_replaces_quoted_price(self):
        game = self.game
        game.execute(Action(self.hero, T.OFFER_TRADE, self.original))
        game.execute(Action(self.partner, T.COUNTER_TRADE, self.revised))
        for _ in range(2):
            game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
        game.execute(next(a for a in game.playable_actions if a.action_type == T.CONFIRM_TRADE))
        bot = Credible(self.hero)
        with patch.object(bot, "select_move", return_value=game.playable_actions[0]) as choose:
            bot.decide(game, game.playable_actions)
        table = choose.call_args.args[-1]
        self.assertEqual(table.confirmed_offer, self.revised)
        self.assertIn(self.original, table.recently_declined)
        self.assertEqual(trade_stats([r.action for r in game.state.action_records], self.partner)["CLOSED_COUNTER_TRADE"], 1)

    def test_unavailable_resource_and_split_supply(self):
        state = self.game.state
        hand = get_player_freqdeck(state, self.hero)
        self.assertTrue(possible(state, self.hero, hand, self.original[5:]))
        self.assertFalse(possible(state, self.hero, hand, (0,1,0,0,0)))
        set_hand(self.game, self.other, (1,0,0,0,0))
        self.assertFalse(possible(state, self.hero, hand, (1,0,0,0,1)))

    def test_counter_requires_original_and_new_payment_to_coexist(self):
        set_hand(self.game, self.hero, (1,0,0,0,0))
        set_hand(self.game, self.other, (0,1,0,0,0))
        self.game.execute(Action(self.hero, T.OFFER_TRADE, self.original))
        reply = Action(self.partner, T.COUNTER_TRADE, self.revised)
        with patch.object(Fast27, "decide", return_value=reply):
            self.assertEqual(Credible(self.partner).decide(self.game, self.game.playable_actions).action_type,
                             T.REJECT_TRADE)

    def test_retry_never_spends_city_or_repeats(self):
        prices = list(revised_terms((1,1,0,2,2), CITY, self.original, (4,)*5))
        self.assertIn(self.revised, prices)
        self.assertNotIn(self.original, prices)
        self.assertTrue(all(p[3] == p[4] == 0 for p in prices))

    def test_labels_distinguish_cancel_and_partner(self):
        records = [[("RED","OFFER_TRADE", self.original)],
                   [("BLUE","COUNTER_TRADE",self.revised)],
                   [("WHITE","COUNTER_TRADE",self.revised)]]
        yes = records + [[("RED","CONFIRM_TRADE",self.revised+("BLUE",))]]
        no = records + [[("RED","CANCEL_TRADE",None)]]
        self.assertEqual([y for _,y in examples(yes+no)], [1,0,0,0])
        p = confirmation(self.original, self.revised)
        self.assertTrue(0 < p < 1)
        self.assertEqual(p, confirmation(self.original+(0,), self.revised))

    def test_offer_that_can_pay_for_a_city_remains_legal(self):
        move = Consistent(self.hero).decide(self.game, self.game.playable_actions)
        self.assertTrue(is_valid_action(self.game.playable_actions, self.game.state, move))
        self.assertEqual(move.action_type, T.OFFER_TRADE)

    def test_cancel_after_yes_is_scoped_to_one_offer(self):
        offer = Action(self.hero, T.OFFER_TRADE, self.original)
        cancel = Action(self.hero, T.CANCEL_TRADE, None)
        yes = Action(self.partner, T.ACCEPT_TRADE, self.original)
        counter = Action(self.partner, T.COUNTER_TRADE, self.revised)
        stats = trade_stats([offer, yes, cancel, offer, counter, cancel], self.hero)
        self.assertEqual(stats["CANCEL_AFTER_YES"], 1)
        self.assertEqual(stats["CANCEL_TRADE"], 2)

    def test_preflight_skips_offer_if_even_a_yes_would_be_refused(self):
        game = self.game
        from bots.bot import choose
        def refuse(color, hand, board, actions, offered, table):
            if any(a.action_type == T.CONFIRM_TRADE for a in actions):
                self.assertEqual([a.value[10] for a in actions if a.action_type == T.CONFIRM_TRADE],
                                 [self.partner])
                return next(a for a in actions if a.action_type == T.CANCEL_TRADE)
            return choose(color, hand, board, actions, offered, table)
        with patch("bots.bot.choose", side_effect=refuse) as check:
            move = Fast211(self.hero).decide(game, game.playable_actions)
        self.assertEqual(check.call_count, 2)
        self.assertNotEqual(move.action_type, T.OFFER_TRADE)
        self.assertTrue(is_valid_action(game.playable_actions, game.state, move))

    def test_hidden_resource_swap_does_not_change_price(self):
        game = self.game
        set_hand(game, self.partner, (0,0,0,0,2))
        set_hand(game, self.other, (0,1,0,0,1))
        before = Fast211(self.hero).decide(game, game.playable_actions)
        set_hand(game, self.partner, (0,1,0,0,1))
        set_hand(game, self.other, (0,0,0,0,2))
        self.assertEqual(before.action_type, T.OFFER_TRADE)
        self.assertEqual(before, Fast211(self.hero).decide(game, game.playable_actions))
