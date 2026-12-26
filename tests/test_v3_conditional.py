import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, SkipTest
try:
    from evaluations import v3_conditional as v
except ModuleNotFoundError as exc:
    if exc.name not in ('numpy','openhex'):
        raise
    raise SkipTest(str(exc)) from exc


def example(board, gain=True):
    return dict(board=board,x=['off accept','six','True','False'],results=[[0,1] if gain else [1,0]]*8)


class Conditional(TestCase):
    def test_equal_weight_per_board(self):
        m=v.fit([example(0),example(1,False)])
        self.assertEqual(v.score(m,['x']*4),0.)
        self.assertEqual(v.score(m,example(0)['x']),0.)
        self.assertAlmostEqual(v.fit([example(0)])['global_mean'],1/17)
        with self.assertRaises(ValueError):
            v.fit([example(0),example(0)])

    def test_first_forecast_ignores_heldout_labels(self):
        def play(gain):
            with TemporaryDirectory() as d:
                out=Path(d)
                report=v.cycle([example(1),example(32,gain),example(64)],0,96,out)
                return report,json.loads((out/'predictions.json').read_text())
        a,x=play(True)
        b,y=play(False)
        self.assertEqual(x[0],y[0])
        self.assertNotEqual(x[1],y[1])
        self.assertEqual(a['learned']['all_board_delta_pp'],100*2/64)
        self.assertEqual(b['switches'],1)

    def test_reject_partial_and_out_of_range(self):
        with TemporaryDirectory() as d:
            for rows in [[example(64)],[dict(example(1),results=[[0,1]])]]:
                with self.assertRaises(ValueError):
                    v.cycle(rows,0,64,Path(d))
