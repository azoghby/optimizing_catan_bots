import json
from pathlib import Path
import unittest

from evaluations.r_city_audit import warnings
from evaluations.goal_competition import EXPERT

CASE = Path(__file__).resolve().parents[1] / '.local/ladder/live2/replays/99020721c9bd4873.json'


class CityAudit(unittest.TestCase):
    def test_reject_unfinished(self):
        with self.assertRaises(ValueError):
            list(warnings(dict(status='active')))

    @unittest.skipUnless(CASE.exists(), 'Optional historical game required')
    def test_historical_dependencies_and_identity(self):
        try:
            from evaluations.hexbridge import local
        except ModuleNotFoundError as exc:
            if exc.name == 'openhex':
                self.skipTest('Optional reference engine required')
            raise
        doc = json.loads(CASE.read_text())
        rows = list(warnings(doc))
        self.assertEqual([(r['trade'], r['hero'], r['partner']) for r in rows if r['warning']],
                         [(107, 'tradeExecuted', 'cityBuilt'), (319, 'unused', 'unused')])
        player = next(p for p in doc['players'] if p['botId'] == EXPERT)
        player.update(botId='alternate', name='AuctionV22')
        self.assertEqual(rows, list(warnings(doc, 'alternate')))
