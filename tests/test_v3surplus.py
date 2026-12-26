"""Public stock proofs, guarded repricing and original-choice fallback."""
from collections import Counter, defaultdict
from unittest import TestCase, SkipTest
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T

from evaluations import goal_v3surplus as trial
from tests.test_trades import opening, set_hand, set_public_points
from tests.test_v2win import SHEEP_WOOD, answer, road_position

WOOD = (1,0,0,0,0)
SHEEP = (0,0,1,0,0)
PAIR = (0,0,1,1,0)
SPARE = (0,0,1,2,0)
PARITY = WOOD + SHEEP
NEW = WOOD + PAIR
HAND = (1,0,0,0,1)


class SurplusTests(TestCase):
    def test_expiring_evidence(self):
        floors, orders = defaultdict(Counter), {}
        trial.update(floors, dict(type='resourcesProduced',production={'blue':{'sheep':1,'wheat':2}}),orders)
        self.assertEqual(trial.spare(trial.bundle(floors['blue']),PAIR),{3})
        trial.update(floors,dict(type='resourceStolen',target='blue',player='white',resource='ore'),orders)
        self.assertEqual(floors['blue'],Counter(wheat=1))
        self.assertFalse(floors['white'])

    def test_need_complete_bundle_and_one_extra_of_the_added_card(self):
        def check(stocks,old=PARITY,hand=HAND,menu=(trial.DEVELOPMENT,)):
            return trial.upgrade(hand,old,NEW,menu,(4,)*5,(10,)*5,stocks)
        self.assertTrue(check([SPARE]))
        self.assertFalse(check([PAIR]))
        self.assertFalse(check([SHEEP,(0,0,0,2,0)]))
        self.assertFalse(check([(0,0,2,1,0)]))
        self.assertFalse(check([SPARE],hand=WOOD))
        self.assertFalse(check([SPARE],hand=(1,0,0,1,1)))
        self.assertFalse(check([SPARE],old=WOOD+(0,1,1,0,0),hand=(2,0,0,0,1),
                               menu=(trial.DEVELOPMENT,trial.ROAD)))

    def test_first_offer_only_and_threat_guard(self):
        game = opening()
        hero, rival, other, _ = game.state.colors
        set_hand(game,hero,HAND)
        set_hand(game,rival,SPARE)
        bot = trial.Candidate(hero)
        menu = [(1.,PARITY),(.99,NEW)]
        def rank():
            return bot.rank(game.state,hero,menu)
        self.assertEqual(rank(),PARITY)
        bot._messages = [dict(type='setupResourcesGranted',player=rival.name.lower(),
                              resources={'sheep':1,'wheat':2})]
        self.assertEqual(rank(),NEW)
        set_public_points(game,other,6)
        self.assertEqual(rank(),PARITY)
        set_public_points(game,other,2)
        game.execute(Action(hero,T.OFFER_TRADE,PARITY))
        answer(game,None)
        self.assertEqual(rank(),PARITY)

    def test_proof_and_cache(self):
        from evaluations.v3_memory import support
        self.assertTrue(support(trial.Candidate))
        g, hero, rival = road_position()
        g.execute(Action(hero,T.OFFER_TRADE,SHEEP_WOOD))
        answer(g,rival)
        with patch.object(trial.Candidate,'rank',side_effect=AssertionError('proof repriced')):
            self.assertEqual(trial.Candidate(hero).decide(g,g.playable_actions).action_type,T.CONFIRM_TRADE)

    def test_census_does_not_count_future_revelations(self):
        try:
            from evaluations.goal_v3surplus_audit import census
        except ModuleNotFoundError as exc:
            if exc.name in ('openhex','numpy'):
                raise SkipTest(str(exc)) from exc
            raise
        ask = dict(type='tradeProposed',tradeId=1,player='red',offering={'wood':1},
                   requesting={'wheat':1,'sheep':1})
        rows = [ask,dict(type='tradeAccepted',player='blue',tradeId=1),
                dict(type='resourcesProduced',production={'blue':{'wheat':1}}),
                dict(ask,tradeId=2),dict(ask,type='tradeExecuted',tradeId=2,partner='blue')]
        totals = census(rows,['red'],['red','blue'])
        self.assertEqual(totals['first/2/unknown']['asked'],1)
        self.assertEqual(totals['all/2/spare']['spare_seller'],1)
