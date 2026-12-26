"""Cross-reader checks on synthetic shared ledgers. Never load experiment data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import SkipTest, TestCase
from unittest.mock import patch

try:
    from evaluations import v3_build_report as build, v3_changes as changes
    from evaluations import v3_integrity as audit, v3_arena as arena
    from evaluations.hexbridge.position import point
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(str(exc)) from exc

from tests.test_v3_integrity import game, trace


def synthetic(seed, name):
    """Check report formats and trade IDs, without simulating inventory or victory."""
    moves = trace()
    graph, _, _ = build.geography(build.layout(seed, audit.board_id(seed)))
    available = set(graph)
    for i in range(0, 16, 2):
        vertex = min(available)
        available.difference_update({vertex}, graph[vertex])
        moves[i][2]['vertex'] = point(vertex)
        moves[i+1][2]['edge'] = [point(vertex), point(min(graph[vertex]))]
    moves[-1][2]['vertex'] = moves[0][2]['vertex']
    if seed != 0:
        return game(seed, name, moves)
    # The third explicit refusal closes the offer. No cancelTrade is submitted.
    moves[17:20] = [
        [1, 'red', dict(type='proposeTrade', offering={'wood': 1}, requesting={'ore': 1})],
        *[[1, c, dict(type='rejectTrade', tradeId=1)] for c in audit.COLORS[1:]],
        [1, 'red', dict(type='proposeTrade', offering={'wood': 1},
                        requesting={'wheat': 1} if name == 'v3market' else {'ore': 2})],
        [1, 'blue', dict(type='rejectTrade', tradeId=2)],
        [1, 'white', dict(type='rejectTrade', tradeId=2)],
        [1, 'orange', dict(type='rejectTrade', tradeId=2)],
    ]
    row = game(seed, name, moves)
    row['market'] = dict(red=dict(offers=2, dev_cards_bought=1), blue={}, white={}, orange={})
    return row


class PanelPreflight(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root/'games').mkdir()
        self.target = root/'v3market'
        names = ['auctionv22', 'v3market', 'v3growth']
        cfg = dict(start=0, count=4, fields=['normal'], policies=names,
                   revision='a'*40, digest='b'*64, cached=True)
        arena.save(root/'manifest.json', cfg)
        keys = arena.grid(0, 4, ['normal'])
        games = {(s, n): synthetic(s, n) for s, _, _ in keys for n in names}
        for (s, n), row in games.items():
            arena.save(root/'games'/f'{s}-{n}.json', row)
        for name in names[1:]:
            directory = root/name
            directory.mkdir()
            arms = [names[0], name]
            arena.save(directory/'manifest.json', dict(cfg, policies=arms, shared_control=True))
            rows, diffs = [], {}
            for key in keys:
                s = key[0]
                pair = dict(key=list(key), games={n: games[s, n] for n in arms})
                rows.append(pair)
                arena.save(directory/f'{s}.json', pair)
                diff = audit.divergence(*(games[s, n] for n in arms))
                if diff:
                    diffs[str(s)] = diff
            arena.save(directory/'changes.json', diffs)
            arena.save(directory/'report.json', arena.report(rows, keys, arms))

    def test_shared_rejection_then_repricing(self):
        self.assertEqual(audit.audit(self.target)['changed'], 1)
        [case] = changes.analyze(self.target, cases=True)['cases']
        self.assertEqual(case['price'], '1/2 -> 1/1')
        self.assertEqual(case['step'], 21)
        self.assertEqual(case['actor'], 'hero')
        self.assertEqual(case['trial']['flags'], ['buildCity', 'buyDevCard'])
        summary = build.analyze(self.target)
        self.assertEqual(summary['all']['pairs'], 4)
        self.assertEqual(summary['changed']['pairs'], 1)
        self.assertEqual(summary['all']['metrics']['buildCity']['delta'], 0)

    def test_shared_manifest_mismatch_and_quarantine(self):
        root = self.target.parent
        for defect in ('SOURCE_DRIFT', 'manifest'):
            if defect == 'SOURCE_DRIFT':
                (root/defect).touch()
            else:
                (root/'SOURCE_DRIFT').unlink()
                arena.save(root/'manifest.json', dict(policies=['auctionv22', 'v3market'],
                                                      digest='c'*64))
            for reader in (audit.audit, changes.analyze, build.analyze):
                with self.subTest(defect=defect, reader=reader), self.assertRaises(ValueError):
                    reader(self.target)

    def test_integrity_is_the_first_gate_for_interrupted_shared_export(self):
        (self.target.parent/'v3growth'/'report.json').unlink()
        with patch.object(audit, 'read') as load:
            with self.assertRaisesRegex(ValueError, 'unfinished'):
                audit.audit(self.target)
            load.assert_not_called()
