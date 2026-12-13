from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
if __package__:
    from .package import build, RELEASES
else:
    from package import build, RELEASES


class PilotPackageTest(unittest.TestCase):
    def test_build_contains_policies_and_no_private_data(self):
        with TemporaryDirectory() as folder:
            archive = Path(folder) / "practice.zip"
            build(archive)
            with ZipFile(archive) as bundle:
                self.assertIsNone(bundle.testzip())
                root = "Offline practice/"
                names = set(bundle.namelist())
                for name in names:
                    self.assertTrue(name.startswith(root))
                    self.assertFalse(set(Path(name).parts) & {"..", ".git", ".local", ".venv", ".upstream"})
                    self.assertNotIn(".sqlite", name)
                    if name.endswith(".csv"):
                        self.assertEqual(name, root + "template.csv")
                for label in RELEASES:
                    self.assertIn(root + f"pilot_policies/_catan_{label}/player.py", names)
                self.assertEqual(bundle.read(root + "patches/draft-default.patch").count(b"V_17"), 3)
                self.assertIn(root + "bots/player.py", names)
                self.assertIn(root + "launch.py", names)
                self.assertIn(root + "feedback.html", names)
                self.assertIn(root + "Start.command", names)
