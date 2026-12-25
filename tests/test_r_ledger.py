import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from evaluations.r_ledger import display_name, ledger


class PublicLedger(TestCase):
    def test_reject_non_identifiers_before_opening_logs(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"data.json"
            path.write_text(json.dumps([dict(game="../other")]))
            with self.assertRaisesRegex(ValueError, "Invalid public"):
                list(ledger([path]))

    def test_formula_like_opponent(self):
        self.assertEqual(display_name(" \t=10+1"), "' \t=10+1")
        self.assertEqual(display_name("Blue"), "Blue")
