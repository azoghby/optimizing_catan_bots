from unittest import TestCase,SkipTest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import json
try:
    from evaluations import v3_teacher as t
except ModuleNotFoundError as e:
    if e.name!='openhex':
        raise
    raise SkipTest('OpenHex reference engine needed') from e


class Trial(TestCase):
    def test_balanced_arms_and_resumption(self):
        with TemporaryDirectory() as d,patch.object(t,'future') as play:
            raw=dict(index=0,board={},view={'turnNumber':9,'currentPlayer':'red','turnOrder':['red','blue']},
                     hero='red',events=[],moves=t.MOVES,logit=0.,inputs=[1],prompt=10)
            play.return_value=[dict(world='shared',move=t.digest(m),won=i,winner='red' if i else 'blue',
                                    actions=2,turns=11,hero_peak_ms=0.,monitors={
                                    c:dict(calls=int(c=='blue'),partial=0,under_two=0,peak_ms=0.)
                                    for c in ('red','blue')}) for i,m in enumerate(t.MOVES)]
            args=(Path(d),(5,0,'mixed'),raw,400,8)
            labels=t.contrast(args)
            self.assertEqual(labels['results'],[[0,1]]*8)
            self.assertEqual([c.args[1][2] for c in play.call_args_list],['mixed']*2+['pressure']*2+
                             ['mixed']*2+['pressure']*2)
            self.assertEqual(t.contrast(args),labels)
            self.assertEqual(play.call_count,8)
            path=Path(d)/'5/1.json'
            row=json.loads(path.read_text())
            row['results'].reverse()
            path.write_text(json.dumps(row))
            with self.assertRaises(ValueError):
                t.contrast(args)

    def test_denies_reserved_source_without_reading_results(self):
        with TemporaryDirectory() as d,patch.object(t,'_preflight',side_effect=AssertionError):
            (Path(d)/'manifest.json').write_text('{"start":139000000}')
            with self.assertRaises(ValueError):
                t.run(Path(d),Path(d))
