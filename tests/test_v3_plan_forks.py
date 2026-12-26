import math
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from catanatron.models.enums import Action, ActionPrompt, ActionRecord, ActionType as T

from evaluations import v3_plan_forks as pf
from tests.test_trades import opening, set_hand, set_public_points


class PlanForkTests(TestCase):
    def setUp(self):
        self.game = opening()
        self.state = self.game.state
        self.hero = self.state.current_color()
        self.name = self.hero.name.lower()
        set_hand(self.game, self.hero, (0, 0, 1, 2, 2))
        self.actions = self.game.playable_actions
        self.draw = next(a for a in self.actions if a.action_type == pf.DRAW)
        self.end = next(a for a in self.actions if a.action_type == pf.END)

    def fork(self, memory=None):
        return pf.fork(self.game, self.hero, self.actions, self.draw, memory)

    def test_both_ways_fixed_orientation_no_mutation(self):
        hand = tuple(pf.sf.get_player_freqdeck(self.state, self.hero))
        saved, x = self.fork()
        bought, y = pf.fork(self.game, self.hero, self.actions, self.end)
        self.assertEqual((saved, bought), (self.end, self.draw))
        self.assertEqual((x[0], y[0]), (1, 0))
        self.assertEqual(x[1:], y[1:])
        self.assertEqual(len(x), len(set(pf.KEYS)))
        self.assertTrue(all(math.isfinite(n) for n in x))
        row = dict(zip(pf.KEYS, x))
        self.assertGreater(row['save_city'], row['draw_city'])
        self.assertGreater(row['save_best'], row['draw_best'])
        self.assertGreater(row['save_discard'], row['draw_discard'])
        self.assertEqual(hand, tuple(pf.sf.get_player_freqdeck(self.state, self.hero)))

    def test_legal_prompt_required(self):
        self.assertIsNone(pf.fork(self.game, self.hero, [self.draw], self.draw))
        self.assertIsNone(pf.fork(self.game, self.hero, [self.end], self.draw))
        self.assertIsNone(pf.fork(self.game, self.state.colors[1], self.actions, self.draw))
        self.state.is_road_building = True
        self.assertIsNone(self.fork())
        self.state.is_road_building = False
        self.state.current_prompt = ActionPrompt.MOVE_ROBBER
        self.assertIsNone(self.fork())
        self.state.current_prompt = ActionPrompt.PLAY_TURN
        self.state.development_listdeck.clear()
        self.assertIsNone(self.fork())

    def test_cards_and_project_opportunity_gates(self):
        for hand in [(0, 0, 0, 2, 2), (0, 0, 1, 2, 3), (3, 0, 1, 2, 1)]:
            set_hand(self.game, self.hero, hand)
            self.assertIsNone(self.fork())
        set_hand(self.game, self.hero, (0, 0, 1, 2, 2))
        with patch.object(pf, '_forecast', return_value=(1, 0, 9, .201)):
            self.assertIsNone(self.fork())
        self.actions.append(Action(self.hero, T.PLAY_ROAD_BUILDING, None))
        self.assertIsNone(self.fork())

    def test_points_proofs_and_hidden_pressure(self):
        for score in (1, 7, 9):
            set_public_points(self.game, self.hero, score)
            self.assertIsNone(self.fork())
        set_public_points(self.game, self.hero, 6)
        self.assertIsNotNone(self.fork())
        with patch.object(pf, 'finish', return_value=self.draw):
            self.assertIsNone(self.fork())
        set_public_points(self.game, self.state.colors[1], 8)
        self.state.player_state['P1_KNIGHT_IN_HAND'] = 1
        self.assertIsNone(self.fork())

    def test_filtered_prior_hold_and_reconciled_release(self):
        def event(kind, **kw):
            return dict(type=kind, player=self.name, **kw)
        self.state.action_records.extend([ActionRecord(self.end, None),
                                         ActionRecord(Action(self.hero, T.ROLL, None), (2, 3))])
        self.assertIsNone(self.fork())
        start = [event('setupSettlementPlaced')] * 2 + [event('diceRolled')]
        held = [event('setupResourcesGranted', resources={'sheep': 1, 'ore': 1, 'wheat': 1}),
                event('turnEnded'), event('diceRolled'),
                event('resourcesProduced', production={self.name: {'ore': 1, 'wheat': 1}})]
        self.assertIsNone(self.fork(start + held))
        paid = [held[0], event('devCardBought'), event('turnEnded'), event('diceRolled'),
                event('resourcesProduced', production={self.name: {'ore': 2, 'wheat': 2, 'sheep': 1}})]
        self.assertIsNotNone(self.fork(SimpleNamespace(_messages=start + paid)))
        self.assertIsNone(self.fork(start + paid[:-1]))
        self.assertIsNone(self.fork(start + paid + [event('resourceStolen', target='red')]))

    def test_filtered_exchange_paths_and_bad_inputs(self):
        history = [dict(type='setupSettlementPlaced', player=self.name)] * 2 + [
            dict(type='diceRolled', player=self.name),
            dict(type='setupResourcesGranted', player=self.name, resources=['wood', 'ore']),
            dict(type='tradeExecuted', player='red', partner=self.name, offering={'sheep': 1},
                 requesting={'wood': 1}),
            dict(type='monopolyPlayed', player=self.name, resource='wheat', collected={'red': 3}),
            dict(type='monopolyPlayed', player='red', resource='wheat', collected={self.name: 1}),
            dict(type='resourceStolen', player=self.name, target='red', resource='ore')]
        self.assertIsNotNone(self.fork(history))
        self.assertIsNone(self.fork(history + [{'type': 'playerLeft'}]))
        self.assertIsNone(self.fork(history + [{'type': 'tradeExecuted'}]))
        self.assertIsNone(self.fork(history + [None]))

    def test_private_reassignment_and_deck_order_invariant(self):
        s = self.state
        s.development_listdeck.pop()
        s.player_state['P1_KNIGHT_IN_HAND'] = 1
        before = self.fork()
        self.assertIsNotNone(before)
        s.player_state['P1_KNIGHT_IN_HAND'] = 0
        s.player_state['P1_VICTORY_POINT_IN_HAND'] = 1
        s.player_state['P1_ACTUAL_VICTORY_POINTS'] += 1
        s.development_listdeck.reverse()
        self.assertEqual(before, self.fork())

    def test_fixed_board_mass_and_no_double_credit(self):
        values = {pf.CITY: 10., (1, 1, 1, 1, 0): 8.}
        result = pf._forecast((((), 36),), (1, 1, 1, 2, 3), (10,)*5, 8, (4,)*5, values)
        self.assertEqual(result, (1., 1., 10., 0.))
