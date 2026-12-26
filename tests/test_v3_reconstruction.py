"""Audit the V3 trade-fork boundary. Never run a continuation."""
from copy import deepcopy
from random import Random
from unittest import SkipTest, TestCase, skipUnless
from unittest.mock import patch

try:
    from evaluations.hexbridge import local as ref
    from evaluations.r_actionlearn import Decision, pair
    from evaluations.r_convert_audit import filtered, restore
    from evaluations.r_position import Incompatible, _cards, _resources
    from evaluations.v2stress import BASE, ROOT, read_trace
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(str(exc)) from exc


class PublicConstraints(TestCase):
    def test_public_discard_determines_hidden_theft(self):
        events = [
            dict(type='resourcesProduced', production={'blue': {'brick': 1, 'wood': 8}}),
            dict(type='resourceStolen', player='white', target='blue'),
            dict(type='resourcesDiscarded', player='blue', resources={'brick': 1, 'wood': 3}),
        ]
        for seed in (0, 7, 13):
            sampled = deepcopy(events)
            hands = _resources(sampled, Random(seed))
            self.assertEqual(sampled[1]['resource'], 'wood')
            self.assertEqual(hands['blue']['wood'], 4)
            self.assertEqual(hands['white']['wood'], 1)
        events[-1]['resources'] = {'brick': 2, 'wood': 2}
        with self.assertRaises(Incompatible):
            _resources(events, Random(0))

    def test_fresh_draw_cannot_explain_a_public_play(self):
        buy = dict(type='devCardBought', player='blue')
        play = dict(type='knightPlayed', player='blue')
        with self.assertRaises(ValueError):
            _cards([buy.copy(), play], 'red', Random(0))
        events = [buy.copy(), dict(type='turnEnded', player='blue'), buy.copy(), play]
        _cards(events, 'red', Random(0))
        self.assertEqual(events[0]['card'], 'knight')

    def test_would_have_won_on_earlier_turn(self):
        events = [dict(type='settlementBuilt', player='blue') for _ in range(4)]
        events += [dict(type='cityBuilt', player='blue') for _ in range(4)]
        events += [dict(type='longestRoadAwarded', player='blue'), dict(type='turnEnded', player='blue')]
        with self.assertRaises(Incompatible):
            _cards(events, 'red', Random(1))


TRACE = ROOT / f'{BASE + 19}.jsonl.gz'


@skipUnless(TRACE.exists(), 'Optional local Sites archive unavailable')
class ArchivedFork(TestCase):
    def test_same_world_private_prefixes_and_fresh_card_in_both_arms(self):
        board, frames, _ = read_trace(TRACE)
        frame = frames[345]
        view, hero = frame['state'], frame['hero']
        events = [e for f in frames[:346] for e in f['delta']]
        original = deepcopy(events)
        moves = (dict(type='confirmTrade', tradeId=316, partner='white'),
                 dict(type='cancelTrade', tradeId=316))
        root = Decision(19, 345, board, view, hero, events, moves, 0., ())
        expected, assignments = restore(board, view, events, 130101900, simulator_history=True)
        self.assertEqual(filtered(expected, hero), view)
        active = next(p for p in view['players'] if p['color'] == hero)
        self.assertEqual(active['devCardsBoughtThisTurn'], {'roadBuilding': 1})
        snapshots = []

        def intercept(seed, mode, seat, *, initial, matched, **kwargs):
            self.assertTrue(matched)
            self.assertEqual(seed, 130101900)
            self.assertEqual(ref.to_json(initial), ref.to_json(expected))
            self.assertEqual(initial.turn_order[seat].value, hero)
            for name in [hero] + [c for c in view['turnOrder'] if c != hero]:
                history = []
                action = ref.Seat(board, mode).decide(filtered(initial, name), name, history)
                self.assertEqual(history, [ref.filter_event_for_player(e, name) for e in assignments])
                if name == hero:
                    self.assertEqual(history, events)
                    choice = ref._action_from_json(dict(ref.normalize_action_fields(action), player=hero))
                    self.assertIsNone(ref.OpenHexEngine()._validate(initial, choice))
                    snapshots.append(action)
            initial.turn_number += 1  # Any shared state would corrupt the next arm.
            return dict(winner=hero, hero=hero, actions=1, turns=initial.turn_number)

        with patch.object(ref, 'run', side_effect=intercept), patch.object(ref.Seat, 'decide'):
            pair(root, 0, seed_base=130100000)
        self.assertEqual(snapshots, list(moves))
        self.assertEqual(original, events)
