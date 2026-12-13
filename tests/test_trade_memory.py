"""Distinguish a partner who couldn't pay from one who repeatedly refused."""
import unittest

from catanatron.models.enums import Action, ActionType as T
from bots.card_memory import HandMemory
from .test_trades import decide, opening, set_hand
from evaluations.eval_trade_styles import styled_decision


class TradeMemoryTests(unittest.TestCase):
    def test_refusal_counts_only_in_worlds_that_could_pay(self):
        game = opening()
        actor, partner, *_ = game.state.colors
        memory = HandMemory(game, actor)
        terms = (0, 1, 0, 0, 0, 0, 0, 0, 1, 0)
        memory.update(Action(actor, T.OFFER_TRADE, terms))
        reject = Action(partner, T.REJECT_TRADE, terms)
        memory.update(reject)
        self.assertEqual(memory.trade_responses[partner], [0., 0.])
        for world in memory.worlds:
            world[partner][3] = 1
        memory.update(reject)
        self.assertEqual(memory.trade_responses[partner], [0., 1.])
        memory.update(Action(partner, T.ACCEPT_TRADE, terms))
        self.assertEqual(memory.trade_responses[partner], [1., 1.])
        fresh = HandMemory(game, actor)
        self.assertEqual(fresh.trade_responses[partner], [0., 0.])

    def test_prior_refusals_change_offer_into_a_premium(self):
        game = opening()
        player = game.state.current_player()
        set_hand(game, player.color, (0, 3, 0, 0, 2))
        first = decide(game)
        self.assertEqual(first.action_type, T.OFFER_TRADE)
        self.assertLessEqual(sum(first.value[:5]), sum(first.value[5:]))
        for color in game.state.colors:
            if color != player.color:
                player._hand_memory.trade_responses[color] = [0., 7.]
        premium = decide(game)
        self.assertEqual(premium.action_type, T.OFFER_TRADE)
        self.assertGreater(sum(premium.value[:5]), sum(premium.value[5:]))

    def test_wheat_premium_opponent_counters_for_an_extra_card(self):
        from unittest.mock import Mock
        game = opening()
        proposer, responder = game.state.colors[:2]
        set_hand(game, proposer, (2, 0, 0, 0, 0))
        set_hand(game, responder, (0, 0, 0, 1, 0))
        terms = (1, 0, 0, 0, 0, 0, 0, 0, 1, 0)
        game.execute(Action(proposer, T.OFFER_TRADE, terms))
        accept = next(a for a in game.playable_actions if a.action_type == T.ACCEPT_TRADE)
        player = Mock(color=responder)
        player.decide.return_value = accept
        counter = styled_decision("wheat_premium", player, game, game.playable_actions)
        self.assertEqual(counter.action_type, T.COUNTER_TRADE)
        self.assertEqual(counter.value, (2, 0, 0, 0, 0, 0, 0, 0, 1, 0))
        game.execute(counter)

    def test_premium_offers_do_not_imply_equal_price_willingness(self):
        game = opening()
        actor, partner, *_ = game.state.colors
        memory = HandMemory(game, actor)
        terms = (0, 2, 0, 0, 0, 0, 0, 0, 1, 0)
        memory.update(Action(actor, T.OFFER_TRADE, terms))
        memory.update(Action(partner, T.ACCEPT_TRADE, terms))
        self.assertEqual(memory.trade_responses[partner], [0., 0.])
