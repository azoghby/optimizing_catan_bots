import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,SkipTest
try:
    from evaluations import v3_context as ctx
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex','numpy'):
        raise
    raise SkipTest(str(exc)) from exc


class ContextTests(TestCase):
    def setUp(self):
        self.names = [ctx.CONTROL,'trial']
        self.rows = [dict(board=str(i),x=[1,i%2,0.,0.,0.],
                          wins={ctx.CONTROL:0,'trial':1}) for i in range(128)]

    def test_later_targets_never_change_earlier_picks(self):
        with TemporaryDirectory() as d1, TemporaryDirectory() as d2:
            a,b=Path(d1),Path(d2)
            first=ctx.walk(self.rows,self.names,a)
            self.assertEqual(first['wins']['selected'],96)
            self.assertEqual(first,ctx.walk(self.rows,self.names,a))
            for row in self.rows[32:]:
                row['wins']={ctx.CONTROL:1,'trial':0}
            ctx.walk(self.rows,self.names,b)
            self.assertEqual((a/'context-32.json').read_bytes(),(b/'context-32.json').read_bytes())
            self.assertNotEqual((a/'context-64.json').read_bytes(),(b/'context-64.json').read_bytes())
            picks=json.loads((b/'predictions.json').read_text())
            self.assertEqual({r['pick'] for r in picks[:32]},{'trial'})
            with self.assertRaises(ValueError):
                ctx.walk(self.rows,self.names,a)

    def test_invalid_training_rows(self):
        for kw in [dict(board='0'),dict(x=[1,0,float('nan'),0,1]),dict(wins={'trial':1}),
                   dict(wins={'trial':2,ctx.CONTROL:0})]:
            with self.assertRaises(ValueError):
                ctx.fit([self.rows[0],dict(self.rows[1],**kw)],self.names)

    def test_no_signal_keeps_incumbent(self):
        for row in self.rows:
            row['wins']['trial']=0
        model=ctx.fit(self.rows,self.names)
        self.assertEqual(ctx.choose(model,self.rows[0]['x']),ctx.CONTROL)

    def test_reject_partial_and_reserved_comparisons(self):
        with TemporaryDirectory() as d:
            folder=Path(d)
            for i in (131000000,139000000):
                (folder/'manifest.json').write_text(json.dumps(dict(policies=self.names,start=i,count=128)))
                with self.assertRaises(ValueError):
                    ctx.collect(folder)
