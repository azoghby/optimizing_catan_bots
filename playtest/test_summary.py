import tempfile
import unittest
from pathlib import Path
if __package__:
    from .summarize import read_games, summarize
else:
    from summarize import read_games, summarize

HEADER = Path(__file__).with_name("template.csv").read_text()
GAME = "T1,G1,v_17,6-30,yes,yes,yes,5,,4,22,trade,private note,no\n"


class SummaryTest(unittest.TestCase):
    def report(self, data, **options):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            path.write_text(HEADER + data)
            return summarize(read_games([path]), **options)

    def test_equal_weight_and_missing(self):
        data = GAME + GAME.replace("G1", "G2") + "T2,G1,v_17,6-30,no,yes,no,1,,,,,,no\n"
        result = self.report(data + "T3,G1,v_17,,yes,no,,,,,,setup,,\n")
        for expected in ("50.0%", "3.00/5", "2/3 offline", "no data", "3/4 attempts"):
            self.assertIn(expected, result)
        for private in ("T1", "private note"):
            self.assertNotIn(private, result)

    def test_assisted_blank_and_legacy_outcomes_are_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            current = Path(directory) / "current.csv"
            legacy = Path(directory) / "old.csv"
            current.write_text(HEADER + GAME.replace("yes,yes,yes", "yes,yes,no")
                               + GAME.replace("G1", "G2").replace("note,no", "note,YES")
                               + GAME.replace("G1", "G3").replace("note,no", "note,")
                               + GAME.replace("G1", "G4").replace("note,no", "note,unknown"))
            legacy.write_text(HEADER.replace(",assisted", "") + GAME.replace("G1", "G5").replace("note,no", "note"))
            result = summarize(read_games([legacy, current]))
            self.assertIn("Unassisted | Red wins 0 / 1 known outcomes | 0.0%", result)
            self.assertIn("Assisted | Red wins 1 / 1 known outcomes | 100.0%", result)
            self.assertIn("Assistance unknown | Red wins 3 / 3 known outcomes | 100.0%", result)
            first = summarize(read_games([legacy, current]), first=True)
            self.assertIn("Unassisted | Red wins 0 / 0 known outcomes | no data", first)
            self.assertIn("Assistance unknown | Red wins 1 / 1 known outcomes", first)

    def test_assistance_validation(self):
        for value in ("note,maybe", "note"):
            with self.assertRaises(ValueError):
                self.report(GAME.replace("note,no", value))

    def test_validation(self):
        for invalid in (GAME + GAME, GAME.replace(",5,", ",6,"), GAME.replace("yes,yes,yes", "yes,no,yes")):
            with self.assertRaises(ValueError):
                self.report(invalid)

    def test_first_attempt_retains_failure_and_separates_versions(self):
        data = ("T1,G0,v_17,,yes,no,,2,,,,launch,,\n" + GAME
                + GAME.replace("v_17", "v_18").replace("G1", "G2"))
        report = self.report(data, first=True)
        self.assertIn("v_17 | 1 testers | 0/1 attempts completed", report)
        self.assertIn("launch  1 attempts", report)
        self.assertIn("credibility  no data", report)
        self.assertIn("v_18 | 1 testers | 1/1 attempts completed", report)
        self.assertIn("credibility  5.00/5", report)
        partial = self.report(data, first=True, include_partial=True)
        self.assertIn("credibility  2.00/5", partial)
        self.assertIn("Red wins 0 / 0 known outcomes", partial)

    def test_unknown_outcomes_and_repeated_issue(self):
        data = GAME + GAME.replace("G1", "G2").replace("yes,yes,yes", "yes,yes,")
        report = self.report(data)
        self.assertIn("Red wins 1 / 1 known outcomes", report)
        self.assertIn("100.0% (1 testers, 1 missing)", report)
        self.assertIn("trade  2 attempts from 1 testers", report)

    def test_rejects_private_labels_and_malformed_fields_without_echo(self):
        for data in (GAME.replace("v_17", "SensitiveName"),
                     GAME.replace("T1", "=SensitiveName"),
                     GAME.replace("trade", "SensitiveName"),
                     GAME.replace("6-30", "SensitiveName"),
                     GAME.replace("22", "0"), GAME.replace("private note", "a,b")):
            with self.subTest(data=data), self.assertRaises(ValueError) as caught:
                self.report(data)
            self.assertNotIn("SensitiveName", str(caught.exception))

    def test_empty_and_quoted_notes(self):
        self.assertEqual(self.report(""), "No attempts recorded.")
        report = self.report(GAME.replace("private note", '"private,\nsecond line"'))
        self.assertNotIn("private", report)
        self.assertIn("1/1 attempts completed", report)

    def test_duplicate_across_files_even_in_first_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            path.write_text(HEADER + GAME)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                summarize(read_games([path, path]), first=True)

    def test_cli_errors_keep_paths_and_data_private(self):
        import subprocess
        import sys
        script = Path(__file__).with_name("summarize.py")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "SecretName.csv"
            for content in (None, b"\xff", (HEADER + '"unclosed').encode(),
                            (HEADER + GAME.replace("v_17", "SecretName")).encode()):
                if content is not None:
                    path.write_bytes(content)
                result = subprocess.run([sys.executable, str(script), str(path)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("SecretName", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
