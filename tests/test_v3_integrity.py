"""Synthetic completed ledgers. No policies, network or engine continuations."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import SkipTest, TestCase
from unittest.mock import patch

try:
    from evaluations import v3_arena as arena, v3_integrity as audit
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(str(exc)) from exc


def trace():
    return [[0, c, {'type': k}] for c in ('red', 'blue', 'white', 'orange',
                                         'orange', 'white', 'blue', 'red')
            for k in ('placeInitialSettlement', 'placeInitialRoad')] + [
        [1, 'red', dict(type='rollDice')],
        [1, 'red', dict(type='proposeTrade', offering={'wood': 1}, requesting={'ore': 2})],
        [1, 'blue', dict(type='proposeTrade', offering={'ore': 1}, requesting={'wood': 2},
                         counterTo=1)],
        [1, 'red', dict(type='confirmTrade', tradeId=2)],
        [1, 'red', dict(type='buyDevCard')],
        [1, 'red', dict(type='buildCity')],
    ]


def game(seed=0, name='control', moves=None):
    moves = moves or trace()
    colors = audit.COLORS
    hero = colors[seed]
    digest = sha256()
    counts = {c: Counter() for c in colors}
    for _, c, move in moves:
        digest.update(json.dumps([c, move], sort_keys=True).encode())
        counts[c][move['type']] += 1
    market = dict(red=dict(offers=1, own_turn=1, net_cards=-1, dev_cards_bought=1),
                  blue=dict(counters=1, other_turn=1, net_cards=1), white={}, orange={})
    return dict(seed=seed, seat=seed, field='normal', policy=name, hero=hero, matched=True,
                board_id=audit.board_id(seed), actions_sha256=digest.hexdigest(), trace=moves,
                winner=moves[-1][1], turns=moves[-1][0], actions=len(moves), market=market,
                counts=sum(counts.values(), Counter()), hero_moves=counts[hero],
                us=[45]*sum(counts[hero].values()),
                monitors=[dict(moves=sum(counts[c].values()), peak=45, over_budget=0)
                          for c in colors])


class IntegrityTests(TestCase):
    def test_cli_forwards_replay_count(self):
        with patch.object(audit, 'audit', return_value={}) as check, patch('builtins.print'):
            audit.main(['example', '--replay', '4'])
            check.assert_called_once_with(folder=Path('example'), replay_pairs=4)

    def test_rival_divergence_and_unexplained_endings(self):
        left, right = game(), game()
        self.assertIsNone(audit.divergence(left, right))
        right['winner'] = 'blue'
        with self.assertRaises(ValueError):
            audit.divergence(left, right)
        right['trace'][18][2]['requesting']['wood'] = 1
        diff = audit.divergence(left, right)
        self.assertTrue(diff['rival_first'])
        self.assertEqual(diff['step'], 18)
        right['trace'][18][1] = 'white'
        with self.assertRaises(ValueError):
            audit.divergence(left, right)

    def test_board_generated_independently_of_agreement_between_arms(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            policies = ['control', 'trial']
            keys = arena.grid(0, 4, ['normal'])
            manifest = dict(policies=policies, start=0, count=4, fields=['normal'],
                            revision='1'*40, digest='2'*64)
            arena.save(path/'manifest.json', manifest)
            rows = []
            for key in keys:
                row = dict(key=list(key), games={n: game(key[0], n) for n in policies})
                rows.append(row)
                arena.save(path/f'{key[0]}.json', row)
            arena.save(path/'report.json', arena.report(rows, keys, policies))
            with patch.object(audit, 'replay') as verify:
                self.assertEqual(audit.audit(path)['games'], 8)
                verify.assert_not_called()
                seeds = audit.audit(path, 1)['replayed_seeds']
                self.assertEqual([c.args[0]['seed'] for c in verify.call_args_list], seeds * 2)
            for row in rows[0]['games'].values():
                row['board_id'] = 'e'*64
            arena.save(path/'0.json', rows[0])
            with self.assertRaisesRegex(ValueError, 'reference seed'):
                audit.audit(path)

    def test_refuses_unfinished_panel_before_opening_pairs(self):
        with TemporaryDirectory() as folder, patch.object(audit, 'read') as read:
            path = Path(folder)
            with self.assertRaises(ValueError):
                audit.audit(path)
            trial = path/'trial'
            trial.mkdir()
            arena.save(path/'manifest.json', dict(policies=['control', 'trial', 'missing']))
            arena.save(trial/'manifest.json', dict(policies=['control', 'trial'], shared_control=True))
            arena.save(trial/'report.json', {})
            with self.assertRaisesRegex(ValueError, 'unfinished'):
                audit.audit(trial)
            read.assert_not_called()

    def test_rejects_corruption_even_with_correct_global_sums(self):
        for defect in ('timing', 'turn', 'price', 'digest', 'actor', 'counts', 'setup', 'partner'):
            row = game()
            if defect == 'timing':
                row['us'][0] += 1
            elif defect == 'turn':
                row['trace'][16][0] = 2  # Turn stamps are outside the digest.
            elif defect == 'price':
                row['market']['red']['net_cards'] = 1
                row['market']['blue']['net_cards'] = -1
            elif defect == 'digest':
                row['actions_sha256'] = 'd'*64
            elif defect == 'actor':
                row['monitors'][1]['moves'] -= 1
                row['monitors'][2]['moves'] += 1
            elif defect == 'counts':
                row['counts']['buildCity'] -= 1
                row['counts']['buildRoad'] += 1
                row['hero_moves']['buildCity'] -= 1
                row['hero_moves']['buildRoad'] += 1
            elif defect == 'setup':
                row['trace'][0][1] = 'blue'
            else:
                row['trace'][19][2]['partner'] = 'orange'
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                audit.check_game(row, row['board_id'])

    def test_seeded_seven_and_card_age(self):
        # Seed 1 rolls six then seven. The first development draw is a Knight.
        moves = trace()[:-1] + [[1, 'red', dict(type='endTurn')], [2, 'blue', dict(type='rollDice')],
                                 [2, 'blue', dict(type='buildCity')]]
        with self.assertRaisesRegex(ValueError, 'seven'):
            audit.check_game(game(1, moves=moves), audit.board_id(1))
        moves.insert(-1, [2, 'blue', dict(type='moveRobber')])
        audit.check_game(game(1, moves=moves), audit.board_id(1))
        fresh = trace()[:-1] + [[1, 'red', dict(type='playKnight')]]
        with self.assertRaisesRegex(ValueError, 'development'):
            audit.check_game(game(1, moves=fresh), audit.board_id(1))
        moves.pop()
        for turn, actor in enumerate(audit.COLORS[1:], 2):
            if turn > 2:
                moves.append([turn, actor, dict(type='rollDice')])
            moves.append([turn, actor, dict(type='endTurn')])
        moves.append([5, 'red', dict(type='playKnight')])
        audit.check_game(game(1, moves=moves), audit.board_id(1))
        moves[-1][2]['type'] = 'playMonopoly'
        with self.assertRaisesRegex(ValueError, 'development'):
            audit.check_game(game(1, moves=moves), audit.board_id(1))

    def test_fixed_replay_keeps_streams_separate_and_restores_resource_order(self):
        captured = []
        engine = SimpleNamespace()
        def execute(state, action):
            captured.append((engine.rng, action))
            return SimpleNamespace(success=True, error=None, state=state)
        engine.execute_action = execute
        state = SimpleNamespace(turn_number=1, winner=SimpleNamespace(value='red'))
        row = dict(seed=0, turns=1, winner='red', trace=[
            [1, 'red', dict(type=k)] for k in ('rollDice', 'stealFromPlayer', 'buyDevCard', 'rollDice')
        ] + [[1, 'red', dict(type='proposeTrade', offering={'brick': 1, 'wood': 1},
                            requesting={'ore': 1})]])
        with patch.object(audit, 'initial', return_value=state), \
             patch.object(audit.ref, 'OpenHexEngine', return_value=engine):
            audit.replay(row)
        self.assertIs(captured[0][0], captured[3][0])
        self.assertEqual(len({rng for rng, _ in captured}), 4)
        self.assertEqual([r.value for r in captured[-1][1].offering], ['wood', 'brick'])
