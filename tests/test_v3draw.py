"""Synthetic price, depletion, privacy and proof checks for the late draw audit."""
from math import comb
from unittest import TestCase
from unittest.mock import patch

from catanatron import state_functions as sf
from catanatron.models.enums import ActionType as T

from evaluations.goal_v3draw_audit import filtered, opportunities, summary
from evaluations.goal_rfinish import witness
from tests.test_trades import opening, set_hand
from tests.test_v2win import road_position


class LateDrawTests(TestCase):
    def test_two_points_requires_two_available_draws(self):
        game = opening()
        s = game.state
        hero = s.current_color()
        set_hand(game, hero, (0,0,2,2,2))
        self.assertEqual(opportunities(s, hero, 2, 2), (comb(5,2)/comb(25,2), 2, 'draw'))
        self.assertEqual(opportunities(s, hero, 2, 1), (0.,0,''))
        self.assertEqual(opportunities(s, hero, 1, 0), (0.,0,''))

    def test_upgrade_and_draw_have_to_be_funded_together(self):
        game = opening()
        s = game.state
        hero = s.current_color()
        set_hand(game, hero, (0,0,1,3,4))
        self.assertEqual(opportunities(s, hero, 2, 1), (.2,1,'city'))
        set_hand(game, hero, (0,0,1,2,4))
        self.assertEqual(opportunities(s, hero, 2, 1), (0.,0,''))

    def test_bank_and_private_card_reassignment(self):
        game = opening()
        s = game.state
        hero, other = s.colors[:2]
        set_hand(game, hero, (2,0,1,1,0))
        with patch.object(s.board, 'get_player_port_resources', return_value={'WOOD'}):
            self.assertEqual(opportunities(s, hero, 1, 1), (.2,1,'draw'))
            s.player_state[sf.player_key(s,other)+'_VICTORY_POINT_IN_HAND'] = 4
            s.development_listdeck.reverse()
            self.assertEqual(opportunities(s, hero, 1, 1), (.2,1,'draw'))
            s.resource_freqdeck[4] = 0
            self.assertEqual(opportunities(s, hero, 1, 1), (0.,0,''))

    def test_hidden_purchases_and_theft_redacted(self):
        events = [dict(type='devCardBought', player='blue', card='victoryPoint'),
                  dict(type='resourceStolen', player='orange', target='blue', resource='wood'),
                  dict(type='devCardBought', player='red', card='knight')]
        a,b,c = filtered(events,'red')
        self.assertNotIn('card', a)
        self.assertNotIn('resource', b)
        self.assertEqual(c['card'], 'knight')

    def test_immediate_road_title_is_distinct_from_draw(self):
        g, hero, _ = road_position()
        cards = (1,1,2,2,2)
        set_hand(g, hero, cards)
        self.assertGreater(opportunities(g.state,hero,2,2)[0], 0.)
        proof = witness(g.state, hero, cards, 2)
        self.assertEqual(proof.action_type,T.BUILD_ROAD)
        g.execute(proof)
        self.assertEqual(g.winning_color(),hero)

    def test_no_double_counting_or_flagging_bank_before_draw(self):
        summary_rows = [(1,9,'bankTradeExecuted',.2,1,'draw',None),
                        (1,9,'devCardBought',.2,1,'draw',None),
                        (1,9,'turnEnded',0.,0,'',None)]
        counts = summary([(1,summary_rows)])
        self.assertEqual(counts['window_9'], 1)
        self.assertEqual(counts.get('unattempted',0),0)


class ImportTests(TestCase):
    def setUp(self):
        from tests.test_trades import set_public_points
        self.g = opening()
        self.h = self.g.state.current_color()
        set_public_points(self.g, self.h, 9)
        self.g.state.player_state[sf.player_key(self.g.state,self.h)+'_PLAYED_KNIGHT'] = 5
        for _ in range(5):
            self.g.state.development_listdeck.remove('KNIGHT')

    def action(self, kind, item=None):
        return next(a for a in self.g.playable_actions if a.action_type == kind
                    and (item is None or a.value[-1] == item))

    def test_redirect_uses_same_payment_and_no_bank_overdraft(self):
        from evaluations.goal_v3draw import redirect
        set_hand(self.g,self.h,(7,0,3,0,1))
        move = self.action(T.MARITIME_TRADE,'ORE')
        alternative = self.action(T.MARITIME_TRADE,'WHEAT')
        state = self.g.state
        self.assertEqual(redirect(state,self.h,move,self.g.playable_actions), alternative)
        self.assertEqual(move.value[:-1], alternative.value[:-1])
        self.assertIsNone(redirect(state,self.h,move,[move,self.action(T.END_TURN)]))
        self.assertIsNone(redirect(state,self.h,alternative,self.g.playable_actions))
        state.resource_freqdeck[3] = 0
        self.assertIsNone(redirect(state,self.h,move,self.g.playable_actions))

    def test_no_change_if_still_funded_or_odds_low(self):
        from evaluations import goal_v3draw as draw
        set_hand(self.g,self.h,(8,0,3,0,1))
        self.assertIsNone(draw.redirect(self.g.state,self.h,self.action(T.MARITIME_TRADE,'ORE'),
                                        self.g.playable_actions))
        set_hand(self.g,self.h,(7,0,3,0,1))
        with patch.object(draw,'unseen_development', return_value=(10,4,2,2,2)):
            self.assertIsNone(draw.redirect(self.g.state,self.h,self.action(T.MARITIME_TRADE,'ORE'),
                                            self.g.playable_actions))

    def test_pass_and_repeated_imports_replan_to_legal_purchase(self):
        from evaluations import goal_v3draw as draw
        set_hand(self.g,self.h,(4,4,0,0,1))
        for kind in [T.MARITIME_TRADE,T.MARITIME_TRADE,T.BUY_DEVELOPMENT_CARD]:
            passed = self.action(T.END_TURN)
            move = draw.redirect(self.g.state,self.h,passed,self.g.playable_actions)
            self.assertIn(move,self.g.playable_actions)
            self.assertEqual(move.action_type,kind)
            if kind == T.MARITIME_TRADE:
                self.g.execute(move)

    def test_proven_city_precedes_a_draw_and_never_changes_build(self):
        from evaluations import goal_v3draw as draw
        set_hand(self.g,self.h,(0,0,1,2,3))
        move = draw.Candidate(self.h).decide(self.g,self.g.playable_actions)
        self.assertEqual(move.action_type,T.BUILD_CITY)
        self.assertIsNone(draw.redirect(self.g.state,self.h,move,self.g.playable_actions))
        self.g.execute(move)
        self.assertEqual(self.g.winning_color(),self.h)

    def test_both_existing_proof_vetoes_are_respected(self):
        from evaluations import goal_v3draw as draw
        set_hand(self.g,self.h,(7,0,3,0,1))
        move = self.action(T.MARITIME_TRADE,'ORE')
        with patch.object(draw.Frozen,'decide',return_value=move):
            for name in ('finish', 'secure'):
                with patch.object(draw,name,return_value=move):
                    self.assertEqual(draw.Candidate(self.h).decide(self.g,self.g.playable_actions),move)
