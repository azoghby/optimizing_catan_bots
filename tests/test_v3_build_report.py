"""Synthetic public layouts, traces and paired aggregates. No game execution."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from tempfile import TemporaryDirectory
from unittest import SkipTest, TestCase
from unittest.mock import patch

try:
    from evaluations import v3_build_report as report
except ModuleNotFoundError as exc:
    if exc.name not in ('numpy', 'openhex'):
        raise
    raise SkipTest(str(exc)) from exc


def pt(i):
    return dict(x=i, y=0, z=0)


def line():
    edges = defaultdict(set)
    for i in range(10):
        a, b = (i, 0, 0), (i+1, 0, 0)
        edges[a].add(b)
        edges[b].add(a)
    return edges, defaultdict(Counter), Counter({(i, 0, 0): i for i in range(11)})


GRANT = {'wheat': 1, 'ore': 1, 'sheep': 1}
END = (1, 'red', dict(type='endTurn'))


def game():
    trace = [
        (0, 'red', dict(type='placeInitialSettlement', vertex=pt(2))),
        (0, 'red', dict(type='placeInitialRoad', edge=[pt(2), pt(3)])),
        (0, 'red', dict(type='placeInitialSettlement', vertex=pt(8))),
        (0, 'red', dict(type='placeInitialRoad', edge=[pt(8), pt(7)])),
        (1, 'red', dict(type='buyDevCard')),
        END,
        (5, 'red', dict(type='playKnight')),
        (5, 'red', dict(type='buildRoad', edge=[pt(3), pt(4)])),
        (5, 'red', dict(type='buildSettlement', vertex=pt(4))),
        (9, 'red', dict(type='tradeWithBank', offering={'wood': 3}, requesting={'ore': 1})),
        (9, 'red', dict(type='buildCity', vertex=pt(8))),
        (21, 'red', dict(type='endTurn')),
        (25, 'red', dict(type='buildCity', vertex=pt(4))),
    ]
    return dict(hero='red', turns=25, seat=0, trace=trace)


class BuildReport(TestCase):
    def test_public_layout_hash_and_shape(self):
        b = report.convert_state_field_names({'board': report.to_json(
            report.generate_standard_board(217))})['board']
        digest = sha256(json.dumps(b, sort_keys=True).encode()).hexdigest()
        edges, starts, pips = report.geography(report.layout(217, digest))
        self.assertEqual(len(edges), 54)
        self.assertEqual(sum(map(len, edges.values())), 144)
        self.assertEqual(sum(sum(counts.values()) for counts in starts.values()), 18 * 6)
        self.assertTrue(all(0 <= pips[n] <= 15 for n in edges))
        with self.assertRaisesRegex(ValueError, 'reproduce'):
            report.layout(218, digest)

    def test_growth_sites_and_production(self):
        m = report.metrics(game(), line())
        self.assertEqual(m['setup_production'], 10)
        self.assertEqual(m['six_production'], 22)
        self.assertEqual(m['final_production'], 26)
        self.assertEqual(m['first_growth'], 2)
        self.assertEqual(m['first_buildCity'], 3)
        self.assertEqual(m['first_city_pips'], 8)
        self.assertEqual(m['total_buys'], 5)
        self.assertEqual(m['dev_before_growth'], 1)
        self.assertEqual(m['dev_played'], 1)
        self.assertEqual(m['dev_unplayed'], 0)
        self.assertEqual(m['bank_paid'], 3)
        self.assertEqual(m['bank_received'], 1)
        self.assertEqual(m['setup_direct'], 0)
        self.assertEqual(m['setup_one_road'], 2)

    def test_blocked_road_and_neighbor_exclusion(self):
        edges = {1: {2}, 2: {1, 3}, 3: {2, 4}, 4: {3}}
        roads = {frozenset((1, 2)): 'red'}
        self.assertEqual(report.routes('red', edges, {1: 'red'}, roads), (set(), {3}))
        roads[frozenset((2, 3))] = 'blue'
        self.assertEqual(report.routes('red', edges, {1: 'red'}, roads), (set(), set()))
        self.assertEqual(report.routes('red', edges, {4: 'blue'}, roads), ({1, 2}, set()))

    def test_proven_holds_only(self):
        def holds(*events):
            return list(report.guaranteed_ends([*events, END], 'red', GRANT))
        self.assertEqual(holds(), [1])
        for actor, move in [('red', dict(type='buyDevCard')),
                            ('blue', dict(type='playMonopoly', resource='sheep')),
                            ('red', dict(type='discardResources', resources={'ore': 1})),
                            ('blue', dict(type='stealFromPlayer', target='red'))]:
            self.assertFalse(holds((1, actor, move)))
        self.assertFalse(holds(*[(1, 'blue', dict(type='buyDevCard'))]*25))
        self.assertFalse(list(report.guaranteed_ends([END], 'red', {})))

    def test_counter_debits_and_nonbinding_offers(self):
        quote = dict(type='proposeTrade', offering={'sheep': 1}, requesting={'brick': 1},
                     counterTo=1)
        trace = [(1, 'red', dict(type='proposeTrade', offering={'brick': 1},
                                 requesting={'sheep': 2})),
                 (1, 'blue', quote),
                 (1, 'red', dict(type='confirmTrade', tradeId=2)), END]
        grant = dict(wheat=1, ore=1)
        self.assertEqual(list(report.guaranteed_ends(trace, 'red', grant)), [1])
        self.assertFalse(list(report.guaranteed_ends(trace[:2]+[END], 'red', grant)))
        self.assertFalse(list(report.guaranteed_ends(
            trace + [(2, 'blue', dict(type='endTurn'))], 'blue', GRANT)))

    def test_missing_timings_and_paired_intervals(self):
        rows = [dict(seed=i, field='mixed', seat=0, control={'t': i, 'when': None if i else 2},
                     trial={'t': i+1, 'when': 3}) for i in range(3)]
        stats = report.aggregate(rows)['metrics']
        self.assertEqual(stats['t']['ci95'], [1., 1.])
        self.assertEqual(stats['when']['n'], 1)
        self.assertIsNone(stats['when']['ci95'])
        self.assertEqual(stats['when']['delta'], 1.)
        self.assertEqual(report.aggregate([])['pairs'], 0)

    def test_no_layout_read_without_complete_report(self):
        with TemporaryDirectory() as folder, patch.object(
                report, 'layout', side_effect=AssertionError('premature layout')):
            with self.assertRaisesRegex(ValueError, 'completed panel'):
                report.analyze(folder)

    def test_invalid_upgrade(self):
        g = game()
        g['trace'][-1][2]['vertex'] = pt(8)
        with self.assertRaisesRegex(ValueError, 'upgrade'):
            report.metrics(g, line())
