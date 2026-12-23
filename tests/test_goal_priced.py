import unittest
from unittest.mock import patch

from catanatron.models.enums import Action, ActionRecord, ActionType as T
from evaluations.goal_opposition import bid
from evaluations.goal_priced import Candidate, rank
from .test_trades import opening, set_hand


class Prices(unittest.TestCase):
    def test_every_seat_uses_same_cap(self):
        game = opening()
        for hero in game.state.colors:
            bot = Candidate(hero)
            self.assertEqual(bot.style(game.state), 0)
            self.assertEqual(bot.limit, 6)

    def test_caps_distinct_prices_after_reload(self):
        g = opening()
        hero, rival = g.state.colors[:2]
        set_hand(g,hero,(1,1,0,2,2))
        set_hand(g,rival,(0,0,0,0,1))
        worlds = {rival:((0,0,0,0,1),)}
        self.assertIsNotNone(bid(g,hero,worlds,True,rank=rank,limit=6))
        for i in range(6):
            terms = tuple(int(j==i%4) for j in range(5)) + tuple(int(j==i//4+2) for j in range(5))
            g.state.action_records.append(ActionRecord(Action(hero,T.OFFER_TRADE,terms),None))
        self.assertIsNone(bid(g,hero,worlds,True,rank=rank,limit=6))

    def test_reorders_by_likelihood(self):
        with patch("evaluations.goal_priced.score", side_effect=[.01,.45]):
            self.assertEqual(rank(None,None,[(1.1,"rare"),(.9,"common")]),"common")
