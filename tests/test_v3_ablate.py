"""Synthetic labels and predeclared policy rules only."""
from types import SimpleNamespace
from unittest import TestCase, SkipTest
from unittest.mock import patch

try:
    from evaluations import v3_ablate as audit
except ModuleNotFoundError as exc:
    if exc.name not in ('openhex', 'numpy'):
        raise
    raise SkipTest(str(exc)) from exc


def row(delta, restore=True, premium=True):
    result = [[int(delta>0),int(delta<0)]]*abs(delta) + [[0,0]]*(8-abs(delta))
    choices = dict(auctionv22=0,v3trade=1,v3accept=1,v3access=int(not restore))
    return dict(choices=choices, results=result, premium=premium, channel='accept')


class Ablation(TestCase):
    def test_root_weights_unchanged_denominator_and_concentration(self):
        rows = [row(4),row(-2),row(2),row(8,False),row(0,premium=False)]
        r = audit.report(rows)
        a = r['all']['v3access']
        self.assertEqual((a['positive'],a['negative'],a['tied'],a['restored']), (2,1,2,4))
        self.assertEqual((a['gross_wins'],a['gross_losses']), (6,2))
        self.assertEqual((a['share_top1'],a['share_top3']), (2/3,1))
        self.assertEqual(a['vs_trade_pp'],10.)
        self.assertEqual(a['loo_pp'],[0.,18.75])
        self.assertEqual(r['premium']['v3access']['vs_trade_pp'],12.5)
        self.assertIsNone(r['other']['v3access']['loo_pp'])
        self.assertIsNone(r['all']['v3trade']['share_top1'])

    def test_refuses_unpaired_and_nonbinary_labels(self):
        for results in ([[1,0]]*7, [[2,0]]*8):
            with self.assertRaises(ValueError):
                audit.effect([dict(row(0),results=results)],'v3access')

    def test_choice_never_receives_board_index_or_outcomes(self):
        root = SimpleNamespace(board={},hero='blue',events=[],moves=({'type':'acceptTrade','tradeId':1},
                               {'type':'rejectTrade','tradeId':1}),view={'trades':[{
                               'tradeId':1,'proposer':'red','offering':{'wood':2},'requesting':{'wheat':1}}]})
        with patch.object(audit,'_choose',side_effect=[root.moves[1],root.moves[0]]) as choose:
            saved = audit.decide(root)
            self.assertTrue(saved['premium'])
            self.assertEqual(saved['choices']['v3access'],0)
            for call in choose.call_args_list:
                self.assertEqual(call.args[1:], (True,root.board,root.view,root.hero,root.events))
        with patch.object(audit,'_choose',return_value={'type':'buildCity'}):
            with self.assertRaisesRegex(ValueError,'No cached'):
                audit.decide(root)

    def test_mismatched_world_invalidates_pair_before_label_use(self):
        root = {'hero':'blue'}
        pair = dict(root=audit.digest(root),seed=9,world=1,results=[{},{}])
        with patch.object(audit,'read',side_effect=[root,pair]):
            with self.assertRaisesRegex(ValueError,'Unmatched'):
                audit.labels(audit.CACHE,root,9)

    def test_ordered_requires_matching_world_and_action_bindings(self):
        root=dict(hero='blue',turn=6)
        outcome=dict(winner='red',won=0,turns=7,actions=2,world='same')
        for arm in [dict(outcome,move='a'),dict(outcome,move='b',world='other')]:
            pair=dict(root=audit.digest(root),seed=9,world=0,results=[dict(outcome,move='a'),arm])
            with patch.object(audit,'read',side_effect=[root,pair]):
                with self.assertRaisesRegex(ValueError,'Unmatched'):
                    audit.labels(audit.CACHE,root,9,['a','b'])
