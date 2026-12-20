"""Distinguish a partner who couldn't pay from one who repeatedly refused."""
import unittest

from catanatron.models.enums import Action, ActionType as T
from bots.card_memory import HandMemory, TradePreferences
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

    def test_bids_are_seat_specific_and_fade_after_filling(self):
        game = opening()
        actor, partner, third, _ = game.state.colors
        memory = HandMemory(game, third)
        wood, wheat, ore = (1,0,0,0,0), (0,0,0,1,0), (0,0,0,0,1)
        memory.update(Action(actor, T.OFFER_TRADE, wood + wheat))
        memory.update(Action(partner, T.COUNTER_TRADE, ore + wheat))
        prefs = memory.preferences
        self.assertLess(prefs[actor].factor(wood, wheat), 1.)
        self.assertGreater(prefs[partner].factor(ore, wheat), 1.)
        self.assertEqual(prefs[third].factor(ore, wheat), 1.)
        before = prefs[partner].factor(ore, wheat)
        memory.update(Action(actor, T.CONFIRM_TRADE, ore + wheat + (partner,)))
        self.assertLess(prefs[partner].factor(ore, wheat), before)
        after = prefs[partner].factor(ore, wheat)
        memory.update(Action(partner, T.END_TURN, None))
        self.assertLess(prefs[partner].factor(ore, wheat), after)

    def test_cannot_pay_is_neutral_and_repeated_bids_are_bounded(self):
        game = opening()
        actor, partner, *_ = game.state.colors
        memory = HandMemory(game, actor)
        wood, wheat = (1,0,0,0,0), (0,0,0,1,0)
        memory.update(Action(actor, T.OFFER_TRADE, wood + wheat))
        memory.update(Action(partner, T.REJECT_TRADE, wood + wheat))
        pref = memory.preferences[partner]
        self.assertEqual(pref.factor(wood, wheat), 1.)
        for world in memory.worlds:
            world[partner][3] = 1
        memory.update(Action(partner, T.REJECT_TRADE, wood + wheat))
        self.assertLess(pref.factor(wood, wheat), 1.)
        for _ in range(20):
            pref.bid(wood, wheat)
        self.assertEqual(pref.factor(wood, wheat), 1.2)
        self.assertEqual(pref.factor(wheat, wood), .8)

    def test_preference_switches_payment_but_keeps_city_and_price(self):
        import numpy as np
        from bots.v19 import adjust_offer
        game = opening()
        actor, rival, *others = game.state.colors
        set_hand(game, actor, (1,1,0,2,2))
        set_hand(game, rival, (0,0,0,0,1))
        wood, brick, ore = (1,0,0,0,0), (0,1,0,0,0), (0,0,0,0,1)
        base = Action(actor, T.OFFER_TRADE, wood + ore)
        prefs = {c: TradePreferences() for c in game.state.colors}
        def predict(rows):
            return np.tile([[.2,.2,.6], [1.,0.,0.], [1.,0.,0.]], (len(rows)//3, 1))
        def offer():
            return adjust_offer(game, base, 2, predict, True, True, prefs)
        self.assertEqual(offer(), base)
        prefs[rival].bid(brick, wood)
        self.assertEqual(offer().value, brick + ore)
        self.assertEqual(adjust_offer(game, base, 8, predict, True, True, prefs), base)

    def test_preferences_rebuild_from_history_without_mutating_live_state(self):
        from catanatron.serialization import state_from_json, state_to_json
        from bots.practice import Normal
        game = opening()
        actor, partner, observer, _ = game.state.colors
        set_hand(game, actor, (2,0,0,0,0))
        set_hand(game, partner, (0,0,0,1,0))
        memory = HandMemory(game, observer)
        memory.read(game)
        terms = (1,0,0,0,0, 0,0,0,1,0)
        game.execute(Action(actor, T.OFFER_TRADE, terms))
        game.execute(next(a for a in game.playable_actions if a.action_type == T.ACCEPT_TRADE))
        rng = game.random.getstate()
        memory.read(game)
        memory.read(game)
        restored = state_from_json(state_to_json(game), [Normal(c) for c in game.state.colors])
        rebuilt = HandMemory(restored, observer)
        rebuilt.read(restored)
        self.assertEqual(memory.preferences[partner].demand, [.75,0.,0.,-.75,0.])
        for c in game.state.colors:
            self.assertEqual(memory.preferences[c].demand, rebuilt.preferences[c].demand)
        self.assertEqual(game.random.getstate(), rng)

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
