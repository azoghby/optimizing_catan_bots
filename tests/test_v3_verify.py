from unittest import TestCase, SkipTest
try:
    from evaluations.v3_verify import reasons, signature
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex','numpy'):
        raise
    raise SkipTest(str(exc)) from exc


class ReviewTests(TestCase):
    def setUp(self):
        self.arms = ('champion','challenger')
        self.summary = dict(ci_pp=[.2,4], p=.01, fields=dict(a=1,b=1,c=0,d=-3),
                            seats=dict(a=1,b=-5,c=1,d=1), arms={
            arm:dict(moves=1000, latency_ms=[1,12,100,400],
                     hero=dict(requests=200,forks=200,partial_moves=0,under_two=0,early=0,fallback=0))
            for arm in self.arms})

    def test_rare_failures_and_latency(self):
        trial = self.summary['arms']['challenger']
        trial['hero']['partial_moves']=1
        self.assertEqual(reasons(self.summary,self.arms),[])
        trial['hero']['partial_moves']=2
        trial['latency_ms'][2]=126
        self.assertCountEqual(reasons(self.summary,self.arms),['partial_moves','latency'])

    def test_insufficient_evidence(self):
        self.summary.update(ci_pp=None,p=1)
        self.summary['fields']['b']=0
        self.summary['seats']['b']=-6
        self.assertEqual(len(reasons(self.summary,self.arms)),3)

    def test_changed_trace_with_same_winner(self):
        g = dict(actions_sha256='x',actions=700,winner='blue',turns=60)
        pair = dict(games=dict(arm=g))
        original = signature(pair)
        g['actions_sha256']='y'
        self.assertNotEqual(original,signature(pair))
