"""A cutoff should matter only when it delays the rival's best scoring plan."""
from dataclasses import replace
import unittest

from catanatron import Color, Game
from catanatron.models.enums import Action, ActionType as T
from bots.bot import choose
from bots.intelligence import build_forecast, production_rates
from bots.player import BotPlayer
from .test_trades import set_hand
from bots.trade_policy import PublicSeat, TradeTable


class FinishPressureTest(unittest.TestCase):
    def test_settle_to_close_rivals_only_site_or_city_if_they_can_already_upgrade(self):
        game = Game([BotPlayer(c) for c in Color], seed=8)
        while game.state.is_initial_build_phase:
            game.execute(game.playable_actions[0])
        actor, rival, *_ = game.state.colors
        game.execute(Action(actor, T.ROLL, None))
        board = game.state.board
        for edge in ((0, 5), (13, 34), (33, 34)):
            board.build_road(actor, edge)
        for edge in ((11, 12), (11, 32)):
            board.build_road(rival, edge)
        self.assertEqual(board.buildable_node_ids(rival), [32])
        hand = [1, 1, 1, 2, 3]
        set_hand(game, actor, hand)
        rates = production_rates(board, game.state.colors)
        for estimate, expected in (((1,1,1,1,0), (T.BUILD_SETTLEMENT, 33)),
                                   ((0,0,0,2,3), (T.BUILD_CITY, 14))):
            seats = []
            for color in game.state.colors:
                cards = estimate if color == rival else (0,)*5
                seat = PublicSeat(color, 9 if color == rival else 5, sum(cards), holdings=cards)
                seats.append(replace(seat, forecast=build_forecast(board, seat, rates[color], 5)))
            table = TradeTable(tuple(seats), actor, own_points=5, bank=(16,)*5)
            move = choose(actor, hand, board, game.playable_actions, True, table)
            self.assertEqual((move.action_type, move.value), expected)
