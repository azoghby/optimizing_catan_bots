"""Finished-game scan coverage through the same CLI used in practice."""
import contextlib
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from catanatron import Color, Game
from catanatron.web.models import StoredGame, db, get_game_state, upsert_game_state
from bots.player import BotPlayer
from practice import review
from server import create_practice_app


class SavedReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = create_practice_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///" + self.temp.name + "/save.db"})
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)

    def command(self, *args):
        out = StringIO()
        with patch.object(review, "app", self.app), patch("sys.argv", ["review", *args]), contextlib.redirect_stdout(out):
            review.main()
        return out.getvalue()

    def game(self, seed):
        game = Game([BotPlayer(c) for c in Color], seed=seed)
        upsert_game_state(game)
        return game

    def test_finished_scan_finds_unbookmarked_decisions_and_leaves_save_untouched(self):
        game = self.game(14)
        game.play()
        upsert_game_state(game)
        original = db.session.get(StoredGame, game.id).head_state
        self.game(15)  # A newer unfinished game must be skipped.
        path = Path(self.temp.name, 'local', 'report.json')
        report = dict(screened=[], verified=[], screen_worlds=2, verify_worlds=4, completed_continuations=0)
        with patch('evaluations.eval_self_review.run_review', return_value=report) as run:
            text = self.command('--scan', '--seat', 'red', '--positions', '2', '--samples', '4',
                                '--screen-worlds', '2', '--output', str(path))
        positions, = run.call_args.args
        self.assertEqual(len(positions), 2)
        self.assertTrue(all(p.game.state.current_color() == Color.RED for p in positions))
        for p in positions:
            self.assertEqual(len(p.game.state.action_records), p.move - 1)
            self.assertEqual(p.game.state.board.buildings, get_game_state(game.id, p.move - 1).state.board.buildings)
        self.assertIn(game.id, text)
        saved = json.loads(path.read_text())
        self.assertGreater(saved['eligible'], saved['sampled'])
        self.assertIn('Recorded move', self.command(game.id, str(positions[0].move)))
        self.assertEqual(original, db.session.get(StoredGame, game.id).head_state)

    def test_unfinished_games_are_not_scanned(self):
        game = self.game(14)
        with patch('evaluations.eval_self_review.run_review') as run, contextlib.redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit):
                self.command(game.id, '--scan')
            with self.assertRaises(SystemExit):
                self.command('--scan')
            run.assert_not_called()
