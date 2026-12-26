from unittest import TestCase
from unittest.mock import patch

from catanatron import state_functions as sf
from catanatron.models.enums import Action, ActionRecord, ActionType as T

from evaluations.goal_v3growth import Candidate, Frozen, ceiling, compatible, growth
from tests.test_trades import opening, set_hand

INF = float('inf')


class GrowthTests(TestCase):
    def test_spacing_road_inventory_and_direct_sites(self):
        graph = {1: {2}, 2: {1, 3}, 3: {2}, 4: set()}
        nodes = set(graph)
        self.assertEqual(compatible(nodes, set(), graph, 4, 4), 3)
        self.assertEqual(compatible(nodes, set(), graph, 1, 4), 1)
        self.assertEqual(compatible(nodes, {2}, graph, 1, 4), 2)
        self.assertEqual(compatible(nodes, {1,3}, graph, 0, 4), 2)
        self.assertEqual(compatible(nodes, {1,3}, graph, 4, 1), 1)

    def test_closed_land_own_vp_and_existing_awards(self):
        game = opening()
        s = game.state
        hero = s.current_color()
        key = sf.player_key(s, hero)
        s.board.board_buildable_ids.clear()
        self.assertEqual(ceiling(s, hero), 4)
        s.player_state[key + '_ACTUAL_VICTORY_POINTS'] += 3
        self.assertEqual(ceiling(s, hero), 7)
        for c in s.colors:
            if c != hero:
                s.player_state[sf.player_key(s, c) + '_ACTUAL_VICTORY_POINTS'] = 9
        self.assertEqual(ceiling(s, hero), 7)

    def test_no_hold_if_city_or_linked_purchase_already_funded(self):
        g = opening()
        s, hero = g.state, g.state.current_color()
        for hand in ((0,0,1,2,3), (2,2,1,1,1)):
            set_hand(g, hero, hand)
            self.assertIsNone(growth(s, hero, g.playable_actions, INF))

    def test_guarded_draw_only_at_turn_end(self):
        g = opening()
        s, hero = g.state, g.state.current_color()
        set_hand(g, hero, (0,0,1,1,1))
        s.board.board_buildable_ids.clear()
        end = next(a for a in g.playable_actions if a.action_type == T.END_TURN)
        with patch('evaluations.goal_v3growth.production', return_value=(((), 36),)), \
             patch.object(Frozen, 'decide', return_value=end):
            bot = Candidate(hero)
            result = bot.decide(g, g.playable_actions)
            self.assertEqual(result.action_type, T.BUY_DEVELOPMENT_CARD)
            self.assertIn(result, g.playable_actions)
            s.development_listdeck.reverse()
            self.assertEqual(bot.decide(g, g.playable_actions), result)
            self.assertIsNone(growth(s, hero, g.playable_actions, 0))
            self.assertIsNone(growth(s, hero, [end], INF))
            s.action_records.append(ActionRecord(result, "KNIGHT"))
            self.assertEqual(bot.decide(g, g.playable_actions), end)
        with patch.object(Frozen, 'decide', return_value=result):
            self.assertEqual(Candidate(hero).decide(g, g.playable_actions), result)

    def test_archived_ore_and_sheep_position(self):
        from tests.test_v2engine import turn18, W
        game = turn18()
        option = growth(game.state, W, game.playable_actions, INF)
        self.assertEqual(option.ceiling, 9)
        self.assertEqual(option.move.value, ('SHEEP',) * 4 + ('WHEAT',))
        game.execute(option.move)
        buy = growth(game.state, W, game.playable_actions, INF)
        self.assertEqual(buy.move.action_type, T.BUY_DEVELOPMENT_CARD)

    def test_plausible_growth_takes_priority_and_expired_comparison_abstains(self):
        from tests.test_v2engine import turn18, W
        game = turn18()
        with patch('evaluations.goal_v3growth.ready', side_effect=[.6, .1]):
            self.assertIsNone(growth(game.state, W, game.playable_actions, INF))
        with patch('evaluations.goal_v3growth.ready', side_effect=[.6, None]):
            self.assertIsNone(growth(game.state, W, game.playable_actions, INF))
        with patch('evaluations.goal_v3growth.ceiling', return_value=10):
            self.assertIsNone(growth(game.state, W, game.playable_actions, INF))

    def test_opponent_card_faces_and_deck_order_are_not_inputs(self):
        from tests.test_v2engine import turn18, W, B, O
        g = turn18()
        before = growth(g.state, W, g.playable_actions, INF)
        for c, sign in ((B, 1), (O, -1)):
            key = sf.player_key(g.state, c)
            g.state.player_state[key + "_ORE_IN_HAND"] += sign
            g.state.player_state[key + "_BRICK_IN_HAND"] -= sign
        key = sf.player_key(g.state, B)
        g.state.player_state[key + "_KNIGHT_IN_HAND"] -= 1
        g.state.player_state[key + "_VICTORY_POINT_IN_HAND"] += 1
        g.state.player_state[key + "_ACTUAL_VICTORY_POINTS"] += 1
        g.state.development_listdeck.reverse()
        self.assertEqual(before, growth(g.state, W, g.playable_actions, INF))
        g.state.development_listdeck.clear()
        self.assertIsNone(growth(g.state, W, g.playable_actions, INF))
