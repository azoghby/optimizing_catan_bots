from unittest import TestCase
from evaluations.r_dealloop import cycle, features
from tests.test_trades import set_hand
from tests.test_v2win import road_position


def grid():
    return [dict(index=i, x={'bias': 1, 'sign': i%2}, results=[[0,1],[0,1]])
            for i in range(200)]


class DealLoop(TestCase):
    def test_future_labels_do_not_change_prior(self):
        rows = grid()
        expected = cycle(rows)
        for row in rows[160:]:
            row['results'] = [[1,0],[1,0]]
        changed = cycle(rows)
        self.assertEqual(expected['rounds'][:-1], changed['rounds'][:-1])
        last = changed['rounds'][-1]
        self.assertEqual(last['weights'], expected['rounds'][-1]['weights'])
        self.assertEqual(last['digest'], expected['rounds'][-1]['digest'])
        self.assertEqual(last['loss'], 80)
        self.assertEqual(len(last['board_delta']), 40)
        self.assertNotEqual(expected['untested_next'], changed['untested_next'])

    def test_neutral_policy_and_skips(self):
        rows = grid()
        for row in rows:
            row['results'] = [[1,1],[0,0]]
        rows[8] = dict(index=8, skip='no qualifying confirmation')
        result = cycle(rows)
        self.assertEqual(result['decisions'], 199)
        self.assertEqual(result['rounds'][0]['train'], 39)
        self.assertTrue(all(not r['cancellations'] for r in result['rounds']))

    def test_reject_invalid_data(self):
        for bad in (dict(index=1), dict(results=[[0,2],[1,0]]),
                    dict(x={'bias': 1}), dict(results=[[1,0]])):
            rows = grid()
            rows[0].update(bad)
            with self.assertRaises(ValueError):
                cycle(rows)

    def test_unseen_rival_cards_cannot_change_features(self):
        game, hero, rival = road_position(extra=0, points=6)
        set_hand(game, hero, (1,1,1,2,3))
        def observe():
            return features(game, hero, rival, (0,0,0,0,1), (1,0,0,0,0), 2)
        set_hand(game, rival, (2,0,0,0,0))
        first = observe()
        set_hand(game, rival, (0,2,0,0,0))
        self.assertEqual(first, observe())

    def test_archived_panels(self):
        import json
        from pathlib import Path
        folder = Path(__file__).resolve().parents[1] / 'evaluations' / 'deal_data'
        for label, n, switches, baseline, gain, loss in (
                ('general', 199, 67, 110, 16, 21), ('late', 85, 41, 50, 12, 8)):
            rows = [json.loads(s) for s in (folder / (label+'.jsonl')).read_text().splitlines()]
            result = cycle(rows)
            batches = result['rounds']
            self.assertEqual(result['decisions'], n)
            self.assertEqual(sum(len(r['cancellations']) for r in batches), switches)
            self.assertEqual([sum(r[k] for r in batches) for k in ('baseline','gain','loss')],
                             [baseline,gain,loss])
            if label == 'late':
                self.assertTrue(all(r['x']['threat'] for r in rows if 'x' in r))
