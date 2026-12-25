"""No network access or real credentials required."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from evaluations import goal_ranked as runner
from evaluations.hexbridge import ladder
from evaluations.goal_auctionv22 import Candidate
from evaluations.goal_rwealth import Candidate as Funded


class Profiles(TestCase):
    def test_identity(self):
        self.assertIs(Candidate, Funded)
        self.assertEqual(runner.profile_for('auctionv21', False), ('expert', 'CatanOfflineExpert'))
        self.assertEqual(runner.profile_for('auctionv22', True), ('auctionv22', 'AuctionV22'))
        with self.assertRaises(ValueError):
            runner.profile_for('auctionv21', True)
        with self.assertRaises(ValueError):
            runner.profile_for('auctionv22', False)
        with self.assertRaises(ValueError):
            runner.profile_for('rwealth', False)

    def test_wrong_profile_refused(self):
        api = Mock(return_value={'name':'CatanOfflineExpert', 'mode':'4p'})
        with self.assertRaises(ValueError):
            runner.public_status(api, 'AuctionV22')

    def test_separate_registration_keeps_original_key(self):
        with TemporaryDirectory() as folder, patch.object(runner, 'HOME', Path(folder)), \
             patch.object(runner, 'register') as register, patch.object(runner, 'API') as api, \
             patch.object(runner, 'client_lock') as lock, \
             patch('sys.argv', ['goal_ranked', 'auctionv22', '--separate', '--register']):
            original = Path(folder) / 'expert.key'
            original.write_text('test-fixture')
            runner.main()
            register.assert_called_once_with(Path(folder) / 'auctionv22.key', 'AuctionV22')
            lock.assert_called_once_with('expert')
            api.assert_not_called()
            self.assertEqual(original.read_text(), 'test-fixture')

    def test_registration_requires_explicit_profile(self):
        with patch('sys.argv', ['goal_ranked', 'auctionv22', '--register']), \
             patch.object(runner, 'register') as register, patch('sys.stderr'):
            with self.assertRaises(SystemExit):
                runner.main()
            register.assert_not_called()

    def test_other_identity_in_queue_or_active_prevents_join(self):
        for active, queued in (([{}], False), ([], True)):
            with self.subTest(active=active, queued=queued), TemporaryDirectory() as folder, \
                 patch.object(ladder, 'HOME', Path(folder)), patch.object(ladder, 'API') as other:
                (Path(folder) / 'expert.key').write_text('original-test')
                other.return_value.side_effect = [{'queued': {'4p': queued}}, active]
                api = Mock(side_effect=[[], {'queued': {'4p': False}}])
                with self.assertRaisesRegex(RuntimeError, "other profile"):
                    ladder.play(api, 'expert', separate=True)
                self.assertEqual(other.return_value.call_args_list[0].args[0], 'queue/status')
                self.assertEqual(api.call_count, 2)

    def test_immediate_resume_never_queries_sibling(self):
        with TemporaryDirectory() as folder, patch.object(ladder, 'HOME', Path(folder)), \
             patch.object(ladder, 'check_other_profile') as check, patch.object(ladder, 'match') as match:
            api = Mock(return_value=[{'id': 'active'}])
            match.return_value = {'status': 'completed'}
            ladder.play(api, 'expert', policy=Candidate, separate=True)
            check.assert_not_called()
            match.assert_called_once_with(api, 'active', 'expert', policy=Candidate)
            self.assertTrue((Path(folder) / 'auctionv22.jsonl').is_file())
            self.assertFalse((Path(folder) / 'expert.jsonl').exists())
