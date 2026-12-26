"""Only synthetic archives, never a live benchmark."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import SkipTest, TestCase
from unittest.mock import patch

try:
    import numpy as np
    from evaluations import v3_pressure_eval as pe
except ModuleNotFoundError as exc:
    if exc.name not in ('numpy','openhex'):
        raise
    raise SkipTest(str(exc)) from exc


def seat(seed, turns, draws=0, index=0, pre=1):
    array = np.zeros((turns,len(pe.shift.METRICS)))
    array[:,pe.shift.METRICS.index('draw')] = draws
    array[:,pe.shift.METRICS.index('pre_settle')] = pre
    return pe.shift.Seat(str(seed),index,(0,),array)


class TestPressureReport(TestCase):
    def test_unfinished_or_quarantined(self):
        with TemporaryDirectory() as path:
            with self.assertRaisesRegex(ValueError,'no completed report'):
                pe.controls(path)
            (Path(path)/'SOURCE_DRIFT').touch()
            with self.assertRaisesRegex(ValueError,'Quarantined'):
                pe.controls(path)

    def test_rejects_wrong_control_and_native_field(self):
        for fields,control in [(['pressure'],'v3trade'),(['normal'],'auctionv22')]:
            cfg = dict(fields=fields,policies=[control,'challenger'])
            with patch.object(pe.shift,'read',return_value=(cfg,{},[])):
                with self.assertRaisesRegex(ValueError,'control'):
                    pe.controls('in-memory-fixture')

    def test_requires_both_arms_to_pass_validation(self):
        cfg = dict(fields=['pressure'],policies=['auctionv22','challenger'])
        rows = [dict(games=dict(auctionv22={},challenger={}))]
        with patch.object(pe.shift,'read',return_value=(cfg,{},rows)), \
                patch.object(pe,'validate_trace',side_effect=[None,ValueError('Corrupt challenger')]):
            with self.assertRaisesRegex(ValueError,'Corrupt challenger'):
                pe.controls('in-memory-fixture')

    def test_phase_common_support_two_seats_same_game(self):
        targets = [seat('public',20,1),seat('public',10,0,index=2)]
        pools = dict(native=[seat(i,18,2) for i in range(8)],
                     pressure=[seat(i+20,8,1) for i in range(8)])
        out = pe.compare(targets,pools)
        self.assertEqual(out['all']['eligible'],28)
        self.assertEqual(out['all']['turns'],16)
        self.assertEqual(out['all']['seats'],2)
        self.assertEqual(out['all']['games'],1)
        self.assertEqual(out['all']['absolute_error_change']['draw'],-1)
        self.assertEqual(out['middle']['turns'],4)
        self.assertEqual(out['late']['turns'],0)
        self.assertNotIn('rates',out['late'])
        self.assertEqual(out['all']['rates']['native']['metrics']['draw'][:2],[.5,2])

    def test_stage_and_distinct_games(self):
        target = seat('public',6)
        pressure = [seat(i,6) for i in range(7)]+[seat(7,6,pre=0)]
        pools = dict(native=pressure,pressure=pressure)
        self.assertEqual(pe.compare([target],pools)['all']['turns'],6)
        self.assertEqual(pe.compare([target],pools,True)['all']['turns'],0)
        pressure[-1] = seat(0,6,index=2)
        self.assertEqual(pe.compare([target],pools)['all']['turns'],0)
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            pe.indexed([target,target],[seat(i,6) for i in range(8)])

    def test_overlap_is_blocked_before_analysis(self):
        s = seat(0,6)
        with patch.object(pe,'controls',return_value=({},[s])), \
                patch.object(pe.shift,'collect',return_value={'opponents/all':[s]}):
            with self.assertRaisesRegex(ValueError,'Overlapping'):
                pe.analyze('in-memory-fixture')
