"""Synthetic readiness and supplier-side decision tests."""
from unittest import TestCase
from unittest.mock import patch

from catanatron.models.enums import Action,ActionType as T
from catanatron.serialization import state_to_json

from bots.land_strategy import CITY,SETTLEMENT
from evaluations import goal_v3supplier as supplier
from evaluations.v3_memory import support
from tests.test_trades import opening,set_hand

SHEEP = (0,0,1,0,0)
ORE = (0,0,0,0,1)
STOCK = (10,)*5
RATES = (4,)*5


class SupplierTests(TestCase):
    def test_relative_production_and_flexible_price(self):
        p = supplier.Price
        self.assertGreater(p(15,30,30,8,0,0).margin,p(15,30,40,8,0,0).margin)
        self.assertGreater(p(15,30,30,8,0,0).margin,p(30,30,30,8,0,0).margin)
        self.assertGreater(p(30,30,30,8,0,0).margin,0)
        self.assertLess(p(30,30,30,8,8,0).margin,0)
        self.assertLess(p(30,30,30,3,0,1).margin,0)
        self.assertLess(p(30,30,30,0,0,0).margin,0)

    def test_credit_does_not_stack_incompatible_projects(self):
        menu = {CITY:10,SETTLEMENT:7}
        before = (1,1,1,0,3)
        after = (1,1,1,2,3)
        self.assertEqual(supplier.credit(menu,before,after,RATES,STOCK,True),10)
        self.assertEqual(supplier.credit(menu,(0,0,0,0,3),(0,0,0,1,3),RATES,STOCK,True),5)
        self.assertEqual(supplier.credit({},(0,0,1,1,0),(0,0,1,1,1),RATES,STOCK,True),3)
        self.assertEqual(supplier.credit({},(0,0,1,1,0),(0,0,1,1,1),RATES,STOCK,False),0)

    def test_port_and_stock_limit_financing(self):
        cards = (2,0,0,2,2)
        self.assertEqual(supplier.best({CITY:8},cards,RATES,STOCK),0)
        self.assertEqual(supplier.best({CITY:8},cards,(2,4,4,4,4),STOCK),8)
        self.assertEqual(supplier.best({CITY:8},cards,(2,4,4,4,4),(10,10,10,10,0)),0)

    def prompt(self):
        g = opening()
        rival,hero = g.state.colors[:2]
        set_hand(g,hero,ORE)
        set_hand(g,rival,(0,0,1,2,2))
        g.execute(Action(rival,T.OFFER_TRADE,SHEEP+ORE))
        move = next(a for a in g.playable_actions if a.action_type==T.ACCEPT_TRADE)
        return g,rival,hero,move

    def test_condition_samples_on_proved_offer_and_ignore_private_assignments(self):
        g,rival,hero,move = self.prompt()
        self.assertIsNone(supplier.price(g,move,None))
        with patch.object(supplier,'posterior',return_value={rival:[ORE]}):
            self.assertIsNone(supplier.price(g,move,None))
        worlds = {rival:[ORE,(0,0,1,2,2)]}
        with patch.object(supplier,'posterior',return_value=worlds):
            extra = g.state.colors[2]
            set_hand(g,extra,(2,0,0,0,0))
            bank = tuple(g.state.resource_freqdeck)
            before = state_to_json(g)
            result = supplier.price(g,move,None)
            self.assertEqual(before,state_to_json(g))
            _,pips = supplier.economy(g.state.board,g.state.colors)
            city = supplier.opportunities(g.state.board,rival,pips)[CITY]
            self.assertGreater(city,0)
            self.assertEqual(result.growth,city)
            set_hand(g,rival,(2,0,1,2,0))
            set_hand(g,extra,(0,0,0,0,2))
            self.assertEqual(bank,tuple(g.state.resource_freqdeck))
            self.assertEqual(result,supplier.price(g,move,None))

    def test_only_legal_rejection_changes_and_cache_compatible(self):
        g,rival,hero,move = self.prompt()
        reject = next(a for a in g.playable_actions if a.action_type==T.REJECT_TRADE)
        self.assertTrue(support(supplier.Candidate))
        bot = supplier.Candidate(hero)
        with patch.object(supplier.Frozen,'decide',return_value=move), \
                patch.object(supplier,'price',return_value=supplier.Price(20,30,30,10,0,0)):
            self.assertEqual(bot.decide(g,g.playable_actions),reject)
            self.assertEqual(bot.decide(g,[move]),move)
        with patch.object(supplier.Frozen,'decide',return_value=reject), \
                patch.object(supplier,'price',side_effect=AssertionError('unexpected')):
            self.assertEqual(bot.decide(g,g.playable_actions),reject)
