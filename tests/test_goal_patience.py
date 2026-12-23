import unittest
from catanatron.models.enums import Action, ActionRecord, ActionType as T
from evaluations.goal_patience import respond
from .test_goal_premium import WHEAT, BRICK
from . import test_goal_premium as fixtures


class Patience(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.Premium()
        self.f.setUp()
        self.game = self.f.g

    def price(self, hand, repeats):
        take = self.f.offer(hand)
        records = self.game.state.action_records
        for _ in range(repeats):
            records.append(ActionRecord(Action(self.f.p,T.OFFER_TRADE,WHEAT+BRICK),None))
        return take

    def test_no_identity_trigger(self):
        move = self.price((0,2,0,0,0),0)
        self.assertEqual(respond(self.game,self.game.playable_actions,move),move)

    def test_counter_once_then_decline(self):
        move = self.price((0,2,0,0,0),5)
        counter = respond(self.game,self.game.playable_actions,move)
        self.assertEqual(counter,Action(self.f.h,T.COUNTER_TRADE,WHEAT+BRICK))
        self.game.state.action_records.append(ActionRecord(counter,None))
        self.assertEqual(respond(self.game,self.game.playable_actions,move).action_type,T.REJECT_TRADE)

    def test_keep_city_payment(self):
        move = self.price((0,2,0,1,3),5)
        self.assertEqual(respond(self.game,self.game.playable_actions,move),move)
