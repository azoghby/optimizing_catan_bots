from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from unittest import SkipTest

try:
    from openhex import DevCard, PlayerColor
except ModuleNotFoundError as error:
    if error.name != 'openhex':
        raise
    raise SkipTest('Optional OpenHex reference engine required') from error

from evaluations import v3_restore as replay
from evaluations.v3_trade_cases import available, realized, terms


class QuoteTests(TestCase):
    def setUp(self):
        self.origin = dict(tradeId=14, proposer='blue', counterTo=None,
                           offering={'wheat': 1}, requesting={'wood': 2})
        self.view = dict(currentPlayer='blue', trades=[self.origin], nextTradeId=15)

    def root(self, move, hero='red'):
        return SimpleNamespace(prompt=0, view=self.view, hero=hero, moves=[move])

    def test_original_and_counter_have_distinct_economics(self):
        accept = self.root(dict(type='acceptTrade', tradeId=14))
        counter = self.root(dict(type='proposeTrade', counterTo=14, offering={'wood': 1},
                                 requesting={'ore': 1, 'brick': 1}))
        self.assertEqual(terms(accept), ('off accept', 14, 'blue', (2,0,0,0,0), (0,0,0,1,0)))
        self.assertEqual(terms(counter), ('off counter', 15, 'blue', (1,0,0,0,0), (0,1,0,0,1)))
        original = self.root(dict(type='confirmTrade', tradeId=14, partner='red'), 'blue')
        self.assertEqual(terms(original), ('own original', 14, 'red', (0,0,0,1,0), (2,0,0,0,0)))
        self.view['trades'] += [dict(counter.moves[0], tradeId=15, proposer='red')]
        confirm = self.root(dict(type='confirmTrade', tradeId=15), 'blue')
        self.assertEqual(terms(confirm), ('own counter', 15, 'red', (0,1,0,0,1), (1,0,0,0,0)))

    def test_partner_and_first_spending_window(self):
        root = self.root(dict(type='acceptTrade', tradeId=14))
        trace = [[4, 'red', root.moves[0]], [4, 'blue', dict(type='confirmTrade', tradeId=14, partner='white')],
                 [4, 'blue', dict(type='buildCity')], [4, 'blue', dict(type='endTurn')],
                 [5, 'red', dict(type='buildSettlement')], [5, 'red', dict(type='endTurn')],
                 [8, 'blue', dict(type='buildRoad')]]
        row = dict(buyer='blue', tid=14)
        self.assertEqual(realized(row, root, dict(trace=trace)), (False, (), ()))
        trace[1][2]['partner'] = 'red'
        self.assertEqual(realized(row, root, dict(trace=trace)),
                         (True, ('buildSettlement',), ('buildCity',)))

    def test_no_payment_without_supplier_or_bank(self):
        deal = SimpleNamespace(kind='draw', cost=(0,0,1,1,1))
        hand, prices = (2,0,1,1,0), (2,4,4,4,4)
        self.assertFalse(available([deal], hand, prices, (1,1,1,1,0)))
        self.assertEqual(available([deal], hand, prices, (1,1,1,1,1)), {'draw'})


class OffTurnRestore(TestCase):
    def test_gate_ignores_unrelated_actions(self):
        raw = dict(currentPlayer='blue', trades=[{}])
        self.assertTrue(replay._allowed(raw, 'red', dict(type='acceptTrade')))
        self.assertTrue(replay._allowed(raw, 'red', dict(type='proposeTrade', counterTo=1)))
        self.assertFalse(replay._allowed(raw, 'red', dict(type='proposeTrade')))
        self.assertFalse(replay._allowed(raw, 'red', dict(type='discardResources')))
        self.assertFalse(replay._allowed(dict(raw, trades=[]), 'red', dict(type='rejectTrade')))

    def test_preserve_active_pending_trade_and_restore_private_cooldown(self):
        card = DevCard('knight')
        player = SimpleNamespace(dev_cards={card: 2}, dev_cards_bought_this_turn={})
        state = SimpleNamespace(current_player=PlayerColor('red'), get_player=lambda _: player,
                                compute_vp=lambda _: 7, config=SimpleNamespace(victory_points=10))
        view = dict(devCardDeck={'remaining':20}, players=[], currentPlayer='blue', trades=[{}])
        bought = dict(type='devCardBought', player='blue', card='knight')
        hidden = [bought, dict(type='turnEnded', player='blue'), bought]
        clean = [replay.local.filter_event_for_player(e, 'red') for e in hidden]
        with patch.object(replay, 'restore', return_value=(state, hidden)), patch.object(
                replay, 'filtered', return_value=view), patch.object(replay.local, 'to_json',
                return_value={}), patch.object(replay, '_actor', return_value='red'):
            sample, events = replay.restore_observer({}, view, clean, 8, hero='red', simulator_history=True)
            self.assertEqual(sample.current_player.value, 'blue')
            self.assertEqual(player.dev_cards_bought_this_turn, {card: 1})
            self.assertEqual(events, hidden)
            self.assertNotIn('card', clean[-1])
            state.compute_vp = lambda _: 10
            with self.assertRaisesRegex(ValueError, 'nonterminal'):
                replay.restore_observer({}, view, clean, 8, hero='red')
