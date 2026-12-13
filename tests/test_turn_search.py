"""Concrete same-turn plans played on a legal seeded board through the game engine."""
import unittest

from catanatron.models.enums import ActionType as T, RESOURCES
from catanatron.state_functions import get_actual_victory_points, get_player_freqdeck
from bots.intelligence import production_rates
from bots.land_strategy import LandPlan
from .test_trades import decide, opening, set_hand, set_public_points
from bots.trade_policy import TradeTable
from bots.turn_search import fund, tactical_action


class TurnSearchTests(unittest.TestCase):
    def setUp(self):
        self.game = opening()
        self.color = self.game.state.current_color()

    def choose(self):
        state = self.game.state
        table = TradeTable((), self.color, own_points=get_actual_victory_points(state, self.color),
                           bank=tuple(state.resource_freqdeck))
        rates = production_rates(state.board, state.colors)[self.color]
        land = LandPlan(self.color, get_player_freqdeck(state, self.color), state.board, table,
                        dict(zip(RESOURCES, rates)))
        default = next(a for a in self.game.playable_actions if a.action_type == T.END_TURN)
        # A legal fallback would pick any immediately winning build.
        if table.own_points == 9:
            default = next((a for a in self.game.playable_actions if a.action_type in
                            (T.BUILD_SETTLEMENT, T.BUILD_CITY)), default)
        return tactical_action(land, self.game.playable_actions, default)

    def test_two_bank_trades_into_last_city(self):
        set_public_points(self.game, self.color, 9)
        set_hand(self.game, self.color, (8, 0, 0, 2, 1))
        for _ in range(2):
            move = self.choose()
            self.assertEqual((move.action_type, move.value[-1]), (T.MARITIME_TRADE, 'ORE'))
            self.game.execute(move)
        city = self.choose()
        self.assertEqual(city.action_type, T.BUILD_CITY)
        self.game.execute(city)
        self.assertEqual(self.game.winning_color(), self.color)

    def test_road_first_when_it_opens_winning_settlement(self):
        set_public_points(self.game, self.color, 9)
        set_hand(self.game, self.color, (2, 2, 1, 1, 0))
        self.assertFalse(self.game.state.board.buildable_node_ids(self.color))
        first = self.choose()
        self.assertEqual(first.action_type, T.BUILD_ROAD)
        self.game.execute(first)
        second = self.choose()
        self.assertEqual(second.action_type, T.BUILD_SETTLEMENT)
        self.game.execute(second)
        self.assertEqual(self.game.winning_color(), self.color)

    def test_port_settlement_unlocks_trade_for_winning_city(self):
        board = self.game.state.board
        for edge in ((13,34), (33,34)):
            board.build_road(self.color, edge)
        set_public_points(self.game, self.color, 8)
        set_hand(self.game, self.color, (3,1,1,3,2))
        self.assertEqual(set(board.buildable_node_ids(self.color)), {33,34})
        self.assertNotIn('WOOD', board.get_player_port_resources(self.color))
        build = decide(self.game)
        self.assertEqual((build.action_type, build.value), (T.BUILD_SETTLEMENT, 33))
        self.game.execute(build)
        exchange = decide(self.game)
        self.assertEqual(exchange.value, ('WOOD','WOOD',None,None,'ORE'))
        self.game.execute(exchange)
        city = decide(self.game)
        self.assertEqual(city.action_type, T.BUILD_CITY)
        self.game.execute(city)
        self.assertEqual(self.game.winning_color(), self.color)

    def test_quote_reserves_cost_and_rejects_empty_bank(self):
        city = (0, 0, 0, 2, 3)
        cost = fund(city, (2,0,0,2,2), (10,10,10,10,1), (2,4,4,4,4), (.1,)*5)
        self.assertEqual(cost[0], (0,)*5)
        self.assertEqual(cost[1], (12,10,10,12,3))
        self.assertEqual(cost[2], ('WOOD','WOOD',None,None,'ORE'))
        self.assertIsNone(fund(city, (2,0,0,2,2), (10,10,10,10,0), (2,4,4,4,4), (.1,)*5))
        self.assertIsNone(fund(city, (1,0,0,2,2), (10,)*5, (2,)*5, (.1,)*5))


if __name__ == '__main__':
    unittest.main()
