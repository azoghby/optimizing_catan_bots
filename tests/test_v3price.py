"""Synthetic action prompts and transfer histories. No game continuations."""
from unittest import TestCase
from unittest.mock import patch

from catanatron.game import is_valid_action
from catanatron.models.enums import ActionType as T

from evaluations import goal_v3price as policy
from evaluations.goal_v3price_audit import events, scan
from tests.test_trades import opening, set_hand, set_public_points
from tests.test_v2win import answer

WHEAT = (0, 0, 0, 1, 0)
WOOD = (1, 0, 0, 0, 0)
ORDER = dict(type='tradeProposed', player='red', tradeId=1,
             offering={'wheat': 1}, requesting={'wood': 1})


class PriceTests(TestCase):
    def test_save_two_cards_or_do_nothing(self):
        for n in (2, 3, 4):
            bank = (n, 0, 0, 0, 0) + WHEAT
            expected = ((n-2, 0, 0, 0, 0) + WHEAT) if n > 2 else None
            self.assertEqual(policy.replacement(bank), expected)

    def test_public_proof_expires_on_theft_or_spend(self):
        self.assertEqual(policy.known([ORDER], WHEAT), {'red'})
        for e in (dict(type='resourceStolen', target='red', player='blue'),
                  dict(type='monopolyPlayed', player='blue', resource='wheat'),
                  dict(type='devCardBought', player='red')):
            self.assertFalse(policy.known([ORDER, e], WHEAT))
        accept = dict(type='tradeAccepted', tradeId=1, player='blue')
        self.assertEqual(policy.known([ORDER, accept], WOOD), {'blue'})

    def test_supply_measured_before_answer(self):
        trace = [(1, 'red', dict(type='proposeTrade', offering={'wheat': 1}, requesting={'wood': 1})),
                 (1, 'blue', dict(type='acceptTrade', tradeId=1)),
                 (1, 'red', dict(type='proposeTrade', offering={'wheat': 2}, requesting={'wood': 1})),
                 (1, 'blue', dict(type='acceptTrade', tradeId=2)),
                 (1, 'red', dict(type='confirmTrade', tradeId=2, partner='blue'))]
        probes, losses = scan(events(trace), ('red', 'blue'), 'red')
        self.assertFalse(probes[0].known)
        self.assertFalse(probes[0].closed)
        self.assertTrue(probes[1].known and probes[1].sweetened and probes[1].closed)
        self.assertEqual(losses[0]['origin'], 'our_original')

    def setup_bank(self):
        game = opening()
        hero, supplier = game.state.colors[:2]
        set_hand(game, hero, (4, 0, 1, 0, 1))
        set_hand(game, supplier, WHEAT)
        bank = next(a for a in game.playable_actions if a.action_type == T.MARITIME_TRADE
                    and a.value[-1] == 'WHEAT')
        bot = policy.Candidate(hero)
        bot._messages = [dict(ORDER, player=supplier.name.lower())]
        return game, hero, supplier, bank, bot

    def test_direct_quote_and_fresh_confirmation(self):
        game, hero, supplier, bank, bot = self.setup_bank()
        with patch.object(policy.Frozen, 'decide', return_value=bank):
            move = bot.decide(game, game.playable_actions)
        self.assertEqual(move.action_type, T.OFFER_TRADE)
        self.assertEqual(move.value, (2, 0, 0, 0, 0) + WHEAT)
        self.assertTrue(is_valid_action(game.playable_actions, game.state, move))
        game.execute(move)
        answer(game, supplier)
        cancel = next(a for a in game.playable_actions if a.action_type == T.CANCEL_TRADE)
        with patch.object(policy.Frozen, 'decide', return_value=cancel):
            accepted = policy.Candidate(hero).decide(game, game.playable_actions)
            self.assertEqual(accepted.action_type, T.CONFIRM_TRADE)
            self.assertIn(accepted, game.playable_actions)
            set_public_points(game, supplier, 6)
            self.assertEqual(policy.Candidate(hero).decide(game, game.playable_actions), cancel)

    def test_no_proof_cap_close_to_win_or_no_build(self):
        for condition in ('cap', 'unproven', 'late', 'threat', 'project', 'repeat'):
            game, hero, supplier, bank, bot = self.setup_bank()
            if condition == 'cap':
                bot.limit = 0
            elif condition == 'unproven':
                bot._messages = []
            elif condition == 'late':
                set_public_points(game, hero, 6)
            elif condition == 'threat':
                set_public_points(game, supplier, 6)
            elif condition == 'project':
                set_hand(game, hero, (4, 0, 0, 0, 0))
            seen = {(2, 0, 0, 0, 0) + WHEAT} if condition == 'repeat' else set()
            with patch.object(policy.Frozen, 'decide', return_value=bank), patch.object(
                    policy, 'history', return_value=seen):
                self.assertEqual(bot.decide(game, game.playable_actions), bank, condition)
