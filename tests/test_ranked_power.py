from unittest import TestCase
from unittest.mock import Mock, patch

from evaluations.hexbridge.ladder import play
from evaluations.hexbridge.power import low_battery


class RankedPower(TestCase):
    @patch("evaluations.hexbridge.power.sys.platform", "darwin")
    @patch("evaluations.hexbridge.power.subprocess.check_output")
    def test_new_matches(self, read):
        for source, charge, expected in (("AC", 2, False), ("Battery", 24, True),
                                         ("Battery", 25, False)):
            read.return_value = f"Now drawing from '{source} Power'\n {charge}%;"
            self.assertEqual(low_battery(), expected)

    @patch("evaluations.hexbridge.ladder.low_battery", return_value=True)
    def test_do_not_join(self, check):
        api = Mock(side_effect=[[], {"queued": {"4p": False}}])
        with self.assertRaisesRegex(RuntimeError, "Battery"):
            play(api, "expert")
        self.assertEqual(api.call_count, 2)

    @patch("evaluations.hexbridge.ladder.time.sleep")
    @patch("evaluations.hexbridge.ladder.low_battery", return_value=True)
    @patch("evaluations.hexbridge.ladder.match", side_effect=StopIteration)
    def test_already_committed(self, match, check, sleep):
        game = [{"id": "existing"}]
        for sequence in ([game], [[], {"queued": {"4p": True}}, game]):
            with self.assertRaises(StopIteration):
                play(Mock(side_effect=sequence), "expert")
        self.assertEqual(match.call_count, 2)
        check.assert_not_called()
