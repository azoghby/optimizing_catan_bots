from unittest import TestCase
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.models.enums import Action, ActionRecord, ActionType as T

from bots.player import BotPlayer
from evaluations import goal_v3expand as ex
from evaluations.goal_v3expand2 import Candidate as Second
from tests.test_trades import opening, set_hand, set_public_points

INF = float('inf')
PRICES = (4,) * 5
BANK = (19,) * 5


class ExpansionTests(TestCase):
    def test_bank_stock_and_linked_payment(self):
        hand = (1, 2, 3, 1, 0)
        prices = (4, 4, 2, 4, 4)
        bank = (0, 17, 16, 18, 19)
        self.assertTrue(ex.funded(hand, bank, prices, ex.ROAD_SETTLEMENT))
        self.assertFalse(ex.funded(hand, bank, PRICES, ex.ROAD_SETTLEMENT))
        self.assertFalse(ex.funded((0, 2, 5, 1, 0), bank, prices, ex.ROAD_SETTLEMENT))

    def test_single_exchange_requires_external_supply_and_an_expendable_card(self):
        cards = (1, 0, 1, 2, 2)
        self.assertTrue(ex.trade_chance(cards, (18, 19, 18, 17, 16), ex.CITY))
        self.assertFalse(ex.trade_chance(cards, (18, 19, 18, 17, 17), ex.CITY))
        self.assertFalse(ex.trade_chance((0, 0, 0, 2, 2), (12,) * 5, ex.CITY))
        self.assertFalse(ex.trade_chance((3, 0, 0, 2, 1), (12,) * 5, ex.CITY))

    def test_no_double_count_and_discount_for_race(self):
        direct = ex.Target(ex.SETTLEMENT, 1, None, 8, .75)
        rival = ex.Target(ex.CITY, 3, None, 10, 1.)
        law = (((), 36),)
        args = law, (1, 1, 1, 2, 2), (12,) * 5, 7, PRICES
        self.assertEqual(ex.score(*args, [rival, direct], INF), 6)
        self.assertEqual(ex.score(*args, [rival], INF), 3)
        self.assertEqual(ex.score(*args, [rival], INF, 0), 0)
        self.assertIsNone(ex.score(*args, [rival], 0))

    def test_both_products_and_city_only(self):
        g = opening()
        s, h = g.state, g.state.current_color()
        set_hand(g, h, (0, 0, 1, 2, 3))
        move = ex.expand(s, h, g.playable_actions, INF).action
        self.assertIn(move, g.playable_actions)
        self.assertEqual(move.action_type, T.BUILD_CITY)
        set_hand(g, h, (0, 0, 1, 3, 4))
        self.assertIsNone(ex.expand(s, h, g.playable_actions, INF))

    def test_connected_path_and_distance_legal_settlement(self):
        g = Game([BotPlayer(c) for c in Color], seed=4)
        while g.state.is_initial_build_phase:
            g.execute(g.playable_actions[0])
        s, h = g.state, g.state.current_color()
        g.execute(Action(h, T.ROLL, None))
        set_hand(g, h, (2, 2, 1, 1, 1))
        road = ex.expand(s, h, g.playable_actions, INF)
        self.assertEqual(road.action.action_type, T.BUILD_ROAD)
        self.assertEqual(road.target.safety, .75)
        self.assertNotIn(road.target.node, s.board.buildable_node_ids(h))
        g.execute(road.action)
        house = ex.expand(s, h, g.playable_actions, INF)
        self.assertEqual(house.action, Action(h, T.BUILD_SETTLEMENT, road.target.node))
        g.execute(house.action)
        self.assertEqual(s.board.buildings[road.target.node], (h, "SETTLEMENT"))

    def test_idle_release_and_first_only(self):
        g = opening()
        s, h = g.state, g.state.current_color()
        set_hand(g, h, (0, 0, 1, 1, 1))
        moves = g.playable_actions
        draw = next(a for a in moves if a.action_type == T.BUY_DEVELOPMENT_CARD)
        with patch.object(ex.Frozen, 'decide', return_value=draw), patch.object(
                ex, 'score', side_effect=[4, .3, 4, .3]):
            self.assertEqual(ex.Candidate(h).decide(g, moves).action_type, T.END_TURN)
            self.assertEqual(Second(h).decide(g, moves), draw)
            s.action_records.append(ActionRecord(Action(h, T.ROLL, None), (2, 3)))
            self.assertEqual(ex.Candidate(h).decide(g, moves), draw)
            s.action_records.append(ActionRecord(Action(h, T.BUILD_ROAD, (1, 2)), None))
            self.assertEqual(ex.Candidate(h).decide(g, moves).action_type, T.END_TURN)

    def test_second_draw_only_and_hidden_order(self):
        g = opening()
        s, h = g.state, g.state.current_color()
        set_hand(g, h, (0, 0, 2, 2, 2))
        draw = next(a for a in g.playable_actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
        g.execute(draw)
        moves = g.playable_actions
        with patch.object(ex.Frozen, 'decide', return_value=draw), patch.object(
                ex, 'score', side_effect=[4, 0, 4, 0]):
            self.assertEqual(ex.Candidate(h).decide(g, moves), draw)
            first = Second(h).decide(g, moves)
            self.assertEqual(first.action_type, T.END_TURN)
            s.development_listdeck.reverse()
            self.assertEqual(Second(h).decide(g, moves), first)
            self.assertIsNone(ex.expand(s, h, moves + [Action(h, T.PLAY_KNIGHT_CARD, None)], INF, 2))
            self.assertIsNone(ex.expand(s, h, moves, 0, 2))
            set_public_points(g, s.colors[1], 6)
            self.assertIsNone(ex.expand(s, h, moves, INF, 2))
