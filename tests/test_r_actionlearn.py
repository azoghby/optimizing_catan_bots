"""Regression checks for paired first-offer alternatives."""

from copy import deepcopy
from unittest import TestCase

import numpy as np
from catanatron.models.enums import Action, ActionRecord, ActionType as T

from evaluations.goal_ractionlearn import Candidate, FEATURES, contrast, predict, trained_candidate
from evaluations.r_actionlearn import fit, freeze, grouped, performance, split, validate_records
from tests.test_trades import set_hand
from tests.test_v2win import road_position


class FilteredAlternatives(TestCase):
    def test_current_purchase_and_features_ignore_rival_identities(self):
        game, hero, rival = road_position(extra=0, points=6)
        fourth = next(c for c in game.state.colors if c not in (hero,rival))
        set_hand(game, hero, (2,1,1,2,3))
        set_hand(game, rival, (2,0,0,0,0))
        set_hand(game, fourth, (0,2,0,0,0))
        move = Action(hero, T.OFFER_TRADE, (1,0,0,0,0, 0,0,0,0,1))
        first = contrast(game, game.playable_actions, move)
        self.assertIsNotNone(first)
        self.assertIn(first[0], game.playable_actions)
        self.assertEqual(len(first[2]), len(FEATURES))
        set_hand(game, rival, (0,2,0,0,0))
        set_hand(game, fourth, (2,0,0,0,0))
        self.assertEqual(first, contrast(game, game.playable_actions, move))
        game.state.action_records.append(ActionRecord(move, None))
        self.assertIsNone(contrast(game, game.playable_actions, move))

    def test_other_actions_do_not_enter_the_model(self):
        game, hero, _ = road_position(extra=2)
        self.assertIsNone(contrast(game, game.playable_actions, Action(hero, T.END_TURN, None)))


class TreatmentFit(TestCase):
    def test_recover_opposite_advantages(self):
        rows = []
        for i in range(80):
            sign = 1 if i%2 else -1
            x = (sign,) + (0.,)*(len(FEATURES)-1)
            rows.append((i,0.,x,np.array([.5-.3*sign,.5+.3*sign])))
        model = fit(rows,8.)
        metrics = performance(rows,model)
        self.assertEqual(metrics["switches"],40)
        self.assertAlmostEqual(metrics["chosen"],.8)
        self.assertAlmostEqual(metrics["gain"],.3)
        a,b = predict(0.,rows[0][2],model)
        self.assertGreater(a,b)
        constant = performance(rows,fit(rows,8.,constant=True))
        self.assertAlmostEqual(constant["chosen"],.5)

    def test_distinct_boards_and_no_partial_pairs(self):
        self.assertEqual([split(i) for i in (119,120,159,160)],["train","validation","validation","test"])
        one = dict(prompt=3,moves=["offer","spend"], inputs=[0.]*len(FEATURES),logit=0.,hero="blue",
                   result=[{"won":0},{"won":1}])
        with self.assertRaises(ValueError):
            grouped({(0,0):one},2)
        other = deepcopy(one)
        other["inputs"][0] = 1
        with self.assertRaises(ValueError):
            grouped({(0,0):one,(0,1):other},2)
        self.assertEqual(len(grouped({(0,0):one,(0,1):one},2)),1)

    def test_missing_pair_and_inconsistent_results_are_rejected(self):
        records = {(i,-1):dict(index=i,world=-1,prompt=12 if i == 17 else None) for i in range(200)}
        with self.assertRaises(ValueError):
            validate_records(records,1)
        records[17,0] = dict(index=17,world=0,prompt=12,seed=91001700,turn=20,
                             field="Normal",hero="orange",inputs=[0.]*len(FEATURES),logit=0.,
                             moves=[dict(type="proposeTrade"),dict(type="buildRoad")],
                             result=[dict(won=0,winner="white",turns=62,actions=300),
                                     dict(won=1,winner="orange",turns=81,actions=400)])
        validate_records(records,1)
        records[17,0]["result"][1]["winner"] = "red"
        with self.assertRaises(ValueError):
            validate_records(records,1)

    def test_digest_and_inference_exclude_unselected_rows(self):
        records = {(0,0):dict(label=1),(160,0):dict(label=0)}
        ref = dict(weights=[.1,1.,.5] + [0.] * len(FEATURES))
        model = freeze(ref, records, 1, {0})
        trained = trained_candidate(model)
        self.assertIsNone(Candidate.model)
        records[160,0]["label"] = 1
        self.assertEqual(model,freeze(ref, records, 1, {0}))
        records[0,0]["label"] = 0
        self.assertNotEqual(model,freeze(ref, records, 1, {0}))
        model["weights"][0] = float("nan")
        self.assertEqual(trained.model["weights"][0],.1)
        with self.assertRaises(ValueError):
            trained_candidate(model)
        for extra in (dict(minimum=.1),dict(features=FEATURES[::-1]),dict(schema="obsolete")):
            with self.assertRaises(ValueError):
                trained_candidate(dict(model,weights=list(trained.model["weights"]),**extra))

    def test_extra_worlds_only_change_held_out_labels(self):
        row = dict(prompt=3,moves=["offer","spend"],inputs=[0.]*len(FEATURES),logit=0.,hero="blue")
        records = {(i,j):dict(row,result=[dict(won=0),dict(won=int(j >= 2))])
                   for i in (0,120,160) for j in range(4)}
        scores = grouped(records,2,4)
        self.assertEqual([r[3][1] for r in scores],[0.,0.,.5])
        del records[160,3]
        with self.assertRaises(ValueError):
            grouped(records,2,4)

    def test_paired_changes_are_attributed_only_after_selection(self):
        from evaluations.r_actionlearn import arm_counts
        records = {(160,j):dict(result=[dict(won=0),dict(won=1)],field=field,
                                moves=[dict(type="proposeTrade"),dict(type="buildRoad")])
                   for j,field in enumerate(("Normal","Mixed"))}
        test = [(160,0.,[0.]*len(FEATURES),[0.,1.])]
        model = dict(weights=[0.]*(3+len(FEATURES)))
        counts = arm_counts(records,test,2,model)
        self.assertEqual(counts["all"]["spend_gains"],2)
        self.assertEqual(counts["all"]["selected_gains"],0)
        model["weights"][2] = 1.
        counts = arm_counts(records,test,2,model)
        self.assertEqual(counts["all"]["selected_gains"],2)
        self.assertEqual(counts["Mixed"]["selected_gains"],1)
        self.assertEqual(counts["buildRoad"]["selected"],2)
