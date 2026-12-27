from unittest import TestCase

from evaluations.v3_production import OFFSETS, snapshots

ORDER = ('red', 'blue', 'white', 'orange')


def coord(x, y=0, z=0):
    return dict(x=x, y=y, z=z)


def node(x, i):
    a, b, c = list(OFFSETS.values())[i]
    return coord(x+a, b, c)


BOARD = dict(tiles=[dict(hex=coord(x), terrain='forest', number=n)
                    for x, n in [(0, 6), (4, 9), (8, 4)]], robber=coord(-10))


def setup():
    return [dict(type='setupSettlementPlaced', player=c, vertex=node(x, i))
            for x in (0, 4) for i, c in enumerate(ORDER)]


def turns():
    for i in range(21):
        c = ORDER[i % 4]
        if i == 2:
            yield dict(type='knightPlayed', player=c, location=coord(0))
        yield dict(type='diceRolled', player=c, die1=3, die2=3)
        if i < 2:
            yield dict(type='resourcesProduced', production={'red': {'wood': 1+i}})
        if i == 0:
            yield dict(type='cityBuilt', player='red', vertex=node(0, 0))
        if i == 4:
            yield dict(type='settlementBuilt', player='red', vertex=node(8, 0))
        yield dict(type='turnEnded', player=c)


class ProductionTests(TestCase):
    def test_setup_growth_exposure_and_survival(self):
        data = {(c, t): row for c, t, row in snapshots(BOARD, ORDER, setup()+list(turns()))}
        self.assertEqual(len(data), 5)
        self.assertEqual(data['red', 0], dict(start=9, total=9))
        row = data['red', 6]
        self.assertEqual((row['start'], row['cities'], row['sites'], row['total']), (9, 5, 3, 17))
        self.assertAlmostEqual(row['expected'], (9+4*14+16*17)/(36*21))
        self.assertAlmostEqual(row['blocked'], 38/21)
        self.assertEqual(row['short'], 0)
        self.assertAlmostEqual(row['paid'], 3/21)
        self.assertAlmostEqual(row['expected'] + row['dice'] - row['blocked'], row['paid'])

    def test_terminal_turn_and_no_synthetic_payouts(self):
        actions = [e for e in turns() if e['type'] in ('cityBuilt', 'turnEnded', 'settlementBuilt')]
        actions[-1]['type'] = 'gameWon'
        data = list(snapshots(dict(tiles=BOARD['tiles']), ORDER, setup()+actions, payouts=False))
        self.assertEqual(data[-1], ('red', 6, dict(start=9, cities=5, sites=3, total=17)))

    def test_short_payment_is_separate_from_blocked_production(self):
        events = list(turns())
        events.remove(next(e for e in events if e['type'] == 'resourcesProduced'))
        row = list(snapshots(BOARD, ORDER, setup()+events))[-1][2]
        self.assertAlmostEqual(row['short'], 1/21)
        self.assertAlmostEqual(row['blocked'], 38/21)
        self.assertAlmostEqual(row['paid'], 2/21)

    def test_duplicate_or_foreign_upgrades_are_rejected(self):
        build = dict(type='cityBuilt', player='red', vertex=node(0, 0))
        for extra in ([build, build], [dict(build, player='blue')]):
            with self.assertRaises(ValueError):
                list(snapshots(BOARD, ORDER, setup()+extra))
