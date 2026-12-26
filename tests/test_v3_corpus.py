"""Synthetic replay provenance checks. No archive, board engine or network."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from evaluations import v3_corpus as corpus


def replay(i):
    a = dict(x=0, y=1, z=0)
    b = dict(x=0, y=1, z=1)
    seats = ['red', 'white', 'blue', 'orange']
    events = []
    for index, color in enumerate(seats + seats[::-1]):
        events.append(dict(type='setupSettlementPlaced', player=color, vertex=dict(a)))
        if index >= 4:
            events.append(dict(type='setupResourcesGranted', player=color, resources={'ore': 1}))
        events.append(dict(type='setupRoadPlaced', player=color, vertices=[a, b]))
    events.append(dict(type='gameWon', player='red', victoryPoints=10))
    return dict(status='completed', gameId=f'{i:016x}', completedAt=f'2026-01-0{i}T15:00:00Z',
                winnerBotId=0, turnOrder=seats, config=dict(victoryPoints=10), events=events,
                players=[dict(color=c, botId=j) for j, c in enumerate(seats)],
                board=dict(robber=a, tiles=[dict(location=a, terrain='forest', number=5),
                                            dict(location=b, terrain='desert')],
                           ports=[dict(vertices=[a, b], rate=3)]))


class CorpusTests(TestCase):
    def test_public_manifest_contains_only_unique_pairs(self):
        index = json.loads(corpus.MANIFEST.read_text())
        corpus.validate(index)
        self.assertEqual({k: len(v) for k, v in index.items()},
                         dict(fit=100, later=153, diagnostic=20))
        index['later'][0] = index['fit'][0]
        with self.assertRaises(ValueError):
            corpus.validate(index)

    def test_canonical_projection(self):
        doc = replay(1)
        expected = corpus.checksum(doc)
        doc['board']['tiles'].reverse()
        doc['board']['ports'][0]['vertices'].reverse()
        doc['events'][1]['vertices'].reverse()
        doc['players'][2]['name'] = 'irrelevant'
        doc['events'].insert(-1, dict(type='diceRolled', die1=4, die2=6))
        self.assertEqual(corpus.checksum(doc), expected)
        for target, key in [(doc['events'][0]['vertex'], 'x'), (doc['events'][-1], 'victoryPoints'),
                            (doc['events'][9]['resources'], 'ore'), (doc['board']['ports'][0], 'rate')]:
            target[key] += 1
            self.assertNotEqual(corpus.checksum(doc), expected)
            target[key] -= 1
        doc['events'][-1]['player'] = 'blue'
        with self.assertRaisesRegex(ValueError, 'result'):
            corpus.checksum(doc)

    def test_unusable_games(self):
        for kind in ('missing', 'departure', 'incomplete'):
            doc = replay(1)
            if kind == 'missing':
                doc['events'].pop(0)
            elif kind == 'departure':
                doc['events'].insert(-1, dict(type='playerLeft'))
            else:
                doc['status'] = 'active'
            with self.assertRaises(ValueError):
                corpus.checksum(doc)

    def test_frozen_order_absent_file_and_drift(self):
        docs = {'fit': [replay(2), replay(1)], 'later': [replay(3)], 'diagnostic': [replay(4)]}
        with TemporaryDirectory() as tmp, patch.object(corpus, 'SIZES', dict(fit=2, later=1, diagnostic=1)):
            cache = Path(tmp)
            frozen = cache / 'index.json'
            frozen.write_text(json.dumps(corpus.manifest(docs)))
            for i in (1, 2, 3, 5):
                (cache / f'{i:016x}.json').write_text(json.dumps(replay(i)))
            with patch.object(corpus, 'MANIFEST', frozen):
                with self.assertRaises(FileNotFoundError):
                    corpus.verified(cache)
                path = cache / f'{4:016x}.json'
                path.write_text(json.dumps(replay(4)))
                self.assertEqual(corpus.verified(cache), docs)
                bad = deepcopy(docs['diagnostic'][0])
                bad['events'][1]['vertices'][0]['x'] += 1
                path.write_text(json.dumps(bad))
                with self.assertRaisesRegex(ValueError, 'mismatch'):
                    corpus.verified(cache)
                bad = replay(4)
                bad['completedAt'] = replay(2)['completedAt']
                path.write_text(json.dumps(bad))
                with self.assertRaisesRegex(ValueError, 'overlap'):
                    corpus.verified(cache)
                index = json.loads(frozen.read_text())
                index['later'][0][0] = '../invalid'
                frozen.write_text(json.dumps(index))
                with self.assertRaisesRegex(ValueError, 'Invalid'):
                    corpus.verified(cache)
