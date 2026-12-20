"""Reduced public positions from practice games, without a private save."""
from dataclasses import replace
import unittest

from catanatron import Color, Game
from catanatron.models.enums import Action, ActionType as T, RESOURCES
from bots.bot import choose
from bots.intelligence import BuildForecast
from bots.land_strategy import LandPlan, SETTLEMENT
from bots.trade_policy import PublicSeat, TradeTable, trade_defense
from bots.turn_planner import TurnPlanner, capture_payment, stalled_purchase
from .test_trades import opening


class TurnPlannerTests(unittest.TestCase):
    def road_race(self):
        blue, orange = Color.BLUE, Color.ORANGE
        board = Game([TurnPlanner(c) for c in Color], seed=11).state.board
        for seat, nodes, roads in (
            (orange, (21, 32), [(19,21), (19,46), (32,33), (33,34), (34,35),
                               (35,36), (11,32), (11,12)]),
            (blue, (22, 29), [(22,23), (10,29), (23,52), (52,53), (24,53), (24,25)]),
        ):
            for node in nodes:
                board.build_settlement(seat, node, initial_build_phase=True)
            for edge in roads:
                board.build_road(seat, edge)
        for node in (52, 24):
            board.build_settlement(blue, node)
        board.player_port_resources_cache[blue] = {None, "ORE"}
        return board

    def test_trade_for_second_road_and_counter_that_removes_a_brick(self):
        board = self.road_race()
        hand = (1,2,2,1,0)
        forecast = BuildForecast((), (.1,)*5, (3,3,3,3,2), hand)
        proposer = PublicSeat(Color.BLUE, 6, 6, dev_count=2, forecast=forecast,
                              holdings=hand, hand_worlds=(hand,))
        table = TradeTable((proposer, PublicSeat(Color.ORANGE, 8, 5, has_road=True)),
                           Color.BLUE, unseen_development=(11,5,1,2,2), defend_road_trades=True)
        evaluate = trade_defense(board, table)
        wood = (1,0,0,0,0)
        sheep = (0,0,1,0,0)
        _, win, capture = evaluate(sheep, wood)
        self.assertAlmostEqual(win, 5/21 * 4/20)
        self.assertEqual(capture, 1.)
        skipped = replace(table, seats=(replace(proposer, knight_odds=.35), table.seats[1]))
        _, higher_risk, same_road = trade_defense(board, skipped)(sheep, wood)
        # 45 of 210 possible hands contain no Knight, including all 10 VP pairs.
        self.assertAlmostEqual(higher_risk, 10 / (45 + .35 * 165))
        self.assertEqual(same_road, capture)
        self.assertEqual(evaluate((0,1,1,0,0), wood), (False, 0., 0.))
        # The public VP pool can rule out a win but the holder still loses the award.
        no_points = replace(table, unseen_development=(11,0,1,2,2))
        self.assertEqual(trade_defense(board, no_points)(sheep, wood), (False, 0., 1.))

    def test_counter_removes_the_road_finish(self):
        board = self.road_race()
        actor, holder = Color.BLUE, Color.ORANGE
        hand = (1,2,2,1,0)
        forecast = BuildForecast((), (.1,)*5, (3,3,3,3,2), hand)
        proposer = PublicSeat(actor, 6, 6, dev_count=2, forecast=forecast,
                              holdings=hand, hand_worlds=(hand,), race_bonus=2.4)
        terms = (0,0,1,0,0, 1,0,0,0,0, 0)
        for seat, cards in ((holder, [2,0,0,3,0]), (Color.RED, [2,0,0,0,1])):
            with self.subTest(seat=seat):
                other = PublicSeat(seat, 4, sum(cards), has_road=seat == holder)
                table = TradeTable((proposer, other), actor, own_points=4, bank=(10,)*5,
                                   unseen_development=(11,5,1,2,2), defend_road_trades=True)
                actions = [Action(seat, kind, terms) for kind in (T.REJECT_TRADE, T.ACCEPT_TRADE)]
                move = choose(seat, cards, board, actions, False, table)
                self.assertEqual(move.action_type, T.COUNTER_TRADE)
                self.assertEqual(move.value, (0,1,1,0,0, 1,0,0,0,0))
                # The same request is negotiable if two hidden points are impossible.
                early = replace(table, seats=(replace(proposer, points=4, race_bonus=1.), other))
                self.assertNotEqual(choose(seat, cards, board, actions, False, early), actions[0])

    def test_wood_for_ore_depends_on_both_players_finishes(self):
        board = self.road_race()
        board.build_settlement(Color.RED, 8, initial_build_phase=True)
        terms = (0,0,0,0,1, 1,0,0,0,0, 0)
        actions = [Action(Color.RED, kind, terms) for kind in (T.REJECT_TRADE, T.ACCEPT_TRADE)]

        def reply(points, hidden, bonus, estimate, hand):
            forecast = BuildForecast((), (.1,)*5, (3,3,3,3,2), estimate)
            actor = PublicSeat(Color.BLUE, points, sum(estimate), dev_count=hidden,
                               forecast=forecast, holdings=estimate, hand_worlds=(estimate,), race_bonus=bonus)
            responder = PublicSeat(Color.RED, 9, sum(hand))
            table = TradeTable((actor, responder), Color.BLUE, own_points=9, bank=(10,)*5,
                               unseen_development=(11,5,1,2,2), defend_road_trades=True)
            return choose(Color.RED, hand, board, actions, False, table).action_type

        city = [1,0,0,2,2]
        near_road = (1,2,0,0,1)
        # A possible hidden win vs a funded city is different from just collecting ore.
        self.assertEqual(reply(6,2,2.4,near_road,city), T.ACCEPT_TRADE)
        self.assertEqual(reply(6,2,2.4,near_road,[1,0,0,0,0]), T.REJECT_TRADE)
        # The active player can spend first. If the award wins, save the wood.
        self.assertEqual(reply(8,0,1.1,near_road,city), T.REJECT_TRADE)
        self.assertEqual(reply(8,0,1.1,(0,2,0,1,1),city), T.ACCEPT_TRADE)

    def test_roll_55_preserves_ore_and_captures_longest_road(self):
        blue, orange = Color.BLUE, Color.ORANGE
        board = self.road_race()
        table = TradeTable((PublicSeat(blue, 6, 8), PublicSeat(orange, 7, 4)),
                           blue, own_points=6, bank=(10,)*5)
        plan = LandPlan(blue, (2,1,0,3,2), board, table,
                        dict(zip(RESOURCES, (n / 36 for n in (4,15,6,16,6)))))
        terms = (0,1,0,0,0, 1,0,0,0,0)
        wheat = Action(blue, T.MARITIME_TRADE, ("WHEAT",)*3 + (None, "BRICK"))
        ore = Action(blue, T.MARITIME_TRADE, ("ORE",)*2 + (None,None,"BRICK"))
        self.assertEqual(board.road_color, orange)
        self.assertEqual(plan.award_cost, (2,2,0,0,0))
        self.assertEqual(capture_payment(plan, terms, [ore, wheat]), wheat)
        self.assertIsNone(capture_payment(plan, terms, [ore]))
        plan.table = replace(table, bank=(10,0,10,10,10))
        self.assertIsNone(capture_payment(plan, terms, [ore, wheat]))
        for edge in ((22,49), (49,50)):
            board.build_road(blue, edge)
        self.assertEqual(board.road_color, blue)
        self.assertIn(50, board.buildable_node_ids(blue))

    def test_confirmation_checks_hidden_point_and_port_but_preserves_own_win(self):
        game = opening()
        actor, partner, *_ = game.state.colors
        estimate = (1,0,4,1,2)
        forecast = BuildForecast(((SETTLEMENT, 1),), (.12,)*5, (4,)*5, estimate)
        rival = PublicSeat(partner, 8, 8, dev_count=1, forecast=forecast,
                           holdings=estimate, hand_worlds=(estimate,))
        hand = (0,0,1,2,1)
        own = PublicSeat(actor, 5, sum(hand), holdings=hand)
        table = TradeTable((own, rival), actor, own_points=5, bank=(10,)*5,
                           unseen_development=(3,2,0,0,0))
        confirm = Action(actor, T.CONFIRM_TRADE, (0,0,1,0,0, 0,0,0,0,2, partner))
        cancel = Action(actor, T.CANCEL_TRADE, None)

        def decision(context):
            return choose(actor, hand, game.state.board, [cancel, confirm], True, context)

        self.assertEqual(decision(table), confirm)
        guarded = replace(table, check_partner_hands=True)
        self.assertEqual(decision(guarded), cancel)
        self.assertEqual(decision(replace(guarded, own_points=9)), confirm)
        self.assertEqual(decision(replace(guarded, seats=(own, replace(rival, dev_count=0)))), confirm)

    def test_orange_can_use_the_wheat_port_when_out_of_houses(self):
        game = opening()
        color = game.state.current_color()
        table = TradeTable((PublicSeat(color, 7, 6),), color, own_points=8,
                           bank=(10,)*5, unseen_development=(3,2,0,0,0))
        plan = LandPlan(color, (2,0,1,3,0), game.state.board, table, dict.fromkeys(RESOURCES, .1))
        plan.settlements = 5
        plan.ports = {"WHEAT", None}
        wheat = Action(color, T.MARITIME_TRADE, ("WHEAT","WHEAT",None,None,"ORE"))
        self.assertEqual(stalled_purchase(plan, [wheat]), wheat)
        plan.settlements = 4
        self.assertIsNone(stalled_purchase(plan, [wheat]))
        plan.settlements = 5
        plan.table = replace(table, unseen_development=(0,)*5)
        self.assertIsNone(stalled_purchase(plan, [wheat]))
        plan.table = replace(table, bank=(10,10,10,10,0))
        self.assertIsNone(stalled_purchase(plan, [wheat]))
        plan.table = table
        plan.hand = (0,0,0,4,2)
        sheep = wheat._replace(value=("WHEAT","WHEAT",None,None,"SHEEP"))
        self.assertIsNone(stalled_purchase(plan, [sheep]))
