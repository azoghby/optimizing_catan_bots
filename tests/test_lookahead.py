"""Hand-computable checks for dice forecasts and a next-player finish."""
from types import SimpleNamespace
import unittest

import numpy as np

from catanatron import Color, Game
from catanatron.models.enums import Action, ActionType as T
from catanatron.models.player import SimplePlayer
from bots.intelligence import BuildForecast
from bots.production_forecast import RoundForecast, roll_outcomes
from bots.race_search import discard_excess, finish_risk
from bots.trade_policy import PublicSeat, TradeTable


class LookaheadTests(unittest.TestCase):
    def test_production_on_same_number_arrives_together(self):
        node, color = 0, list(Color)[0]
        ore = SimpleNamespace(resource="ORE", number=6)
        wheat = SimpleNamespace(resource="WHEAT", number=6)
        board = SimpleNamespace(buildings={node: (color, "SETTLEMENT")}, robber_coordinate=1,
                                map=SimpleNamespace(adjacent_tiles={node: [ore, wheat]},
                                                    land_tiles={1: object()}),
                                get_player_port_resources=lambda _: set())
        hand, cost = [0]*5, [0,0,0,1,1]
        forecast = RoundForecast(board, color, 1)
        self.assertAlmostEqual(forecast.chance(hand, cost), 5/36)
        wheat.number = 8
        self.assertEqual(RoundForecast(board, color, 1).chance(hand, cost), 0)
        self.assertAlmostEqual(roll_outcomes(4)[1].sum(), 1.)

    def test_crossing_seven_changes_finish_after_future_discard(self):
        cards = np.array([[0,0,0,2,6], [0,0,0,2,5]])
        discard_excess(cards, np.array([True, True]), 7, [((0,0,0,2,3), 1)])
        self.assertEqual(list(cards.sum(axis=1)), [4,7])
        self.assertTrue((cards >= 0).all())
        self.assertTrue((cards[1] >= [0,0,0,2,3]).all())

    def test_two_cities_can_win_from_eight_before_our_next_turn(self):
        game = Game([SimplePlayer(c) for c in Color], seed=1)
        board = game.state.board
        actor, rival, other, last = game.state.colors
        board.build_settlement(rival, 24, True)
        board.build_settlement(rival, 14, True)
        board.build_settlement(other, 28, True)
        cards = (0, 0, 0, 4, 6)
        route = BuildForecast((((0,0,0,2,3),1),), (.1,)*5, (4,)*5, cards)
        table = TradeTable((PublicSeat(actor,3,2),
                            PublicSeat(rival,8,10,holdings=cards,forecast=route),
                            PublicSeat(other,3,2),PublicSeat(last,3,1)),actor)
        rob = Action(actor,T.MOVE_ROBBER,((2,-1,-1),rival))
        leave = Action(actor,T.MOVE_ROBBER,((1,-2,1),other))
        risk = finish_risk(board,actor,table,[rob,leave])
        self.assertGreater(risk[leave], .6)
        self.assertLess(risk[rob], risk[leave] - .25)

    def test_robber_steal_interrupts_visible_nine_point_city(self):
        game = Game([SimplePlayer(c) for c in Color], seed=2)
        board = game.state.board
        actor, rival, other, last = game.state.colors
        coord = next(k for k,t in board.map.land_tiles.items() if t.number == 2)
        nodes = list(board.map.land_tiles[coord].nodes.values())
        board.build_settlement(rival, nodes[0], True)
        board.build_settlement(other, nodes[3], True)
        cards = (0,0,0,2,3)
        route = BuildForecast(((cards,1),), (.1,)*5, (4,)*5, cards)
        table = TradeTable((PublicSeat(actor,4,0),PublicSeat(rival,9,5,holdings=cards,forecast=route),
                            PublicSeat(other,4,2),PublicSeat(last,4,1)),actor,unseen_development=(14,5,2,2,2))
        stop, leave = [Action(actor,T.MOVE_ROBBER,(coord,c)) for c in (rival,other)]
        risks = finish_risk(board, actor, table, [stop, leave])
        self.assertEqual(risks[leave], 1.)
        self.assertLess(risks[stop], .2)
