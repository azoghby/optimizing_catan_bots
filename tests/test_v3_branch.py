from unittest import TestCase,SkipTest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
import json
try:
    from evaluations import v3_branch as v
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex','numpy'):
        raise
    raise SkipTest(str(exc)) from exc


class Branch(TestCase):
    def test_intervals_cluster_all_futures(self):
        rows=[dict(board=1,results=[[1,0]]*8),dict(board=2,results=[[0,1]]*8)]
        r=v.estimate(rows)
        self.assertEqual((r['ties'],r['gained'],r['lost'],r['pairs']),(0,8,8,16))
        self.assertEqual(r['interval_pp'],[-100.,100.])
        with self.assertRaises(ValueError):
            v.estimate(rows+rows)
        with self.assertRaises(ValueError):
            v.estimate([dict(board=0,results=[[0,0],[1,2]])])

    def test_no_effect(self):
        r=v.estimate([dict(board=1,results=[[1,1],[0,0]])])
        self.assertIsNone(r['interval_pp'])
        self.assertEqual(r['ties'],2)

    @patch.object(v,'load')
    @patch.object(v,'future')
    def test_resume_validates_labels(self,play,load):
        d=SimpleNamespace(index=4,prompt=99,events=[],hero='red',board={},
                          view=dict(turnNumber=60,turnOrder=['red','orange','blue','white']),
                          moves=(dict(type='acceptTrade'),dict(type='rejectTrade')))
        load.return_value._pairs={4:dict(key=[4,0,'normal'])}
        load.return_value.decision.return_value=d
        play.return_value=[dict(won=0,winner='blue',actions=2,turns=61),
                           dict(won=1,winner='red',actions=2,turns=62)]
        for a,move in zip(play.return_value,d.moves):
            a.update(world='demo',move=v.digest(move),search={},hero_peak_ms=1.,
                     monitors={c:dict(calls=int(c=='red'),peak_ms=1.,partial=0,under_two=0)
                               for c in d.view['turnOrder']})
        with TemporaryDirectory() as directory:
            args=(None,Path(directory),4,99,2,130200000)
            v.collect(args)
            path=Path(directory)/'4/0.json'
            path.unlink()
            v.collect(args)
            self.assertEqual(play.call_count,3)
            trial=json.loads(path.read_text())
            trial['results'].reverse()
            path.write_text(json.dumps(trial))
            with self.assertRaisesRegex(ValueError,'Wrong move'):
                v.collect(args)
            trial['results'].reverse()
            trial['results'][0]['won']=1
            path.write_text(json.dumps(trial))
            with self.assertRaises(ValueError):
                v.collect(args)

    def test_reserve_admission_precedes_archive(self):
        with TemporaryDirectory() as tmp,patch.object(v,'Archive',side_effect=AssertionError):
            p=Path(tmp)
            for start in [131999999,132000000,139000000]:
                (p/'manifest.json').write_text(json.dumps(dict(start=start,count=16)))
                with self.assertRaisesRegex(ValueError,'development grid'):
                    v.load(p)
