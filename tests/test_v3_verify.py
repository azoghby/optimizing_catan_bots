from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, SkipTest
from unittest.mock import patch

try:
    from evaluations import v3_verify as gate
    from evaluations.v3_verify import reasons, signature
    from tests.test_v3_integrity import game
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex','numpy'):
        raise
    raise SkipTest(str(exc)) from exc


class ReviewTests(TestCase):
    def setUp(self):
        self.arms = ('champion','challenger')
        self.summary = dict(ci_pp=[.2,4], p=.01, fields=dict(a=1,b=1,c=0,d=-3),
                            seats=dict(a=1,b=-5,c=1,d=1), arms={
            arm:dict(moves=1000, latency_ms=[1,12,100,400],
                     hero=dict(requests=200,forks=200,partial_moves=0,under_two=0,early=0,fallback=0))
            for arm in self.arms})

    def test_rare_failures_and_latency(self):
        trial = self.summary['arms']['challenger']
        trial['hero']['partial_moves']=1
        self.assertEqual(reasons(self.summary,self.arms),[])
        trial['hero']['partial_moves']=2
        trial['latency_ms'][2]=126
        self.assertCountEqual(reasons(self.summary,self.arms),['partial_moves','latency'])

    def test_insufficient_evidence(self):
        self.summary.update(ci_pp=None,p=1)
        self.summary['fields']['b']=0
        self.summary['seats']['b']=-6
        self.assertEqual(len(reasons(self.summary,self.arms)),3)

    def test_changed_trace_with_same_winner(self):
        g = dict(actions_sha256='x',actions=700,winner='blue',turns=60)
        pair = dict(games=dict(arm=g))
        original = signature(pair)
        g['actions_sha256']='y'
        self.assertNotEqual(original,signature(pair))


class SafetyRates(TestCase):
    def setUp(self):
        fixture = ReviewTests()
        fixture.setUp()
        self.summary, self.names = fixture.summary, fixture.arms
        self.control, self.trial = (self.summary['arms'][n] for n in self.names)

    def test_exact_threshold_and_outer_call_union(self):
        self.control['hero'].update(fallback=9, fallback_calls=9)
        self.trial['hero'].update(fallback=25, fallback_calls=14)
        self.assertEqual(reasons(self.summary, self.names), [])
        self.trial['hero']['fallback_calls'] += 1
        self.assertEqual(reasons(self.summary, self.names), ['fallback_calls'])
        for arm in (self.control, self.trial):
            del arm['hero']['fallback_calls']
        self.trial['hero']['fallback'] = 14
        self.assertEqual(reasons(self.summary, self.names), [])

    def test_missing_coverage_and_ceiling(self):
        self.trial['hero'].update(requests=0, forks=0)
        self.trial['latency_ms'][-1] = 3000
        self.assertCountEqual(reasons(self.summary, self.names),
                              ['no comparable search coverage', 'latency'])

    def test_outer_union_and_multiple_forks(self):
        m = dict(moves=1, fallback=2, fallback_calls=1, requests=1, missing=7, partial_moves=1,
                 under_two=2, forks=2, offturn=0, early=0, peak=10, over_budget=0, worlds=4)
        gate._monitor(m, 4)
        for bad in (dict(fallback_calls=2), dict(fallback_calls=0), dict(missing=5),
                    dict(under_two=3), dict(requests=2), dict(missing=9),
                    dict(worlds=3), dict(missing=True), dict(partial_moves=0)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                gate._monitor(dict(m, **bad), 4)


class LedgerAudit(TestCase):
    """Entirely synthetic completed ledgers. Replay workers are mocked."""
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.names = ['auctionv22', 'v3trade']
        self.keys = gate.grid(0, 4, ['normal'])
        self.cfg = dict(start=0, count=4, fields=['normal'], policies=self.names,
                        digest='a'*64, revision='b'*40, cached=True)
        self.rows = []
        for key in self.keys:
            games = {name: game(key[0], name) for name in self.names}
            for g in games.values():
                g['trace_sha256'] = gate.stamped(g['trace'])
                g['search'] = dict(forks=1, pairs=4, switches=0)
                for m in g['monitors']:
                    m.update(fallback=0, fallback_calls=0, worlds=0, offturn=0, partial_moves=0,
                             requests=0, missing=0, early=0, forks=0, under_two=0)
                g['monitors'][g['seat']].update(requests=1, forks=1, worlds=4)
            self.rows.append(dict(key=list(key), games=games))
        self.write()
        for ctx in (patch.dict('os.environ', PYTHONHASHSEED='0'),
                    patch.object(gate, 'fingerprint', return_value=self.cfg['digest'])):
            ctx.start()
            self.addCleanup(ctx.stop)

    def write(self):
        gate.save(self.folder/'manifest.json', self.cfg)
        for row in self.rows:
            gate.save(self.folder/f"{row['key'][0]}.json", row)
        summary = gate.report(self.rows, self.keys, self.names)
        if 'requests' not in self.rows[0]['games'][self.names[0]]['monitors'][0]:
            for arm in summary['arms'].values():
                for section in ('hero', 'all_seats'):
                    arm[section].pop('requests')
        gate.save(self.folder/'report.json', summary)

    def test_valid_ledger_and_old_snapshots(self):
        with patch.object(gate, 'ProcessPoolExecutor', side_effect=AssertionError):
            self.assertEqual(gate.verify(self.folder, 1)['schema'], 'stamped')
            for row in self.rows:
                for g in row['games'].values():
                    del g['trace_sha256']
                    for m in g['monitors']:
                        del m['worlds'], m['fallback_calls']
            self.write()
            older = gate.verify(self.folder, 1)
            self.assertEqual(older['schema'], 'trace')
            self.assertIn('legacy telemetry requires review', older['concerns'])
            for row in self.rows:
                for g in row['games'].values():
                    del g['trace'], g['board_id']
                    for m in g['monitors']:
                        del m['requests']
            del self.cfg['cached']
            self.write()
            self.assertEqual(gate.verify(self.folder, 1)['schema'], 'digest-only')

    def test_tampering_with_report_unchanged(self):
        for defect in ('turn', 'payload', 'board', 'missing', 'action_hash', 'trace_hash',
                       'missing_hash', 'opponent_peak', 'hero_width', 'search', 'search_bool'):
            row = deepcopy(self.rows[0])
            g = row['games'][self.names[1]]
            if defect == 'turn':
                g['trace'][0][0] = 9
                g['trace_sha256'] = gate.stamped(g['trace'])
            elif defect == 'payload':
                g['trace'][0][2]['extra'] = True
                g['trace_sha256'] = gate.stamped(g['trace'])
            elif defect == 'board':
                for arm in row['games'].values():
                    arm['board_id'] = 'f'*64
            elif defect == 'missing':
                for arm in row['games'].values():
                    del arm['board_id']
            elif defect == 'action_hash':
                g['actions_sha256'] = 'e'*64
            elif defect == 'trace_hash':
                g['trace_sha256'] = 'e'*64
            elif defect == 'missing_hash':
                del g['trace_sha256']
            elif defect == 'opponent_peak':
                g['monitors'][1]['peak'] = 3100000
            elif defect == 'hero_width':
                g['monitors'][0]['worlds'] = 5
            elif defect == 'search':
                g['search']['pairs'] = 3
            else:
                g['search']['forks'] = True
            gate.save(self.folder/'0.json', row)
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                gate.audit(self.folder)

    def test_quarantine_completion_and_grid(self):
        for name in ('SOURCE_DRIFT', '10.json'):
            path = self.folder/name
            path.touch()
            with self.assertRaises(ValueError):
                gate.audit(self.folder)
            path.unlink()
        (self.folder/'report.json').unlink()
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            gate.audit(self.folder)

    def test_missing_arm_identity_and_unreported_search(self):
        for field in ('cached', 'search'):
            self.write()
            if field == 'cached':
                gate.save(self.folder/'manifest.json', {k: v for k, v in self.cfg.items() if k != field})
            else:
                row = deepcopy(self.rows[0])
                del row['games'][self.names[1]][field]
                gate.save(self.folder/'0.json', row)
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'Missing'):
                gate.audit(self.folder)

    @patch.object(gate, 'ProcessPoolExecutor')
    def test_replay_identity_and_completeness(self, executor):
        result = gate.audit(self.folder)
        result[-1]['flips'] = [0, 1]
        worker = executor.return_value.__enter__.return_value
        with patch.object(gate, 'audit', return_value=result):
            for returned in ([self.rows[0]], [self.rows[0]]*2, [self.rows[2], self.rows[0]]):
                worker.map.return_value = returned
                with self.assertRaises(ValueError):
                    gate.verify(self.folder, 1)
            replay = deepcopy(self.rows[:2])
            replay[0]['games'][self.names[0]]['trace'][0][0] = 99
            replay[1]['games'][self.names[1]]['board_id'] = 'e'*64
            worker.map.return_value = replay
            review = gate.verify(self.folder, 1)
            self.assertEqual(review['mismatches'], [0, 1])
            self.assertIn('unstable decisions', review['concerns'])

    @patch.object(gate, 'ProcessPoolExecutor')
    def test_replay_safety_and_stamped_payload(self, executor):
        result = gate.audit(self.folder)
        result[-1]['flips'] = [0]
        worker = executor.return_value.__enter__.return_value
        worker.map.return_value = [deepcopy(self.rows[0])]
        trial = worker.map.return_value[0]['games'][self.names[1]]
        trial['us'][0] = 3000000
        trial['monitors'][0].update(peak=3000000, over_budget=1)
        with patch.object(gate, 'audit', return_value=result):
            review = gate.verify(self.folder, 1)
            self.assertEqual(review['slow_replays'], [0])
            self.assertIn('replay latency ceiling', review['concerns'])
            trial['trace_sha256'] = 'e'*64
            with self.assertRaisesRegex(ValueError, 'Stamped trace digest'):
                gate.verify(self.folder, 1)

    @patch.object(gate, 'ProcessPoolExecutor')
    def test_matching_replay_still_needs_correct_assignment_and_transactions(self, executor):
        result = gate.audit(self.folder)
        result[-1]['flips'] = [0]
        worker = executor.return_value.__enter__.return_value
        with patch.object(gate, 'audit', return_value=result):
            for defect in ('policy', 'market', 'width'):
                replay = deepcopy(self.rows[0])
                g = replay['games'][self.names[1]]
                if defect == 'policy':
                    g['policy'] = self.names[0]
                elif defect == 'market':
                    g['market']['blue']['net_cards'] = 2
                else:
                    g['monitors'][1]['worlds'] = 4
                worker.map.return_value = [replay]
                with self.subTest(defect=defect), self.assertRaises(ValueError):
                    gate.verify(self.folder, 1)

    def test_novel_field_assigns_only_one_searching_rival(self):
        for seat in range(4):
            g = deepcopy(self.rows[seat]['games'][self.names[1]])
            g['field'] = 'novel'
            rivals = gate.opponents(g['seed'], seat, g['field'])
            i, = [j for j, rival in enumerate(rivals) if getattr(rival, 'worlds', 0)]
            with self.assertRaisesRegex(ValueError, 'search width'):
                gate._telemetry(g, 4)
            g['monitors'][i]['worlds'] = 4
            gate._telemetry(g, 4)


class PlanFallback(TestCase):
    def test_expiration_counted_once_alongside_expert_timeout(self):
        m=dict(moves=10,fallback=2,missing=0,partial_moves=0,under_two=0,forks=0,
               offturn=0,early=1,peak=1100000,over_budget=0,worlds=2,requests=0,
               fallback_calls=1,plan_expired=1)
        gate._monitor(m)
        for change in [dict(plan_expired=2,fallback=3),dict(fallback=1),dict(plan_expired=True)]:
            with self.assertRaises(ValueError):
                gate._monitor(dict(m,**change))
