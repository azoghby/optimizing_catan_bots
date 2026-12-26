"""Condition a selective retry on earlier public replies and plausible stock."""
from collections import Counter
import unittest
from importlib.util import find_spec
from unittest.mock import Mock, patch

from catanatron import Color
from catanatron.models.enums import Action, ActionType as T

from evaluations import goal_v3market as market
from evaluations.goal_v3market_audit import inspect, samples
from tests.test_trades import opening, set_hand
from tests.test_v2win import SHEEP_WOOD, answer, road_position
from tests.test_v3retry import BRICK, PAIR, REFUSED, SHEEP, WOOD

PREMIUM = SHEEP + PAIR
SEATS = ['blue', 'orange', 'white', 'red']
ASK = dict(type='tradeProposed', tradeId=5, player='blue',
           offering={'sheep': 1}, requesting={'wood': 1, 'brick': 1})
ACCEPT = dict(type='tradeAccepted', tradeId=5, player='orange')
HISTORY = [dict(ASK, tradeId=1), dict(ACCEPT, tradeId=1), dict(type='turnEnded')]
WORLDS = {Color.ORANGE: [PAIR], Color.WHITE: [WOOD], Color.RED: [BRICK]}


class SelectiveRetry(unittest.TestCase):
    def test_adaptation_is_supplier_specific(self):
        prior = Counter(market.replies(HISTORY))
        self.assertTrue(market.exception(PREMIUM, WORLDS, prior))
        self.assertFalse(market.exception(PREMIUM, WORLDS, Counter()))
        self.assertFalse(market.exception(SHEEP_WOOD, WORLDS, prior))
        no_joint_stock = {Color.RED: [PAIR], Color.ORANGE: [WOOD, BRICK]}
        self.assertFalse(market.exception(PREMIUM, no_joint_stock, prior))

    def test_posterior_support_and_shrinkage(self):
        prior = Counter(market.replies(HISTORY))
        self.assertTrue(market.exception(PREMIUM, {Color.ORANGE: [PAIR] + [WOOD]*3}, prior))
        self.assertFalse(market.exception(PREMIUM, {Color.ORANGE: [PAIR] + [WOOD]*4}, prior))
        prior['orange', (1, 2), 'reject'] += 100
        self.assertFalse(market.exception(PREMIUM, WORLDS, prior))

    def test_frozen_at_proposal(self):
        doc = dict(turnOrder=SEATS, events=[*REFUSED, ASK, ACCEPT])
        with patch('evaluations.goal_v3market_audit.samples', return_value=WORLDS):
            self.assertEqual(inspect(doc)[5]['status'], 'drop')
            self.assertTrue(inspect(doc)[5]['accepted'])
            doc['events'] = HISTORY + doc['events']
            self.assertEqual(inspect(doc)[5]['status'], 'retain')

    @unittest.skipUnless(find_spec('openhex'), 'Optional OpenHex reference engine required')
    def test_third_party_stolen_card_remains_unknown(self):
        prefix = [dict(type='resourcesProduced', production={'orange': {'ore': 1, 'brick': 1}})]
        def steal(card):
            return dict(type='resourceStolen', player='red', target='orange', resource=card)
        a = samples(prefix + [steal('brick')], SEATS, 'blue')
        b = samples(prefix + [steal('ore')], SEATS, 'blue')
        self.assertEqual(a, b)
        self.assertEqual(len(set(a[Color.RED])), 2)

    def test_filter_alternatives_and_fallbacks(self):
        g = opening()
        hero = g.state.current_color()
        set_hand(g, hero, SHEEP)
        g.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(g, None)
        bot = market.Candidate(hero)
        bot._messages = REFUSED
        choices = [(1., PREMIUM), (.85, SHEEP + BRICK)]
        self.assertEqual(bot.rank(g.state, hero, choices), PREMIUM)
        memory = Mock(worlds=[{}], index=len(g.state.action_records))
        memory.posterior.return_value = (None, None, WORLDS)
        bot._hand_memory = memory
        self.assertEqual(bot.rank(g.state, hero, choices), SHEEP + BRICK)
        bot.limit = 2
        self.assertIsNone(bot.rank(g.state, hero, choices))
        bot._messages = HISTORY + REFUSED
        self.assertEqual(bot.rank(g.state, hero, choices), PREMIUM)
        bot._messages = REFUSED
        memory.index -= 1
        self.assertEqual(bot.rank(g.state, hero, choices), PREMIUM)

    def test_winning_confirmation_unaffected(self):
        game, hero, seller = road_position()
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, seller)
        with patch.object(market.Candidate, 'rank', side_effect=AssertionError('proof lost')):
            for expected in (T.CONFIRM_TRADE, T.BUILD_ROAD):
                move = market.Candidate(hero).decide(game, game.playable_actions)
                self.assertEqual(move.action_type, expected)
                game.execute(move)
        self.assertEqual(game.winning_color(), hero)
