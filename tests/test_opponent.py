import json
from pathlib import Path
import unittest
from types import SimpleNamespace

from catanatron.models.enums import Action, ActionType as T
from catanatron.serialization import state_to_json
from bots.opponent import History, features, forecast, history_before_offer
from bots.v20_public import design
from evaluations.opponent_forecasts import examples
from evaluations.opponent_policy import inspect_offer
from .test_trades import opening, set_hand


class OpponentTests(unittest.TestCase):
    terms = (1,0,0,0,0, 0,0,0,0,1)

    def test_style_can_switch_and_one_trade_turn_counts_once(self):
        h = History()
        self.assertEqual(h.style, 'uncertain')
        for _ in range(2):
            h.observe("BUILD_ROAD")
        self.assertEqual(h.style, "road")
        h.observe("BUY_DEVELOPMENT_CARD")
        self.assertEqual(h.style, "hybrid")
        for _ in range(2):
            h.observe("CONFIRM_TRADE", self.terms)
            h.observe("BUILD_CITY")
        h.observe("END_TURN")
        self.assertEqual((h.trade_turns, h.converted), (1, 1))
        for _ in range(4):
            h.observe("BUY_DEVELOPMENT_CARD")
            h.observe("END_TURN")
        self.assertEqual(h.style, "development")
        h.observe("CONFIRM_TRADE", self.terms)
        h.observe("BUILD_SETTLEMENT")
        h.observe("END_TURN")
        self.assertEqual((h.trade_turns, h.converted), (2, 1))

    def test_current_bid_and_setup_excluded_from_profile(self):
        color = opening().state.current_color()
        def event(kind, value=None):
            return SimpleNamespace(action=Action(color, kind, value))
        records = [event(T.BUILD_ROAD), event(T.ROLL), event(T.OFFER_TRADE, self.terms),
                   event(T.CANCEL_TRADE), event(T.OFFER_TRADE, self.terms)]
        h = history_before_offer(records, color)
        self.assertEqual(h.builds, [0.] * 4)
        self.assertEqual(h.demand, [0.,0.,0.,0.,1.])

    def test_future_outcomes_only_change_labels_and_two_turn_cutoff(self):
        rows = [[0.] * 34 for _ in range(4)]
        rows[0][0] = 6
        def sample(turns, kind):
            events = [(0,"ROLL",None,6,rows), (0,"OFFER_TRADE",self.terms,6,rows),
                      (0,"CONFIRM_TRADE",self.terms,6,None), (0,kind,None,7,None)]
            events += [(i%4,"END_TURN",None,7,None) for i in range(turns)]
            return list(examples(dict(events=events, winner=0)))
        before = sample(7, "BUILD_CITY")
        later = sample(8, "BUILD_ROAD")
        self.assertEqual(before[0][2], 1)
        self.assertEqual(later[0][2], 0)
        self.assertEqual([x[1] for x in before], [x[1] for x in later])
        self.assertNotEqual(before[4][2], later[4][2])
        self.assertEqual([x[0] for x in before[4:]], ["intent","closed","score"])

    def test_trial_matches_independent_run_on_trade_divergence(self):
        from evaluations.opponent_policy import Candidate, initialize, pair
        from evaluations.opponent_trial import trial
        from unittest.mock import patch
        models = Path(__file__).resolve().parents[1] / "evaluations" / "opponent_models.json"
        with patch.multiple(Candidate, models=None, trade=True, robber=False):
            initialize(models, "trade")
            for seed in (58100022, 58300000):
                result, trace = trial(seed)
                old, new = pair(seed)
                self.assertEqual((result["baseline"], result["candidate"]), (old["wins"], new["wins"]))
                self.assertEqual(bool(result["change"]), seed == 58100022)
                self.assertEqual(trace["seed"], seed)
                for _, kind, terms, _, snapshot in trace["events"]:
                    if kind not in ("OFFER_TRADE", "CONFIRM_TRADE"):
                        self.assertIsNone(terms)
                    if snapshot:
                        self.assertEqual(len(snapshot), 4)

    def test_trial_audit_rejects_incomplete_results(self):
        from tempfile import TemporaryDirectory
        from evaluations.opponent_trial import audit, summarize
        row = dict(change=True, baseline=0, candidate=1, seed=1, mixed=False)
        self.assertEqual(summarize([row] * 4)["paired_p"], .125)
        self.assertEqual(summarize([dict(row, candidate=0)])["paired_p"], 1.)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "trial"
            path.with_suffix(".jsonl").write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, "Missing"):
                audit(path, 1, 2)

    def test_saved_models_fit_the_public_feature_schema(self):
        from bots.opponent import assess, threats
        models = json.loads((Path(__file__).resolve().parents[1] / "evaluations" /
                             "opponent_models.json").read_text())
        snapshot = design(opening().state)
        result = assess(models, snapshot, 0, History(), self.terms)
        for task in ("intent", "if_closed"):
            self.assertAlmostEqual(sum(result[task].values()), 1.)
        for value in [result["score"], *threats(models, snapshot)]:
            self.assertTrue(0 <= value <= 1)

    def test_counter_price_used_only_after_agreement(self):
        rows = [[0.] * 34 for _ in range(4)]
        final = (1,1,0,0,0, 0,0,0,0,1)
        events = [(0,"OFFER_TRADE",self.terms,4,rows),
                  (1,"COUNTER_TRADE",None,4,None),
                  (0,"CONFIRM_TRADE",final,4,None),
                  (0,"BUILD_CITY",None,5,None)]
        intent, closed, score = list(examples(dict(events=events, winner=0)))
        self.assertEqual(intent[1], features(rows, 0, History(), self.terms))
        self.assertEqual(closed[1], features(rows, 0, History(), final))
        self.assertEqual(score[2], 1)

    def test_inspection_is_read_only_and_ignores_hidden_deck(self):
        game = opening()
        actor, other = game.state.colors[:2]
        set_hand(game, actor, (1,0,0,0,0))
        set_hand(game, other, (0,0,0,0,1))
        game.execute(Action(actor, T.OFFER_TRADE, self.terms))
        base, extended = features(design(game.state), 0, History(), self.terms)
        def model(x, count):
            return dict(mean=[0]*len(x), scale=[1]*len(x), weights=[[0]*(1+len(x))]*count)
        models = dict(intent_base=model(base,5), closed_history=model(extended,5),
                      score_history=model(extended,1))
        before = json.dumps(state_to_json(game))
        report = inspect_offer(game, models)
        self.assertEqual(before, json.dumps(state_to_json(game)))
        game.state.development_listdeck.reverse()
        self.assertEqual(inspect_offer(game, models), report)
        self.assertAlmostEqual(sum(report['if_closed'].values()), 1.)
        with self.assertRaises(ValueError):
            forecast(models['intent_base'], extended)
