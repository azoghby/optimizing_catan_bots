"""Synthetic admission, redaction and replay gates. No archived data required."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from unittest import SkipTest

try:
    from evaluations import v3_restore as restore
except ModuleNotFoundError as error:
    if error.name != 'openhex':
        raise
    raise SkipTest('Optional OpenHex reference engine required') from error


class RestoreTests(TestCase):
    def test_incomplete_does_not_read_pair_data(self):
        with TemporaryDirectory() as tmp, patch.object(
                restore.v3_market_report, 'read', side_effect=AssertionError), patch.object(
                restore.v3_changes, 'read', side_effect=AssertionError):
            path = Path(tmp)
            (path / 'manifest.json').write_text(json.dumps(dict(policies=['a', 'b'], count=16, cached=True)))
            (path / '1234.json').write_text('never open incomplete boards')
            with self.assertRaisesRegex(ValueError, 'completed'):
                restore._preflight(path)
            (path / 'report.json').write_text(json.dumps(dict(pairs=15, arms=dict(a={}, b={}))))
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                restore._preflight(path)
            (path / 'SOURCE_DRIFT').touch()
            with self.assertRaisesRegex(ValueError, 'quarantined'):
                restore._preflight(path)

    def test_shared_panel_requires_completed_changes(self):
        with TemporaryDirectory() as tmp, patch.object(
                restore.v3_market_report, 'read', side_effect=AssertionError):
            path = Path(tmp)
            (path / 'manifest.json').write_text(json.dumps(
                dict(policies=['auctionv22', 'trial'], count=16, cached=True, shared_control=True)))
            (path / 'report.json').write_text(json.dumps(dict(pairs=16, arms=dict(auctionv22={}, trial={}))))
            with self.assertRaisesRegex(ValueError, 'completed panel'):
                restore._preflight(path)

    def test_decode_is_stable_under_sorted_json(self):
        move = dict(type='proposeTrade', offering=dict(wood=1, brick=1), requesting=dict(wheat=1, ore=1))
        stored = json.loads(json.dumps(move, sort_keys=True))
        action = restore._action(stored, 'red')
        self.assertEqual([k.value for k in action.offering], ['wood', 'brick'])
        self.assertEqual([k.value for k in action.requesting], ['wheat', 'ore'])
        self.assertEqual(list(stored['offering']), ['brick', 'wood'])
        with self.assertRaises(ValueError):
            restore._action(dict(stored, requesting=dict(unknown=1)), 'red')

    def test_uninvolved_card_theft_and_opposing_inventory_are_private(self):
        view = dict(players=[dict(color='red', hand=dict(sheep=2)), dict(color='white', hand={})],
                    devCardDeck=dict(remaining=20))
        restore._private_check(view, [dict(type='devCardBought', player='red', card='knight')], 'red')
        for e in [dict(type='devCardBought', player='white', card='knight'),
                  dict(type='resourceStolen', player='white', target='blue', resource='ore')]:
            with self.assertRaisesRegex(ValueError, 'unfiltered'):
                restore._private_check(view, [e], 'red')
        view['players'][1]['devCardsBoughtThisTurn'] = dict(knight=1)
        with self.assertRaisesRegex(ValueError, 'unfiltered'):
            restore._private_check(view, [], 'red')

    def test_prefix_before_target_requires_matching_geometry_and_actor(self):
        game = dict(hero='red', trace=[[0, 'blue', dict(type='placeInitialSettlement')]], board_id='bad')
        with self.assertRaisesRegex(ValueError, 'geometry'):
            restore._replay(7, game, 0)
        with patch.object(restore, 'digest', return_value='bad'):
            with self.assertRaisesRegex(ValueError, 'scheduler'):
                restore._replay(7, game, 0)

    @staticmethod
    def fixture():
        archive = object.__new__(restore.Archive)
        archive._cfg = dict(policies=['a', 'b'], cached=True, start=100)
        archive.steps = {101: 1}
        archive._pairs = {101: dict(games={k: dict(hero='red', trace=[
            [1, 'red', {'type': 'rollDice'}], [1, 'red', {'type': kind}]])
            for k, kind in zip(('a', 'b'), ('endTurn', 'buyDevCard'))})}
        return archive

    def test_only_admit_equal_observations_and_both_reproduced_choices(self):
        archive = self.fixture()
        root = ({}, {'currentPlayer': 'red'}, [])
        with self.assertRaises(ValueError):
            archive.decision(101, 0)
        with patch.object(restore, '_replay', side_effect=[root, ({}, root[1], [{'type': 'rollDice'}])]):
            with self.assertRaisesRegex(ValueError, 'histories'):
                archive.decision(101, 1)
        moves = [dict(type='endTurn'), dict(type='buyDevCard')]
        with patch.object(restore, '_replay', return_value=root), patch.object(
                restore, '_verify_world') as check, patch.object(restore, '_choose',
                side_effect=moves + moves[::-1]):
            out = archive.decision(101, 1)
            check.assert_called_once()
            self.assertIsInstance(out, restore.Decision)
            self.assertEqual((out.index, out.prompt, out.moves), (1, 1, tuple(moves)))
            with self.assertRaisesRegex(ValueError, 'policy action'):
                archive.decision(101, 1)

    def test_invalid_redeterminization_or_action_rejects(self):
        archive = self.fixture()
        with patch.object(restore, '_replay', return_value=({}, {}, [])), patch.object(
                restore, '_verify_world', side_effect=ValueError('redetermined action illegal')), patch.object(
                restore, '_choose', side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, 'illegal'):
                archive.decision(101, 1)
