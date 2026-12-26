"""First-reply statistics and bidder safeguards."""
from collections import Counter
import unittest
from unittest.mock import patch

from catanatron import Color
from catanatron.models.enums import Action, ActionType as T

from evaluations import goal_v3adapt as policy
from evaluations.goal_v3adapt_audit import score
from tests.test_trades import opening, set_public_points
from tests.test_v2win import SHEEP_WOOD, answer, road_position

WOOD = (1, 0, 0, 0, 0)
ORE = (0, 0, 0, 0, 1)
SHEEP = (0, 0, 1, 0, 0)
TWO_WOOD = (2, 0, 0, 0, 0)
OFFER = dict(type='tradeProposed', player='blue', tradeId=1,
             offering={'ore': 1}, requesting={'wood': 2})
REPLY = dict(type='tradeAccepted', player='orange', tradeId=1)


class Responses(unittest.TestCase):
    def test_one_reply_and_silence_censored(self):
        counter = dict(type='tradeProposed', player='orange', tradeId=2, counterTo=1,
                       offering={'wood': 1}, requesting={'ore': 1})
        events = [OFFER, counter, dict(counter, tradeId=3), REPLY,
                  dict(REPLY, tradeId=2, player='blue'),
                  dict(REPLY, player='white', type='tradeRejected'),
                  dict(type='turnEnded'), dict(REPLY, player='red')]
        self.assertEqual(list(policy.replies(events)),
                         [('orange', (1, 2), 'counter'), ('white', (1, 2), 'reject')])

    def test_prediction_precedes_update(self):
        data = score([OFFER, REPLY])
        self.assertEqual(data['population', 'log'], data['adaptive', 'log'])
        rows = [OFFER, REPLY, dict(OFFER, tradeId=2), dict(REPLY, tradeId=2)]
        data = score(rows)
        self.assertLess(data['adaptive', 'log'], data['population', 'log'])
        self.assertEqual(data['new'], 1)
        self.assertEqual(data['familiar'], 1)

    def test_fresh_identity_and_price_use_prior(self):
        counts = Counter({('white', (1, 2), 'reject'): 60})
        for seat, terms in [('orange', (1, 2)), ('white', (1, 1))]:
            self.assertEqual(policy.probabilities(seat, terms, counts),
                             policy.probabilities(seat, terms, Counter()))
        self.assertAlmostEqual(sum(policy.probabilities('white', (1, 2), counts)), 1.)

    def test_reorder_by_public_behavior_and_supply(self):
        choices = [(1., ORE + WOOD), (.91, ORE + SHEEP)]
        worlds = {Color.WHITE: [WOOD], Color.ORANGE: [SHEEP]}
        counts = Counter({('white', (1, 1), 'reject'): 24})
        self.assertEqual(max(policy.rerank(choices, worlds, Counter())), choices[0])
        self.assertEqual(max(policy.rerank(choices, worlds, counts)), choices[1])
        swapped = {Color.ORANGE: [WOOD], Color.WHITE: [SHEEP]}
        self.assertEqual(max(policy.rerank(choices, swapped, counts)), choices[0])

    def test_fallback_if_shortlist_incompatible(self):
        choices = [(1., ORE + TWO_WOOD), (.9, ORE + SHEEP)]
        self.assertEqual(policy.rerank(choices, {Color.BLUE: [WOOD]}, Counter()), choices)
        self.assertEqual(policy.rerank(choices, {Color.BLUE: [TWO_WOOD]}, Counter()), choices)

    def test_no_memory_or_late_game_uses_champion(self):
        game = opening()
        hero = game.state.current_color()
        choices = [(1., ORE + TWO_WOOD), (.9, ORE + SHEEP)]
        bot = policy.Candidate(hero)
        with patch.object(policy, 'rerank', side_effect=AssertionError('unexpected price')):
            self.assertEqual(bot.rank(game.state, hero, choices),
                             policy.Champion(hero).rank(game.state, hero, choices))
            set_public_points(game, hero, 8)
            bot._hand_memory = unittest.mock.Mock(worlds=[{}], index=len(game.state.action_records))
            self.assertEqual(bot.rank(game.state, hero, choices),
                             policy.Champion(hero).rank(game.state, hero, choices))

    def test_proof_before_repricing(self):
        game, hero, seller = road_position()
        game.execute(Action(hero, T.OFFER_TRADE, SHEEP_WOOD))
        answer(game, seller)
        with patch.object(policy.Candidate, 'rank', side_effect=AssertionError('proof lost')):
            for expected in (T.CONFIRM_TRADE, T.BUILD_ROAD):
                move = policy.Candidate(hero).decide(game, game.playable_actions)
                self.assertEqual(move.action_type, expected)
                game.execute(move)
        self.assertEqual(game.winning_color(), hero)
