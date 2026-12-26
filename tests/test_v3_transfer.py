from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,SkipTest
try:
    from evaluations import v3_transfer as v
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex','numpy'):
        raise
    raise SkipTest(str(exc)) from exc


def example(board,win=True):
    return dict(board=board,x=['off accept','six','True','False'],
                results=[[0,1] if win else [1,0]]*8)


class Transfer(TestCase):
    def test_forward_only_and_unexposed(self):
        with TemporaryDirectory() as path:
            out=Path(path)
            info=v.challenge([example(0)],[example(32,False),example(64)],out,32,64)
            self.assertEqual(v.read(out,'before-32.json')['boards'],1)
            self.assertEqual(v.read(out,'before-64.json')['boards'],2)
            stats=info['by_policy']
            self.assertEqual(stats['frozen']['switches'],2)
            self.assertEqual(stats['updating']['switches'],1)
            self.assertEqual(stats['updating']['opportunity_delta_pp'],-100/64)
            self.assertEqual(stats['incoming'],stats['always'])

    def test_forbid_overlap(self):
        for a,b in [(32,32),(40,32),(0,64)]:
            with self.assertRaises(ValueError):
                v.challenge([example(a)],[example(b)],None,32,32)
