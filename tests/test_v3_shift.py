"""Synthetic economic-transfer checks. No live games or private observations."""
from unittest import SkipTest, TestCase

try:
    from evaluations import v3_shift as shift
    import numpy as np
except ModuleNotFoundError as exc:
    if exc.name not in ('numpy', 'openhex'):
        raise
    raise SkipTest(str(exc)) from exc


ORDER = ['red', 'blue', 'white', 'orange']
idx = shift.METRICS.index


def sample(game, distance, draws):
    turns = np.zeros((len(draws), len(shift.METRICS)))
    turns[:, idx('draw')] = draws
    return shift.Seat(game, 0, (distance,), turns)


class TestShift(TestCase):
    def test_both_counter_directions_and_free_roads(self):
        counter = dict(offering={'ore': 1}, requesting={'wood': 2})
        public = dict(turnOrder=ORDER, events=[
            dict(type='tradeExecuted', player='blue', partner='red', **counter),
            dict(type='freeRoadPlaced', player='red'),
            dict(type='tradeExecuted', player='red', partner='blue', **counter),
            dict(type='gameWon', player='red')])
        local = dict(turns=1, winner='red', trace=[
            (1, 'red', dict(type='proposeTrade', **counter)),
            (1, 'blue', dict(type='proposeTrade', counterTo=1, **counter)),
            (1, 'red', dict(type='confirmTrade', tradeId=2)),
            (1, 'red', dict(type='placeFreeRoad')),
            (1, 'red', dict(type='proposeTrade', **counter)),
            (1, 'red', dict(type='confirmTrade', tradeId=3, partner='blue'))])
        expect = [(1, 'red', 'deal', -1), (1, 'red', 'deal', 1), (1, 'red', 'end', 0)]
        self.assertEqual(list(shift.public_moves(public)), expect)
        self.assertEqual(list(shift.local_moves(local)), expect)

    def test_pre_turn_settlements_and_production(self):
        board = dict(tiles=[dict(terrain='forest', number=6, hex=dict(x=0, y=0, z=0))])
        setup = [(c, dict(x=i+3, y=0, z=1)) for i,c in enumerate(ORDER+ORDER[::-1])]
        setup[-1] = 'red', dict(x=1, y=0, z=1)
        events = [(1, 'red', 'draw', 0), (5, 'red', 'settle', 0),
                  (9, 'red', 'city', 0), (24, 'orange', 'end', 0)]
        s = shift.seats('g', board, ORDER, setup, events)['red']
        self.assertEqual((s.features[0],s.features[5]), (5,2))
        self.assertEqual(list(s.turns[:,idx('spend')]), [3,4,5,0,0,0])
        self.assertEqual(list(s.turns[:,idx('pre_settle')]), [1,1,0,0,0,0])
        self.assertEqual(list(s.turns[:,idx('new_settle')]), [0,1,0,0,0,0])
        with self.assertRaises(ValueError):
            shift.seats('g', board, ORDER, setup, [])

    def test_distinct_boards_exact_turn_and_stage(self):
        t = sample('target', 0, [1,2,1])
        source = [sample('a', 0, [0]), sample('a', 1, [0,1]), sample('b', 2, [2,3]),
                  sample('c', 3, [4,4,4])]
        source[0].turns[0,idx('pre_settle')] = 1
        r = list(shift.matches([t], source, k=2))
        self.assertEqual([x[3][idx('draw')] for x in r], [1,2])
        self.assertEqual(shift.aggregate(r)['metrics']['draw'], [1.5,1.5,0,0,0])
        r = list(shift.matches([t], source, k=2, stage=True))
        self.assertEqual(r[0][4][0], 1.5)

    def test_marker_never_sees_later_execution(self):
        s = sample('a', 0, [0]*7)
        s.turns[6, idx('deals')] = 4
        self.assertEqual(shift.marker([s])['few']['rates']['deals'], 4)
        self.assertIsNone(shift.marker([sample('a', 0, [0]*6)])['few']['rates'])
