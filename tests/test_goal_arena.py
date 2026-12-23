from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from evaluations.hexbridge import ladder
from evaluations.goal_draft import features
from catanatron import Color, Game
from bots.practice import Normal


class ResearchTests(TestCase):
    def test_lock_excludes_duplicate_client(self):
        with TemporaryDirectory() as tmp, patch.object(ladder,"HOME",Path(tmp)):
            with ladder.client_lock("expert"):
                with self.assertRaises(RuntimeError):
                    ladder.client_lock("expert")
            with ladder.client_lock("expert"):
                pass

    def test_draft_uses_return_pick_for_starting_hand(self):
        game_map = Game([Normal(c) for c in Color],seed=934).state.board.map
        x=features(game_map,1,10)
        y=features(game_map,10,1)
        self.assertEqual(x[:14],y[:14])
        self.assertNotEqual(x[14:],y[14:])

    def test_road_extension_requires_unblocked_connection(self):
        from types import SimpleNamespace
        from evaluations.hexbridge.agent import connected
        board = SimpleNamespace(roads={(1,2):Color.RED}, buildings={2:(Color.BLUE,"CITY")})
        self.assertFalse(connected(board,Color.RED,(2,3)))
        self.assertTrue(connected(board,Color.RED,(1,3)))
        self.assertTrue(connected(board,Color.BLUE,(2,3)))
        board.roads[3,4] = Color.RED
        self.assertTrue(connected(board,Color.RED,(2,3)))

    def test_out_of_turn_target_does_not_require_nonterminal_sample(self):
        from evaluations.hexbridge.agent import search_compatible
        from .test_trades import opening, set_public_points
        game=opening()
        hero, rival=game.state.colors[:2]
        self.assertTrue(search_compatible(game.state,hero,10))
        set_public_points(game,rival,10)
        self.assertFalse(search_compatible(game.state,hero,10))
        self.assertTrue(search_compatible(game.state,rival,10))
