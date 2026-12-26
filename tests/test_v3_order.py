from collections import Counter
from contextlib import ExitStack
from random import Random
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from unittest import SkipTest

try:
    from evaluations import v3_order as order
except ModuleNotFoundError as error:
    if error.name != 'openhex':
        raise
    raise SkipTest('Optional OpenHex reference engine required') from error

SEATS = ('red', 'blue', 'white', 'orange')


def table():
    return dict(turnOrder=list(SEATS), currentPlayer='blue', turnNumber=3, pendingAction=None,
                trades=[dict(proposer='blue', tradeId=1, counterTo=None, accepting=[], rejected=[])])


def schedule(d, selector):
    return next(c for c in sorted(SEATS, key=lambda c: c == d['currentPlayer']) if selector(d, c))


class ScheduleTests(TestCase):
    def test_only_unanswered_and_pending_actions_preserved(self):
        d = table()
        rev = order.scheduler(8, 0, 'reverse')
        self.assertEqual(schedule(d, rev), 'orange')
        d['trades'][0]['accepting'].append('orange')
        d['trades'].append(dict(counterTo=1, proposer='white', tradeId=2))
        self.assertEqual(schedule(d, rev), 'red')
        d['trades'][0]['rejected'].append('red')
        self.assertEqual(schedule(d, rev), 'blue')
        d['trades'] = []
        self.assertEqual(schedule(d, rev), 'blue')
        d['pendingAction'] = dict(type='discardResources', players=dict(red=2, blue=5, orange=1))
        self.assertEqual(schedule(d, rev), 'red')
        self.assertEqual(schedule(d, rev), schedule(d, order.local.eligible))

    def test_rank_stable_under_private_state_and_counter_changes(self):
        d = table()
        selector = order.scheduler(5, 9, 'shuffle')
        first = schedule(d, selector)
        d.update(players=object(), bank=object(), devCardDeck=object(), nextTradeId=35)
        self.assertEqual(schedule(d, selector), first)
        d['trades'][0]['rejected'].append(first)
        ranking = order.priority(SEATS, 'blue', 3, 5, 9, 'shuffle')
        self.assertEqual(schedule(d, selector), ranking[1])
        self.assertEqual({order.priority(SEATS, 'blue', 3, 5, salt, 'shuffle')[0]
                          for salt in range(64)}, {'red','white','orange'})
        with self.assertRaises(ValueError):
            order.scheduler(8, 0, 'unknown')
        with self.assertRaises(ValueError):
            order.run(8, 'expert', 0, matched=False)

    def test_original_loop_matched_streams_and_no_global_patch(self):
        # Synthetic state machine exercises the actual local.run loop without playing Catan.
        expected = [Random(f'{prefix}-8').random() for prefix in ('dice','deck','theft')]
        native = order.local.eligible
        for name in ('native', 'reverse', 'shuffle'):
            state = SimpleNamespace(turn_order=list(order.local.PlayerColor), public=table(),
                                    winner=None, turn_number=3, is_setup_phase=False)
            state.public['board'] = {}
            actors, samples = [], []

            class DummySeat:
                def __init__(self, board, mode):
                    self.search_stats = Counter()

                def decide(self, d, actor, log):
                    actors.append(actor)
                    if actor != 'blue':
                        return dict(type='rejectTrade', tradeId=1)
                    return dict(type=['rollDice','buyDevCard','stealFromPlayer'][len(samples)])

            class Engine:
                def __init__(self, rng):
                    self.rng = rng

                def execute_action(self, state, action):
                    if action['type'] == 'rejectTrade':
                        state.public['trades'][0]['rejected'].append(action['player'])
                        self.rng.random()
                    else:
                        samples.append(self.rng.random())
                        if len(samples) == 3:
                            state.winner = state.turn_order[0]
                    return SimpleNamespace(state=state, events=[], success=True)

            with ExitStack() as ctx:
                for key, value in dict(Seat=DummySeat, OpenHexEngine=Engine, to_json=lambda s:s.public,
                        filter_state_for_player=lambda d,c: {}, strip_static_board=lambda d:d,
                        convert_state_field_names=lambda d:d, _action_from_json=lambda m:m,
                        normalize_action_fields=lambda m:m, activity=lambda *_:{}).items():
                    ctx.enter_context(patch.object(order.local, key, value))
                result = order.run(8, 'expert', 0, order=name, initial=state, action_limit=6)
            self.assertIs(order.local.eligible, native)
            self.assertEqual(tuple(actors[:3]), order.priority(SEATS,'blue',3,8,0,name))
            self.assertEqual(actors[3:], ['blue']*3)
            self.assertEqual(samples, expected)
            self.assertEqual(result['reply_order'], name)

    def test_audit_pairs_counter_with_parent_and_counts_only_first_response(self):
        trace = [(5,'blue',dict(type='proposeTrade')), (5,'red',dict(type='acceptTrade',tradeId=1)),
                 (5,'orange',dict(type='proposeTrade',counterTo=1)),
                 (5,'orange',dict(type='rejectTrade',tradeId=1)),
                 (5,'blue',dict(type='confirmTrade',tradeId=2))]
        rows = order.offers(order.events(trace))
        self.assertEqual(rows[0].replies, dict(red='accept',orange='counter'))
        self.assertEqual(rows[0].winner, 'orange')
        stats = order.measure(rows, SEATS)
        self.assertEqual(stats['extra'], 1)
        self.assertEqual(stats['executed_incomplete'], 1)
        self.assertEqual(stats['executed_2'], 1)
        self.assertEqual(stats['multiple'], 1)
        self.assertEqual(stats['not_prefix'], 1)
