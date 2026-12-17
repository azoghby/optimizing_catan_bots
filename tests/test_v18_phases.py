"""Legal moves and information boundaries for the isolated v18 challengers."""
import unittest

from catanatron import Color, Game
from catanatron.models.enums import ActionType as T

from bots.player import BotPlayer
from bots.v18_phases import EndgamePlayer, OpeningPlayer, last_point
from .test_trades import decide, opening, set_hand, set_public_points


class PhaseTests(unittest.TestCase):
    def test_opening_changes_only_return_and_preserves_rng(self):
        game = Game([BotPlayer(c) for c in Color], seed=1)
        for step in range(11):
            actor = game.state.current_color()
            base = decide(game)
            rng = game.random.getstate()
            move = OpeningPlayer(actor).decide(game, game.playable_actions)
            self.assertEqual(game.random.getstate(), rng)
            self.assertIn(move, game.playable_actions)
            if step < 8:
                self.assertEqual(move, base)
            if step == 10:
                self.assertEqual((base.value, move.value), (0, 3))
                self.assertEqual(move.action_type, T.BUILD_SETTLEMENT)
                game.execute(move)
            else:
                game.execute(base)

    def test_last_city_improves_funding_without_peeking_or_mutation(self):
        game = opening()
        actor, rival = game.state.colors[:2]
        set_public_points(game, actor, 8)
        set_hand(game, actor, (0, 0, 0, 4, 3))
        base = decide(game)
        before = game.state.board.buildings.copy()
        player = EndgamePlayer(actor)
        move = player.decide(game, game.playable_actions)
        self.assertEqual(game.state.board.buildings, before)
        self.assertIn(move, game.playable_actions)
        self.assertEqual((move.action_type, base.action_type), (T.BUILD_CITY, T.BUILD_CITY))
        left = (0, 0, 0, 2, 0)
        self.assertGreater(last_point(game.state.board, actor, move.value, left),
                           last_point(game.state.board, actor, base.value, left) + .035)
        # Preserve each rival's public hand size and the public bank.
        other = game.state.colors[2]
        for a, b in [((2, 0, 0, 0, 0), (0, 2, 0, 0, 0)),
                     ((0, 2, 0, 0, 0), (2, 0, 0, 0, 0))]:
            set_hand(game, rival, a)
            set_hand(game, other, b)
            self.assertEqual(EndgamePlayer(actor).decide(game, game.playable_actions), move)
        game.execute(move)

    def test_preserves_immediate_city_finishes(self):
        for points in (8, 9):
            game = opening()
            actor = game.state.current_color()
            set_public_points(game, actor, points)
            set_hand(game, actor, (0, 0, 0, 4, 6))
            player = EndgamePlayer(actor)
            for _ in range(10 - points):
                move = player.decide(game, game.playable_actions)
                self.assertEqual(move, decide(game))
                game.execute(move)
            self.assertEqual(game.winning_color(), actor)
