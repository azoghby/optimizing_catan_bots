"""Synthetic completed reports. Never invoke a player or the simulator."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import SkipTest, TestCase
from unittest.mock import patch

try:
    from evaluations import v3_market_report as market
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(f'Optional arena dependency missing: {exc.name}') from exc

from tests.test_v3_arena import ARMS, COLORS, trial


def pair(key, left=False, right=False):
    row = trial(key, left, right)
    for name, g in row['games'].items():
        hero = g['hero']
        rival = COLORS[(g['seat'] + 1) % 4]
        g['market'] = {c: {} for c in COLORS}
        deals = int(name == ARMS[1])
        g['market'][hero] = dict(offers=2, own_turn=deals, net_cards=deals)
        g['market'][rival] = dict(other_turn=deals, net_cards=-deals)
        g['turns'] = 9
        g['hero_moves'] = dict(proposeTrade=2, confirmTrade=deals, endTurn=2)
        g['counts'] = dict(g['hero_moves'], endTurn=8)
        g['us'] = [1000] * sum(g['hero_moves'].values())
        g['actions'] = sum(g['counts'].values())
        for i, monitor in enumerate(g['monitors']):
            monitor['moves'] = len(g['us']) if i == g['seat'] else 2
    return row


class MarketReportTest(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.keys = market.arena.grid(400, 4, ('mixed',))
        self.rows = [pair(key, i in (1, 2), i in (0, 2)) for i, key in enumerate(self.keys)]
        # Two different opponents win the fourth board.
        self.rows[3]['games'][ARMS[1]]['winner'] = COLORS[2]
        manifest = dict(start=400, count=4, fields=['mixed'], policies=ARMS,
                        revision='a' * 40, digest='b' * 64)
        self.write('manifest.json', manifest)
        self.write('report.json', market.arena.report(self.rows, self.keys, ARMS))
        for row in self.rows:
            self.write(str(row['key'][0]) + '.json', row)

    def write(self, filename, value):
        (self.folder / filename).write_text(json.dumps(value))

    def test_inflated_imports(self):
        g = self.rows[0]['games'][ARMS[0]]
        g['market'][g['hero']]['bank_got']=100000
        with self.assertRaises(ValueError):
            market.measures(g)

    def test_closed_trial_groups_and_equal_board_weights(self):
        with patch.object(market.arena, 'game', side_effect=AssertionError('must remain offline')):
            groups = market.analyze(self.folder)['groups']
        self.assertEqual({k: g['pairs'] for k, g in groups.items()},
                         dict(all=4, gain=1, loss=1, neutral=2, rival_switch=1, flip=2))
        data = groups['all']['metrics']
        self.assertAlmostEqual(data['hero_turns']['control'], 2.25)
        self.assertAlmostEqual(data['own_deals_per_offer']['delta'], .5)
        self.assertAlmostEqual(data['own_deals_per_hero_turn']['delta'], (1/3 + 3/2) / 4)
        self.assertAlmostEqual(data['hero_deals_per_turn']['delta'], 1/9)
        self.assertAlmostEqual(data['hero_moves_per_turn']['delta'], 1/9)
        self.assertAlmostEqual(data['table_moves_per_turn']['delta'], 1/9)
        self.assertEqual(data['net_cards_per_deal']['n'], 0)
        self.assertIsNone(data['net_cards_per_deal']['delta'])

    def test_skip_zero_offer_board_for_both_arms(self):
        g = self.rows[0]['games'][ARMS[0]]
        g['market'][g['hero']]['offers'] = 0
        for name in ('counts', 'hero_moves'):
            g[name]['rejectTrade'] = g[name].pop('proposeTrade')
        groups = market.summarize(self.rows, ARMS)
        self.assertEqual(groups['all']['metrics']['own_deals_per_offer']['n'], 3)
        self.assertEqual(groups['all']['metrics']['hero_deals_per_turn']['n'], 4)
        self.assertIsNone(groups['gain']['metrics']['own_deals_per_offer']['delta'])

    def test_no_report_refuses_before_reading_manifest_or_results(self):
        (self.folder / 'report.json').unlink()
        with patch.object(Path, 'read_text', side_effect=AssertionError('opened an interim file')):
            with self.assertRaisesRegex(ValueError, 'no completed report'):
                market.read(self.folder)

    def test_grid_validation(self):
        self.write('404.json', self.rows[0])
        with self.assertRaisesRegex(ValueError, 'extra board'):
            market.read(self.folder)
        (self.folder / '404.json').unlink()
        (self.folder / '401.json').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing'):
            market.read(self.folder)
        self.write('401.json', self.rows[0])
        with self.assertRaisesRegex(ValueError, 'Unpaired'):
            market.read(self.folder)

    def test_stale_summary_rejected(self):
        self.write('report.json', {'pairs': 4})
        with self.assertRaisesRegex(ValueError, 'does not reproduce'):
            market.analyze(self.folder)

    def test_market_ledger_and_match_validation(self):
        game = self.rows[0]['games'][ARMS[1]]
        game['market'][game['hero']]['net_cards'] = 9
        with self.assertRaisesRegex(ValueError, 'do not balance'):
            market.measures(game)
        game['market'][game['hero']]['offers'] = 5
        with self.assertRaisesRegex(ValueError, 'ledgers disagree'):
            market.measures(game)
        game['matched'] = False
        self.write('400.json', self.rows[0])
        with self.assertRaisesRegex(ValueError, 'Wrong game assignment'):
            market.analyze(self.folder)
