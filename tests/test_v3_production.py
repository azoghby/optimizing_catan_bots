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


class MatchedTests(TestCase):
    def test_turn_six_excludes_other_seats_and_later_draws(self):
        from evaluations.v3_production import sixth
        trace = [[0, e['player'], dict(type='placeInitialSettlement', vertex=e['vertex'])]
                 for e in setup()]
        for t in range(1, 26):
            actor = ORDER[(t-1) % 4]
            trace.append([t, actor, dict(type='buyDevCard')])
            if t == 5:
                trace.append([t, actor, dict(type='buildCity', vertex=node(0, 0))])
            if t == 21:
                trace.append([t, actor, dict(type='buildSettlement', vertex=node(8, 0))])
            trace.append([t, actor, dict(type='endTurn')])
        game = dict(hero='red', seat=0, turns=26, winner='blue', trace=trace)
        self.assertEqual(sixth(BOARD, game),
                         dict(start=9, cities=5, sites=3, total=17, dev_buys=6, settlements=1,
                              upgrades=1, any_city=1, city_turn_capped7=2))
        blue = sixth(BOARD, dict(game, hero='blue', seat=1))
        self.assertEqual((blue['any_city'], blue['city_turn_capped7']), (0, 7))
        early = dict(game, turns=20, winner='orange', trace=[a for a in trace if a[0] < 20])
        self.assertIsNone(sixth(BOARD, early))

    def test_organic_pass_requires_control_agreement_before_divergence(self):
        from evaluations.v3_production import hold_split
        def game(first, second):
            trace = [[1, 'red', {'type': first}], [2, 'red', {'type': second}]]
            return dict(hero='red', trace=trace, actions_sha256='same', winner='red')
        games = dict(auctionv22=game('endTurn', 'acceptTrade'),
                     v3hold=game('endTurn', 'acceptTrade'), v3city=game('endTurn', 'rejectTrade'))
        from collections import defaultdict, Counter
        moves = defaultdict(Counter)
        self.assertEqual(hold_split(games, moves), 'after_organic_pass')
        self.assertEqual(moves['after_organic_pass'], {'acceptTrade->rejectTrade': 1})
        games['auctionv22'] = game('buyDevCard', 'acceptTrade')
        self.assertEqual(hold_split(games), 'after_forced_pass')
        games['auctionv22'] = game('buildCity', 'acceptTrade')
        self.assertEqual(hold_split(games), 'other')
        games['v3city'] = games['v3hold']
        self.assertEqual(hold_split(games), 'same')

    def test_child_or_missing_report_rejected_before_reading_pairs(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from evaluations.v3_production import matched
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, 'panel root'):
                matched(root)
            (root/'games').mkdir()
            (root/'v3city').mkdir()
            (root/'v3city'/'report.json').write_text('invalid if read')
            (root/'manifest.json').write_text(json.dumps(dict(
                policies=['auctionv22', 'v3city', 'v3hold'])))
            with self.assertRaisesRegex(ValueError, 'partial comparison'):
                matched(root)
