from collections import Counter
from unittest import TestCase, SkipTest
try:
    from evaluations import v3_panel as panel
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex','numpy'):
        raise
    raise SkipTest(str(exc)) from exc


class ComparisonTests(TestCase):
    def test_balanced_shared_control(self):
        names = list('abcdefgh')
        keys = panel.grid(131003000,128)
        counts = Counter((k[1:],name,i) for k,order in panel.assignments(keys,names)
                         for i,name in enumerate(order))
        self.assertEqual(len(counts),16*8*8)
        self.assertEqual(set(counts.values()),{1})

    def test_change_detection(self):
        names=['control','challenger']
        games={name:dict(hero='blue',winner='red',actions_sha256='digest',
                         trace=[[1,'red',{'type':'rollDice'}]]) for name in names}
        pair=dict(games=games)
        self.assertIsNone(panel.first_difference(pair,names))
        games['challenger']['winner']='blue'
        with self.assertRaises(ValueError):
            panel.first_difference(pair,names)
        games['control']['trace'][0][-1]={'type':'playKnight'}
        self.assertEqual(panel.first_difference(pair,names)['step'],0)
        games['control']['trace'][0][1]='orange'
        with self.assertRaises(ValueError):
            panel.first_difference(pair,names)

    def test_excludes_holdout(self):
        with self.assertRaises(ValueError):
            panel.run(None,139000000,64,['v3market'],1)
