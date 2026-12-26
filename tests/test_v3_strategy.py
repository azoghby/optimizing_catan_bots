from unittest import TestCase,SkipTest
from tempfile import TemporaryDirectory
from pathlib import Path
try:
    from evaluations import v3_strategy as s
except ModuleNotFoundError as exc:
    if exc.name!='openhex':
        raise
    raise SkipTest(str(exc)) from exc


def example(board,inc=1,gain=True):
    return dict(board=board,x=[inc,3,3,5,20,2,.2,19,8,5,.4,.2,.2,0,4,1,.1,0],
                results=[[0,1] if gain else [1,0]]*8)


class Strategies(TestCase):
    def test_choice_orientation(self):
        for incumbent in (0,1):
            draw=example(0,incumbent)
            model=s.fit([draw])
            for prediction,action in ((.1,1),(-.1,0),(.01,1-incumbent)):
                model['weights']=[prediction]+[0.]*(len(s.COLUMNS)-1)
                self.assertEqual(s.choose(draw['x'],model),action)

    def test_frozen_block_and_population_split(self):
        with TemporaryDirectory() as d:
            rows=[example(0),example(33,gain=False),example(34),example(65)]
            report=s.challenge(rows,0,96,Path(d),{0:True,33:False,34:True,65:True})
            self.assertEqual(report['guarded']['switches'],2)
            self.assertEqual(report['guarded']['wins'],[8,24])
            self.assertEqual(report['learned']['switches'],3)
            self.assertEqual(report['save']['native']['pairs'],12)
            self.assertEqual(report['save']['pressure']['wins'],[4,8])
            self.assertEqual(report['buy']['switches'],0)
            with self.assertRaises(ValueError):
                s.challenge(rows+rows,0,96,Path(d))
