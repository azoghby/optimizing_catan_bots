"""Synthetic public positions. No browser save or private opponent cards needed."""
from dataclasses import replace
import unittest

from catanatron import Color, Game
from catanatron.models.enums import Action, ActionType as T
from catanatron.models.player import HumanPlayer

from bots.endgame import capture_distance, monopoly_loss, protect_road, road_finish_chance
from bots.intelligence import BuildForecast
from bots.trade_policy import TradeTable, PublicSeat, trade_defense

RED, WHITE = Color.RED, Color.WHITE


class EndgameTests(unittest.TestCase):
    def setUp(self):
        self.board = b = Game([HumanPlayer(c) for c in Color], seed=1).state.board
        for color, nodes in [(WHITE,(49,22,23,52,53,24,25)), (RED,(39,17,18,40,44))]:
            b.build_settlement(color, nodes[0], initial_build_phase=True)
            for edge in zip(nodes, nodes[1:]):
                b.build_road(color, edge)
        b.player_port_resources_cache = {WHITE:{None}, RED:{"WOOD","BRICK"}}
        self.red = PublicSeat(RED, 6, 7, holdings=(2,5,0,0,0), knights=2, dev_count=2, road_length=4)
        self.white = PublicSeat(WHITE, 7, 5, road_length=6, has_road=True)
        self.table = TradeTable((self.red,self.white), WHITE, own_points=9, bank=(12,)*5,
                                unseen_development=(9,3,2,1,1), endgame=True, defend_road_trades=True)

    def test_defend_six_against_a_three_road_and_knight_finish(self):
        b = self.board
        self.assertEqual(capture_distance(b, RED, 3), 3)
        trade = Action(WHITE, T.MARITIME_TRADE, ("SHEEP",)*3+(None,"BRICK"))
        end = Action(WHITE, T.END_TURN, None)
        self.assertEqual(protect_road(WHITE,(1,0,4,0,0),b,[trade,end],self.table), trade)
        edges = [Action(WHITE,T.BUILD_ROAD,e) for e in b.buildable_edges(WHITE)]
        extension = protect_road(WHITE,(1,1,1,0,0),b,edges+[end],self.table)
        self.assertIn(extension, edges)
        self.assertEqual(b.road_length, 6)
        b.build_road(WHITE,extension.value)
        for edge in ((38,39),(37,38),(36,37)):
            b.build_road(RED,edge)
        self.assertEqual(b.road_lengths[RED], 7)
        self.assertEqual(b.road_color, WHITE)

    def test_no_forced_defense_when_award_is_out_of_reach(self):
        for rival in (replace(self.red,dev_count=0), replace(self.red,knights=1,dev_count=1),
                      replace(self.red,has_army=True,dev_count=1),replace(self.red,points=5,dev_count=1)):
            self.assertEqual(road_finish_chance(rival,self.table),0)
        self.assertIsNone(protect_road(WHITE,(1,0,4,0,0),self.board,[],self.table))
        self.assertIsNone(capture_distance(self.board, RED, 2))

    def test_knight_must_be_distinct_from_a_hidden_point(self):
        five = replace(self.red,points=5,dev_count=2)
        table = replace(self.table,unseen_development=(1,1,0,0,0))
        self.assertEqual(road_finish_chance(five,table),1)
        self.assertEqual(road_finish_chance(replace(five,dev_count=1),table),0)
        self.assertEqual(road_finish_chance(replace(self.red,knight_odds=0,dev_count=1),self.table),0)
        tied = replace(self.white,has_army=True,knights=3)
        self.assertEqual(road_finish_chance(replace(self.red,dev_count=1),replace(table,seats=(tied,self.red))),0)

    def test_trade_can_fund_both_awards_from_six(self):
        cards = (2,3,1,0,0)
        red = replace(self.red,forecast=BuildForecast((),(.1,)*5,(2,2,4,4,4),cards),
                      hand_worlds=(cards,),hand_size=6)
        table = replace(self.table,seats=(red,self.white),turn_color=RED,playable_hidden=2)
        evaluate = trade_defense(self.board,table)
        _, win, capture = evaluate((0,0,1,0,0),(1,0,0,0,0))
        self.assertGreater(win,.5)
        self.assertEqual(capture,1)
        self.assertEqual(evaluate((0,0,1,0,0),(0,0,0,0,1))[1],0)

    def test_monopoly_exposure_is_a_discount_not_a_ban(self):
        table = replace(self.table,turn_color=RED,playable_hidden=2)
        def risk(t, wood=4):
            return monopoly_loss(self.board,t,(wood,0,0,0,0),(0,0,0,1,0),(wood+1,0,1,1,0),sum)
        self.assertGreater(risk(table),0)
        self.assertLess(risk(table),5)
        self.assertEqual(risk(table,2),0)
        self.assertEqual(risk(replace(table,playable_hidden=0)),0)
        self.assertEqual(risk(replace(table,unseen_development=(9,3,2,0,1))),0)

    def test_recent_development_purchase_cannot_be_played(self):
        seat = replace(self.red,dev_count=1)
        table = replace(self.table,turn_color=RED,playable_hidden=0)
        self.assertEqual(road_finish_chance(seat,table),0)
        self.assertGreater(road_finish_chance(seat,replace(table,playable_hidden=1)),0)
        table = replace(table,unseen_development=(1,1,0,0,0),playable_hidden=1)
        self.assertEqual(road_finish_chance(replace(self.red,points=5),table),.5)

    def test_spending_on_defense_requires_a_real_route_and_available_bank_stock(self):
        trade = Action(WHITE, T.MARITIME_TRADE, ("SHEEP",)*3+(None,"BRICK"))
        hand = (1,0,4,0,0)
        no_stock = replace(self.table,bank=(12,0,12,12,12))
        self.assertIsNone(protect_road(WHITE,hand,self.board,[trade],no_stock))
        harmless = replace(self.red,dev_count=0)
        self.assertIsNone(protect_road(WHITE,hand,self.board,[trade],
                                        replace(self.table,seats=(harmless,self.white))))

    def test_one_roll_can_fund_three_roads_through_a_specialized_port(self):
        from bots.endgame import roll_risk
        from unittest.mock import patch

        seat = replace(self.red,holdings=(2,2,0,0,3))
        def payout(board,bank,n):
            return ({RED:(0,3,0,0,0)} if n==10 else {}), []
        with patch("bots.endgame.yield_resources",payout):
            self.assertAlmostEqual(roll_risk(self.board,seat,self.table,3),3/36)
            self.board.player_port_resources_cache[RED] = set()
            self.assertEqual(roll_risk(self.board,seat,self.table,3),0)

    def test_only_spend_when_the_extension_can_change_the_race(self):
        # For each distance, compare being a road short, exact funding, and
        # enough surplus to take the award even after our extension.
        for distance in (3, 2, 1):
            if distance < 3:
                self.board.build_road(RED, (36+distance, 37+distance))
            self.assertEqual(capture_distance(self.board, RED, 3), distance)
            edges = [Action(WHITE, T.BUILD_ROAD, e) for e in self.board.buildable_edges(WHITE)]
            for count in (distance-1, distance, distance+1):
                for knights in (1, 2):
                    with self.subTest(distance=distance, count=count, knights=knights):
                        seat = replace(self.red, knights=knights, dev_count=1,
                                       hand_size=count*2, holdings=(count,count,0,0,0))
                        table = replace(self.table, seats=(seat, self.white))
                        move = protect_road(WHITE,(1,1,0,0,0),self.board,edges,table)
                        if count == distance and knights == 2:
                            self.assertIn(move, edges)
                            after = self.board.copy()
                            after.build_road(WHITE, move.value)
                            self.assertIsNone(capture_distance(after, RED, distance))
                        else:
                            self.assertIsNone(move)

    def test_average_inventory_is_not_a_playable_hand(self):
        from bots.endgame import roll_risk
        from unittest.mock import patch

        # Same expected hand. Neither extreme can fund three roads, even at 2:1.
        red = replace(self.red, hand_size=6, holdings=(3,3,0,0,0))
        poor = ((5,1,0,0,0),(1,5,0,0,0))
        exact = ((3,3,0,0,0),)
        with patch("bots.endgame.yield_resources", return_value=({}, [])):
            for worlds, chance in [(poor,0.),(exact,1.),(poor+exact+exact,.5)]:
                seat = replace(red, hand_worlds=worlds)
                self.assertEqual(roll_risk(self.board,seat,self.table,3), chance)

    def test_resources_returned_to_bank_can_fund_an_extra_road(self):
        from bots.endgame import roll_risk
        from unittest.mock import patch

        red = replace(self.red, hand_size=7, holdings=(5,2,0,0,0))
        table = replace(self.table, bank=(12,0,12,12,12))
        with patch("bots.endgame.yield_resources", return_value=({}, [])):
            # A returned brick lets Red trade two surplus wood at the port.
            self.assertEqual(roll_risk(self.board,red,table,2,extra_bank=table.bank),1.)
            self.assertEqual(roll_risk(self.board,red,table,2,extra_bank=(13,1,12,12,12)),0.)

    def test_guard_waits_for_the_final_planner_decision(self):
        from types import SimpleNamespace
        from bots.endgame import RoadGuard

        end = Action(WHITE, T.END_TURN, None)
        table = self.table
        game = SimpleNamespace(state=SimpleNamespace(board=self.board))
        edges = [Action(WHITE, T.BUILD_ROAD, e) for e in self.board.buildable_edges(WHITE)]

        class Planner:
            color = WHITE
            planned = None

            def select_move(self, *args):
                return end

            def decide(self, game, actions):
                initial = self.select_move(WHITE, (1,1,1,1,0), game.state.board, actions, False, table)
                return self.planned or initial

        class Guarded(RoadGuard, Planner):
            pass

        player = Guarded()
        self.assertIn(player.decide(game, edges+[end]), edges)
        player.planned = Action(WHITE, T.BUILD_SETTLEMENT, 25)
        self.assertEqual(player.decide(game, edges+[end, player.planned]), player.planned)
