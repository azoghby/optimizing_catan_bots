import unittest
from dataclasses import replace
from catanatron import Game, Color
from catanatron.models.enums import ActionType as T
from catanatron.serialization import state_to_json
from bots.route_candidate import BotPlayer, Incumbent, compare, draw_odds


class RouteTest(unittest.TestCase):
    def test_card_events_share_a_single_pool(self):
        pool = (2, 1, 0, 0, 1)
        self.assertEqual(draw_odds(pool, 1, 1, 1), 0)
        self.assertAlmostEqual(draw_odds(pool, 2, 1, 1), 2/6)
        self.assertEqual(draw_odds(pool, 4, 2, 1), 1)

    def test_known_disagreement_is_legal_and_does_not_mutate_board(self):
        game = Game([Incumbent(c) for c in Color], seed=951000)
        for _ in range(292):
            game.play_tick()
        actor = game.state.current_player()
        legal = game.playable_actions
        old = actor.decide(game, legal)
        self.assertEqual(old.action_type, T.BUILD_ROAD)
        before = state_to_json(game)
        captured = []
        def record(*args):
            captured.append(args)
            return BotPlayer.select_move(*args)
        probe = BotPlayer(actor.color)
        probe.select_move = record
        new = probe.decide(game, legal)
        self.assertEqual(new.action_type, T.BUILD_SETTLEMENT)
        self.assertIn(new, legal)
        self.assertEqual(before, state_to_json(game))
        color, hand, board, actions, offered, table = captured[0]
        self.assertFalse(compare(color, hand, board, actions, replace(table, own_points=8), old))
        self.assertFalse(compare(color, hand, board, actions, replace(table, free_roads=1), old))
        other = game.copy()
        other.state.development_listdeck.reverse()
        self.assertEqual(BotPlayer(color).decide(other, other.playable_actions), new)
