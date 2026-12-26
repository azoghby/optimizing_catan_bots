"""Synthetic positions only. No continuations or ranked play."""
from fractions import Fraction
from time import monotonic
from unittest import TestCase
from unittest.mock import patch

from catanatron.models.enums import Action, ActionRecord, ActionType as T
from catanatron.state_functions import player_key

from evaluations import goal_v3points as p
from evaluations import v3_plan_forks as pf
from evaluations.v3_memory import support
from tests.test_trades import opening, set_hand, set_public_points


class PointsTests(TestCase):
    def setUp(self):
        self.game = opening()
        self.state = self.game.state
        self.hero, self.rival = self.state.colors[:2]
        set_hand(self.game,self.hero,(0,0,1,2,2))
        self.actions = self.game.playable_actions
        self.draw = next(a for a in self.actions if a.action_type==p.DRAW)
        self.end = next(a for a in self.actions if a.action_type==p.END)

    def set_count(self, who, key, value):
        self.state.player_state[player_key(self.state,who)+'_'+key] = value

    def evaluate(self, move, memory=None):
        return p.evaluate(self.game,self.hero,self.actions,move,memory,deadline=monotonic()+3)

    def test_reproduces_forecast_with_single_value_per_build(self):
        state = self.state
        result = self.evaluate(self.draw)
        costs = {cost:1 for cost in pf._quality(state,self.hero)}
        hand = tuple(p.sf.get_player_freqdeck(state,self.hero))
        bank = tuple(state.resource_freqdeck)
        for chance in (result.save,result.draw):
            estimated = pf._forecast(p.production(state.board,self.hero),hand,bank,state.discard_limit,
                                     p.rates(state.board,self.hero),costs)[2]
            self.assertAlmostEqual(float(chance),estimated)
            hand = tuple(n-c for n,c in zip(hand,p.DEVELOPMENT))
            bank = tuple(n+c for n,c in zip(bank,p.DEVELOPMENT))
        self.assertEqual(result.move,self.evaluate(self.end).move)

    def test_overlap_and_partial_work(self):
        states = {((1,)*5,(10,)*5):p.ROLLS//2}
        with patch.object(p,'outcomes',return_value=states), patch.object(p,'funded',return_value=True):
            self.assertEqual(p.union(None,None,None,None,None,['a','b'],monotonic()+3), Fraction(1,2))
            self.assertIsNone(p.union(None,None,None,None,None,['a','b'],0))
        with patch.object(p,'outcomes',return_value=None):
            self.assertIsNone(p.union(None,None,None,None,None,['a'],monotonic()+3))

    def test_tied_rival_only_public_card_count_matters(self):
        self.set_count(self.hero,'PLAYED_KNIGHT',2)
        self.set_count(self.rival,'PLAYED_KNIGHT',2)
        self.set_count(self.rival,'MONOPOLY_IN_HAND',1)
        self.set_count(self.rival,'KNIGHT_IN_HAND',1)
        value = p.card_value(self.state,self.hero)
        self.assertEqual(value,(Fraction(5,21),Fraction(20,21)*Fraction(55,190)))
        self.set_count(self.rival,'MONOPOLY_IN_HAND',0)
        self.set_count(self.rival,'KNIGHT_IN_HAND',0)
        self.set_count(self.rival,'VICTORY_POINT_IN_HAND',2)
        self.state.development_listdeck.reverse()
        self.assertEqual(p.card_value(self.state,self.hero),value)
        self.set_count(self.rival,'PLAYED_KNIGHT',3)
        self.assertEqual(p.card_value(self.state,self.hero)[1],0)

    def test_no_double_count_of_army_or_held_knight(self):
        self.assertEqual(p.card_value(self.state,self.hero),(Fraction(1,5),0))
        self.set_count(self.hero,'PLAYED_KNIGHT',2)
        self.assertEqual(p.card_value(self.state,self.hero)[1],Fraction(24,23))
        self.set_count(self.hero,'KNIGHT_IN_HAND',1)
        self.assertEqual(p.card_value(self.state,self.hero)[1],0)
        self.set_count(self.hero,'KNIGHT_IN_HAND',0)
        self.set_count(self.hero,'PLAYED_KNIGHT',3)
        self.set_count(self.hero,'HAS_ARMY',True)
        self.assertEqual(p.card_value(self.state,self.hero)[1],0)

    def test_ties_keep_either_incumbent(self):
        # 36**4 equally likely outcomes, use an exactly representable half.
        for move,alt in [(self.draw,self.end),(self.end,self.draw)]:
            x = [0]*len(p.KEYS)
            x[p.KEYS.index('save_city')] = .5
            with patch.object(p,'fork',return_value=(alt,x)), \
                    patch.object(p,'card_value',return_value=(Fraction(1,2),0)):
                self.assertEqual(self.evaluate(move).move,move)

    def test_no_second_hold_or_proof_override(self):
        set_public_points(self.game,self.hero,6)
        with patch.object(pf,'finish',return_value=self.draw):
            self.assertIsNone(self.evaluate(self.draw))
        name = self.hero.name.lower()
        self.state.action_records.extend([ActionRecord(self.end,None),
            ActionRecord(Action(self.hero,T.ROLL,None),(2,3))])
        events = [dict(type='setupSettlementPlaced',player=name)]*2 + [
            dict(type='diceRolled',player=name),
            dict(type='setupResourcesGranted',player=name,resources=dict(sheep=1,wheat=2,ore=2)),
            dict(type='turnEnded',player=name),dict(type='diceRolled',player=name)]
        self.assertIsNone(self.evaluate(self.draw,events))

    def test_cached_support_and_timeout_retains_incumbent(self):
        self.assertTrue(support(p.Candidate))
        with patch.object(p.Champion,'decide',return_value=self.draw), patch.object(p,'BUDGET',0):
            self.assertEqual(p.Candidate(self.hero).decide(self.game,self.actions),self.draw)

    def test_deadline_reaches_both_production_forecasts(self):
        with patch.object(pf,'_forecast',wraps=pf._forecast) as forecast:
            self.assertIsNotNone(self.evaluate(self.draw))
        self.assertEqual(forecast.call_count,2)
        one,two = forecast.call_args_list
        self.assertEqual(one.kwargs['deadline'],two.kwargs['deadline'])
        self.assertIsNotNone(one.kwargs['deadline'])


class ScoringTests(TestCase):
    def test_incomplete_archive_rejected_before_outcomes(self):
        from tempfile import TemporaryDirectory
        from evaluations.v3_points_audit import score
        with TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError,'completed teacher'):
                score(folder)

    def test_complete_synthetic_teacher_and_misbound_trials(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from evaluations import v3_points_audit as audit
        start = audit.START

        with TemporaryDirectory() as tmp, patch.object(audit,'N',16):
            folder = Path(tmp)
            def save(name,obj):
                path = folder/name
                path.parent.mkdir(exist_ok=True,parents=True)
                path.write_text(json.dumps(obj))
                return path
            save('manifest.json',dict(source=dict(start=start,count=16,fields=list(audit.FIELDS),
                 policies=['auctionv22','fake'],cached=True),keys=list(p.KEYS),limit=None,worlds=8,
                 base=audit.PANELS[start][1]))
            choices,labels,skipped = [],[],[]
            for n in range(16):
                seed = start+n
                if n not in (0,1,4,8,12):
                    skipped.append(seed)
                    continue
                old = int(n==4)
                new = int(n in (0,1))
                root = dict(hero='red',view=dict(turnOrder=['red','white','blue','orange']),
                            moves=list(audit.MOVES),inputs=[1-old],index=n)
                checksum = audit.digest(dict(root=root))
                save(f'roots/{seed}.json',dict(root=root,checksum=checksum))
                ref = audit.digest(root)
                choices.append(dict(board=seed,root=ref,incumbent=old,points=new))
                row = dict(board=seed,root=ref,x=root['inputs'],results=[])
                for i in range(8):
                    native = i%4<2
                    field = audit.FIELDS[n//4] if native else 'pressure'
                    arm = [0,1] if native or n==0 else [1,0]
                    row['results'].append(arm)
                    data = [dict(world='sample',move=audit.digest(move),won=y,winner='red' if y else 'blue')
                            for y,move in zip(arm,audit.MOVES)]
                    save(f'{seed}/{i}.json',dict(seed=audit.PANELS[start][1]+n*100+i,
                         source=ref,field=field,board=seed,world=i,results=data))
                labels.append(row)
            save('labels.json',labels)
            save('roots.json',{str(r['board']):r['root'] for r in labels})
            save('report.json',audit.estimate(labels))
            fixed = dict(decisions=choices,skipped=skipped)
            dest = save('fixed.json',fixed)
            with patch.object(audit,'DEST',dest),patch.object(audit,'FIXED',audit.digest(fixed)):
                stats = audit.score(folder)['groups']
                self.assertEqual(stats['all']['switches'],3)
                self.assertEqual(stats['all']['pairs'],40)
                self.assertEqual(stats['all']['boards'],5)
                self.assertEqual(stats['all']['all_board_pp'],6.25)
                self.assertEqual(stats['normal']['wins'],[0,8])
                self.assertEqual(stats['mixed']['wins'],[4,0])
                self.assertEqual(stats['pressure']['delta_pp'],20)
                self.assertEqual(stats['native']['delta_pp'],20)
                # Worlds repeated within one board must never become extra clusters.
                self.assertEqual(stats['all']['interval_pp'],audit.estimate([
                    dict(board=j,results=[[0,1],[0,1]] if j==0 else [[1,0],[0,1]])
                    for j in range(5)])['interval_pp'])
                trial = json.loads((folder/f'{start}/0.json').read_text())
                save(f'{start}/0.json',dict(trial,field='mixed'))
                with self.assertRaisesRegex(ValueError,'wrong-field'):
                    audit.score(folder)
                trial['results'][0]['world'] = 'other'
                save(f'{start}/0.json',trial)
                with self.assertRaisesRegex(ValueError,'Unpaired'):
                    audit.score(folder)
                save('fixed.json',dict(fixed,skipped=[]))
                with self.assertRaisesRegex(ValueError,'freeze'):
                    audit.score(folder)

    def test_ineligible_or_missing_board_cannot_be_ignored(self):
        from evaluations import v3_points_audit as audit
        with self.assertRaisesRegex(ValueError,'boards'):
            audit.paired(dict(decisions=[],skipped=[]),[])
