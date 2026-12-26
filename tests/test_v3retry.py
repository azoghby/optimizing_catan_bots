"""Original prices, explicit refusals, silence, live counters and stock resets."""
import unittest
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T

from evaluations import goal_v3retry as retry
from tests.test_trades import opening, set_hand
from tests.test_v2win import SHEEP_WOOD, answer, road_position

WOOD = (1, 0, 0, 0, 0)
SHEEP = (0, 0, 1, 0, 0)
BRICK = (0, 1, 0, 0, 0)
PAIR = (1, 1, 0, 0, 0)
RIVALS = {'red', 'orange', 'white'}
OFFER = dict(type='tradeProposed', player='blue', tradeId=3,
             offering={'sheep': 1}, requesting={'wood': 1})
REPLIES = [dict(type='tradeRejected', tradeId=3, player=c) for c in sorted(RIVALS)]
CLOSE = dict(type='tradeCancelled', tradeId=3, player='blue', reason='allRejected')
REFUSED = [OFFER, *REPLIES, CLOSE]


def failed(events):
    return list(retry.failures(events, 'blue', RIVALS))


class FailedPrice(unittest.TestCase):
    def test_componentwise_strictness(self):
        self.assertTrue(retry.dominated(SHEEP + PAIR, SHEEP_WOOD))
        self.assertTrue(retry.dominated(SHEEP_WOOD, (0, 0, 2, 0, 0) + WOOD))
        self.assertFalse(retry.dominated(list(SHEEP_WOOD), SHEEP_WOOD))
        self.assertFalse(retry.dominated(SHEEP + BRICK, SHEEP_WOOD))
        self.assertFalse(retry.dominated(BRICK + PAIR, SHEEP_WOOD))
        self.assertFalse(retry.dominated(SHEEP_WOOD, SHEEP + PAIR))

    def test_no_explicit_unanimity_no_filter(self):
        self.assertEqual(failed(REFUSED), [SHEEP_WOOD])
        self.assertEqual(failed([OFFER, *REPLIES[1:], CLOSE]), [])
        self.assertEqual(failed([OFFER, REPLIES[1], *REPLIES[1:], CLOSE]), [])
        self.assertEqual(failed([OFFER, *REPLIES]), [])
        self.assertEqual(failed([OFFER, *REPLIES, dict(CLOSE, reason='cancelled')]), [])
        self.assertEqual(failed([OFFER, CLOSE, *REPLIES]), [])

    def test_counter_or_acceptance_is_new_evidence(self):
        for event in (dict(OFFER, player='red', tradeId=4, counterTo=3),
                      dict(REPLIES[0], type='tradeAccepted')):
            self.assertEqual(failed([OFFER, event, *REPLIES, CLOSE]), [])
            self.assertEqual(failed([*REFUSED, event]), [])

    def test_any_non_negotiation_resets(self):
        for kind in ('tradeExecuted', 'bankTradeExecuted', 'turnEnded', 'cityBuilt',
                     'resourceStolen', 'resourcesProduced', 'monopolyPlayed', 'unrecognized'):
            self.assertEqual(failed([*REFUSED, dict(type=kind)]), [])
        self.assertEqual(failed([*REFUSED, dict(OFFER, tradeId=4)]), [SHEEP_WOOD])

    def test_rank_filters_within_remaining_shortlist(self):
        game = opening()
        hero = game.state.current_color()
        self.assertEqual(hero.name.lower(), 'blue')
        set_hand(game, hero, SHEEP)
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, None)
        bot = retry.Candidate(hero)
        rejected = SHEEP + PAIR
        legal = SHEEP + BRICK
        choices = [(1., rejected), (.8, legal)]
        self.assertEqual(bot.rank(game.state, hero, choices), rejected)
        bot._messages = REFUSED
        self.assertEqual(bot.rank(game.state, hero, choices), legal)
        bot.limit = 2
        self.assertIsNone(bot.rank(game.state, hero, choices))
        bot.limit = 3
        with patch('evaluations.goal_rfund.costly', return_value=True):
            self.assertIsNone(bot.rank(game.state, hero, choices))

    def test_winning_price_precedes_filter(self):
        game, hero, seller = road_position()
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, seller)
        with patch.object(retry.Candidate, 'rank', side_effect=AssertionError('proof lost')):
            for expected in (T.CONFIRM_TRADE, T.BUILD_ROAD):
                move = retry.Candidate(hero).decide(game, game.playable_actions)
                self.assertEqual(move.action_type, expected)
                game.execute(move)
        self.assertEqual(game.winning_color(), hero)
