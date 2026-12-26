"""Independent compact-screen checks and synthetic temporal interventions."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from evaluations import v3_results as results


def screen(old, new, start=10):
    return dict(source=dict(start=start, count=len(old), fields=['normal', 'mixed'],
                            policies=['z_control', 'a_trial']),
                arms={'a_trial': dict(outcomes=new), 'z_control': dict(outcomes=old)})


class CompactReview(TestCase):
    def test_exact_direction_and_seat_field_order(self):
        panel = screen('0000000010000000', '1111000000000000')
        stats = results.compare(panel, 'z_control', 'a_trial')
        self.assertEqual(stats['wins'], [1, 4])
        self.assertEqual((stats['gains'], stats['losses']), (4, 1))
        self.assertEqual(stats['p'], 12 / 32)
        self.assertEqual(stats['fields'], {'normal': 37.5, 'mixed': 0.})
        self.assertEqual(stats['seats'], {'0': 0., '1': 25., '2': 25., '3': 25.})
        reverse = results.compare(panel, 'a_trial', 'z_control')
        self.assertEqual(reverse['delta_pp'], -stats['delta_pp'])
        self.assertEqual(reverse['p'], stats['p'])

    def test_incomplete_support_and_overlapping_ranges(self):
        for old, new in [('0'*8, '1'*8), ('0'*16, '0'*16)]:
            self.assertIsNone(results.compare(screen(old, new), 'z_control', 'a_trial')['ci_pp'])
        with self.assertRaises(ValueError), redirect_stdout(StringIO()):
            results.show(dict(one=screen('0'*8, '1'*8), two=screen('0'*8, '1'*8, start=17)))

    def test_duplicate_fields_or_unlisted_arm(self):
        for case in ('fields', 'arms', 'policies'):
            panel = screen('0'*8, '1'*8)
            if case == 'fields':
                panel['source']['fields'] = ['normal', 'normal']
            elif case == 'arms':
                panel['arms']['unlisted'] = dict(outcomes='0'*8)
            else:
                panel['source']['policies'].append('a_trial')
            with self.assertRaises(ValueError):
                results.compare(panel, 'z_control', 'a_trial')

    def test_original_six_screens_preserve_pairing(self):
        saved = results.read(Path(results.__file__).parent / 'deal_data/v3_screens.json')
        seeds = set()
        runs = 0
        for name in ('adapt64', 'retry64', 'learning128', 'panel1', 'panel2', 'trade256'):
            panel = saved[name]
            config = panel['source']
            ids = set(range(config['start'], config['start'] + config['count']))
            self.assertTrue(seeds.isdisjoint(ids))
            seeds |= ids
            self.assertEqual(set(config['policies']), set(panel['arms']))
            runs += len(ids) * len(panel['arms'])
            first = config['policies'][0]
            for second in config['policies'][1:]:
                stats = results.compare(panel, first, second)
                bits = [panel['arms'][k]['outcomes'] for k in (first, second)]
                pairs = list(zip(*bits, strict=True))
                self.assertEqual((stats['gains'], stats['losses']),
                                 (pairs.count(('0', '1')), pairs.count(('1', '0'))))
        self.assertEqual((len(seeds), runs), (768, 3072))
        self.assertEqual(saved['learning128']['source']['policies'], ['v3adaptpop', 'v3adapt'])
        for name, wins in [('panel1', [49, 60]), ('trade256', [107, 105])]:
            self.assertEqual(results.compare(saved[name], 'auctionv22', 'v3trade')['wins'], wins)


class TransferReview(TestCase):
    def test_own_and_later_labels_cannot_change_current_block(self):
        try:
            from evaluations import v3_transfer as transfer
        except ModuleNotFoundError as error:
            if error.name != 'openhex':
                raise
            self.skipTest('Optional OpenHex engine required')

        def row(board, positive):
            return dict(board=board, x=['off accept', 'six', 'False', 'True'],
                        results=[[0, 1] if positive else [1, 0]] * 8)

        def run(positive):
            with TemporaryDirectory() as tmp:
                path = Path(tmp)
                transfer.challenge([row(1, True)], [row(32, positive), row(63, positive),
                                                   row(64, True)], path, 32, 64)
                return transfer.read(path, 'choices.json'), transfer.read(path, 'before-32.json')

        a, prior = run(True)
        b, other = run(False)
        self.assertEqual(prior, other)
        self.assertEqual(a[:2], b[:2])
        self.assertEqual([r['choices']['frozen'] for r in a], [r['choices']['frozen'] for r in b])
        self.assertTrue(a[-1]['choices']['updating'])
        self.assertFalse(b[-1]['choices']['updating'])
