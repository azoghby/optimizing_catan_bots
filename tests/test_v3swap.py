"""Supplier-side synthetic decisions without game continuations."""
from unittest import TestCase
from unittest.mock import patch

from catanatron.game import is_valid_action
from catanatron.models.enums import Action, ActionType as T

from evaluations import goal_v3swap as swap
from evaluations.v3_memory import support
from tests.test_trades import opening, set_hand


WOOD = (1,0,0,0,0)
ORE = (0,0,0,0,1)
BRICK = (0,1,0,0,0)
HAND = (1,0,1,1,0)


class SwapTests(TestCase):
    def setUp(self):
        self.game = opening()
        self.actor,self.hero = self.game.state.colors[:2]
        set_hand(self.game,self.actor,ORE)
        set_hand(self.game,self.hero,HAND)
        self.game.execute(Action(self.actor,T.OFFER_TRADE,ORE+BRICK))
        self.actions = self.game.playable_actions
        self.bot = swap.Candidate(self.hero)
        self.bot._messages = [dict(type='tradeProposed',player=self.actor.name.lower(),tradeId=1,
                                   offering={'ore':1},requesting={'brick':1})]
        self.reject = next(a for a in self.actions if a.action_type==T.REJECT_TRADE)
        self.worlds = {self.actor:[(0,1,0,0,1)]}

    def run_swap(self, risk=0., incumbent=None):
        with patch.object(swap.Frozen,'decide',return_value=incumbent or self.reject), \
                patch.object(swap,'posterior',return_value=self.worlds), \
                patch.object(swap,'added_risk',return_value=risk):
            return self.bot.decide(self.game,self.actions)

    def test_preserve_proved_payment_and_afford_new_project(self):
        action = self.run_swap()
        self.assertEqual(action,Action(self.hero,T.COUNTER_TRADE,ORE+WOOD))
        self.assertTrue(is_valid_action(self.actions,self.game.state,action))
        self.assertTrue(support(swap.Candidate))

    def test_keeps_incumbent_and_does_not_overrule_risk(self):
        move = Action(self.hero,T.COUNTER_TRADE,ORE+HAND)
        self.assertEqual(self.run_swap(incumbent=move),move)
        self.assertEqual(self.run_swap(risk=.06),self.reject)
        with patch.object(swap,'costly',return_value=True):
            self.assertEqual(self.run_swap(),self.reject)
        self.bot.limit = 0
        self.assertEqual(self.run_swap(),self.reject)

    def test_only_usable_evidence(self):
        for cards in ([],[WOOD]):
            self.worlds = {self.actor:cards}
            self.assertEqual(self.run_swap(),self.reject)
        self.worlds = {self.actor:[ORE]}
        with patch.object(swap,'valuation',side_effect=[lambda h:h[4],lambda h:0.]):
            self.assertEqual(self.run_swap(),self.reject)
        self.bot._messages = []
        self.assertEqual(self.run_swap(),self.reject)

    def test_stale_memory_abstains(self):
        from types import SimpleNamespace
        self.bot._hand_memory = SimpleNamespace(matches=lambda game:False)
        with patch.object(swap.Frozen,'decide',return_value=self.reject):
            self.assertEqual(self.bot.decide(self.game,self.actions),self.reject)

    def test_no_repeat_on_the_same_turn(self):
        self.bot._messages.append(dict(type='tradeProposed',player=self.hero.name.lower(),
            tradeId=2,counterTo=1,offering={'wood':1},requesting={'ore':1}))
        self.assertEqual(self.run_swap(),self.reject)
        self.bot._messages.append(dict(type='turnEnded'))
        self.assertEqual(self.run_swap().action_type,T.COUNTER_TRADE)
        with patch.object(swap,'allowance',return_value=0):
            self.assertEqual(self.run_swap(),self.reject)

    def test_never_affordable_original_or_road_only_or_matching_resources(self):
        candidates = lambda h,o,r:list(swap.substitutes(self.game.state,self.hero,h,o,r))
        self.assertEqual(candidates(HAND,ORE,WOOD),[])
        self.assertEqual(candidates(HAND,ORE,(2,0,0,0,0)),[])
        self.assertEqual(candidates((1,0,2,0,0),BRICK,ORE),[])
        self.assertEqual(candidates(HAND,(0,0,0,0,2),BRICK),[])
        self.assertEqual(candidates(HAND,ORE,BRICK),[WOOD])

    def test_no_loss_of_existing_approach(self):
        # A trade that funds a draw but consumes a funded settlement is excluded.
        from bots.land_strategy import SETTLEMENT, DEVELOPMENT
        with patch.object(swap,'projects',return_value=(SETTLEMENT,DEVELOPMENT)):
            self.assertEqual(list(swap.substitutes(self.game.state,self.hero,
                    (1,1,1,1,0),ORE,(0,2,0,0,0))),[])
