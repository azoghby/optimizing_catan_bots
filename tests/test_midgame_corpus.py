import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from catanatron import Color, Game
from bots.player import BotPlayer
from catanatron.serialization import state_to_json

from evaluations.eval_midgame_corpus import Board, inventory, label_targets, saved_prefix


class CorpusTests(unittest.TestCase):
    def test_checkpoint_must_replay_to_the_same_hands(self):
        game = Game([BotPlayer(c) for c in Color], seed=8)
        while game.state.is_initial_build_phase:
            game.play_tick()
        doc = json.loads(json.dumps(state_to_json(game)))
        self.assertEqual(saved_prefix(doc)['action_records'], [])
        doc['resource_freqdeck'][0] -= 1
        self.assertIsNone(saved_prefix(doc))

    def test_manifest_regenerates_seed_blocks_without_temporary_archives(self):
        with TemporaryDirectory() as d:
            boards = inventory([], Path(d))
            before = label_targets(boards, 256)
            self.assertEqual(len(boards), 2637)
            self.assertEqual(len({b.key for b in before}), 256)
            self.assertEqual(len({b.seed // 1000 for b in before}), 8)
            path = Path(d, 'catan16-final-plain.jsonl')
            path.write_text(json.dumps({'seed': 564009, 'winner': 'BLUE'}) + '\n')
            supplemented = inventory([], Path(d))
            self.assertEqual([b.key for b in before], [b.key for b in label_targets(supplemented, 256)])
            self.assertEqual(next(b for b in supplemented if b.seed == 564009).expected, 'BLUE')
            local = Board('practice', 1, 'games.sqlite', 'games.sqlite')
            self.assertIn(local, label_targets([local, *boards], 1))
