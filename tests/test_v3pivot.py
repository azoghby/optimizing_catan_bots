"""Synthetic turn fragments for the pre-growth draw comparators."""
from time import monotonic
from unittest import TestCase
from unittest.mock import patch

from catanatron.models.enums import Action,ActionType as T
from catanatron.state_functions import player_key

from evaluations import goal_v3pivot as pivot
from evaluations.goal_v3second import Candidate as Hold
from evaluations.goal_v3expand import Target
from evaluations.v3_memory import support
from tests.test_trades import opening,set_hand


def ev(name, kind, **terms):
    return dict(type=kind,player=name,**terms)


def early(name,draws=1):
    return ([ev(name,'setupSettlementPlaced')]*2 + [ev(name,'diceRolled'),
            ev(name,'setupResourcesGranted',resources=dict(sheep=draws,ore=draws,wheat=draws))]
            + [ev(name,'devCardBought')]*draws + [ev(name,'turnEnded'),ev(name,'diceRolled'),
            ev(name,'resourcesProduced',production={name:dict(sheep=1,wheat=2,ore=2)})])


class PivotTests(TestCase):
    def setUp(self):
        self.g = opening()
        self.s = self.g.state
        self.h = self.s.current_color()
        self.name = self.h.name.lower()
        self.hand = (0,0,1,2,2)
        set_hand(self.g,self.h,self.hand)
        self.actions = self.g.playable_actions
        self.draw = next(a for a in self.actions if a.action_type==pivot.DRAW)
        self.end = next(a for a in self.actions if a.action_type==pivot.END)
        self.key = player_key(self.s,self.h)+'_'
        self.s.player_state[self.key+'PLAYED_KNIGHT'] = 1
        self.bot = pivot.Candidate(self.h)
        self.bot._messages = early(self.name)

    def test_only_second_and_third_pre_growth(self):
        for count in range(4):
            self.assertEqual(pivot.window(early(self.name,count),self.name,self.hand,7,count),
                             'entry' if count in (1,2) else None)
        for kind in ('cityBuilt','settlementBuilt','playerLeft','gameWon'):
            self.assertIsNone(pivot.window(self.bot._messages+[ev(self.name,kind)],self.name,self.hand,7,1))

    def test_hold_is_one_turn_and_no_second_reservation(self):
        ended = [ev(self.name,'turnEnded'),ev(self.name,'diceRolled')]
        follow = self.bot._messages+ended
        self.assertEqual(pivot.window(follow,self.name,self.hand,7,1),'follow')
        self.assertIsNone(pivot.window(follow+ended,self.name,self.hand,7,1))
        self.assertIsNone(pivot.window(follow+[ev(self.name,'devCardBought')],self.name,(0,0,0,1,1),7,2))
        self.assertIsNone(pivot.window(follow,self.name,(0,0,0,0,0),7,1))

    def test_private_theft_and_no_unknown_hold(self):
        events = self.bot._messages+[ev(self.name,'resourceStolen',target='other')]
        self.assertIsNone(pivot.window(events,self.name,self.hand,7,1))
        events[-1]['resource']='wheat'
        self.assertEqual(pivot.window(events,self.name,(0,0,1,3,2),7,1),'entry')

    def test_army_race_and_available_play(self):
        self.assertFalse(pivot.live_race(self.s,self.h))
        self.s.player_state[self.key+'KNIGHT_IN_HAND'] = 1
        self.assertTrue(pivot.live_race(self.s,self.h))
        self.s.player_state[self.key+'KNIGHT_IN_HAND'] = 0
        rival = self.s.colors[1]
        self.s.player_state[player_key(self.s,rival)+'_PLAYED_KNIGHT'] = 2
        self.assertTrue(pivot.live_race(self.s,self.h))
        self.s.player_state[player_key(self.s,rival)+'_PLAYED_KNIGHT'] = 0
        actions = self.actions + [Action(self.h,T.PLAY_KNIGHT_CARD,None)]
        with patch.object(pivot,'fork',side_effect=AssertionError):
            self.assertIsNone(pivot.alternative(self.bot,self.g,actions,self.draw,monotonic()+1))

    def test_forecast_and_hold_are_different(self):
        x = [0]*len(pivot.KEYS)
        hold = Hold(self.h)
        hold._messages = self.bot._messages
        site = Target(pivot.CITY,1,None,10,1)
        def act(bot):
            return pivot.alternative(bot,self.g,self.actions,self.draw,monotonic()+1)
        with patch.object(pivot,'targets',return_value=[site]),patch.object(pivot,'fork',return_value=(self.end,x)):
            self.assertEqual(act(hold),self.end)
            self.assertIsNone(act(self.bot))
            x[pivot.KEYS.index('save_city')]=.25
            self.assertEqual(act(self.bot),self.end)
            x[pivot.KEYS.index('draw_city')]=.20
            self.assertIsNone(act(self.bot))

    def test_follow_uses_actual_site_and_bank(self):
        board = self.s.board
        n = next(i for i,(c,k) in board.buildings.items() if c==self.h and k=='SETTLEMENT')
        targets = [Target(pivot.CITY,n,None,10,1.)]
        for hand,kind in [((0,0,0,2,3),T.BUILD_CITY),((4,0,0,2,2),T.MARITIME_TRADE)]:
            set_hand(self.g,self.h,hand)
            action = pivot.follow(self.g,self.bot,self.g.playable_actions,targets,hand,
                                  pivot.rates(board,self.h),tuple(self.s.resource_freqdeck))
            self.assertIn(action,self.g.playable_actions)
            self.assertEqual(action.action_type,kind)

    def test_first_draw_and_timeout_preserve_incumbent(self):
        self.assertTrue(support(pivot.Candidate) and support(Hold))
        with patch.object(pivot.Champion,'decide',return_value=self.draw):
            with patch.object(pivot,'BUDGET',0):
                self.assertEqual(self.bot.decide(self.g,self.actions),self.draw)
            self.s.player_state[self.key+'PLAYED_KNIGHT'] = 0
            with patch.object(pivot,'fork',side_effect=AssertionError):
                self.assertEqual(self.bot.decide(self.g,self.actions),self.draw)
