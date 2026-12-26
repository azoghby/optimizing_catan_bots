"""The fitted cancellation policy cannot override tactical wins."""
from unittest import TestCase, SkipTest
from unittest.mock import patch
from catanatron.models.enums import Action, ActionType as T
from tests.test_trades import set_public_points
from tests.test_v2win import SHEEP_WOOD, answer, road_position
try:
    from evaluations import goal_v3learn as trial
except ModuleNotFoundError as exc:
    if exc.name not in ('numpy','openhex'):
        raise
    raise SkipTest(str(exc)) from exc


class ConfirmationTests(TestCase):
    def test_winning_road_precedes_model(self):
        g,h,r = road_position()
        g.state.num_turns=40
        set_public_points(g,r,7)
        g.execute(Action(h,T.OFFER_TRADE,SHEEP_WOOD))
        answer(g,r)
        with patch.object(trial,'switch',return_value=True) as model:
            move = trial.Candidate(h).decide(g,g.playable_actions)
            model.assert_called_once()
        self.assertEqual(move.action_type,T.CONFIRM_TRADE)
        g.execute(move)
        g.execute(trial.Candidate(h).decide(g,g.playable_actions))
        self.assertEqual(g.winning_color(),h)

    def test_use_legal_cancel_only_on_supported_original(self):
        g,h,r = road_position()
        set_public_points(g,h,3)
        g.state.num_turns=40
        set_public_points(g,r,7)
        g.execute(Action(h,T.OFFER_TRADE,SHEEP_WOOD))
        answer(g,r)
        moves = g.playable_actions
        original = next(a for a in moves if a.action_type==T.CONFIRM_TRADE)
        with patch.object(trial.Frozen,'decide',return_value=original), patch.object(trial,'switch',return_value=True):
            self.assertEqual(trial.Candidate(h).decide(g,moves).action_type,T.CANCEL_TRADE)
            self.assertEqual(trial.Candidate(h).decide(g,[original]),original)
            g.state.acceptees = (False,)*4
            self.assertEqual(trial.Candidate(h).decide(g,moves),original)

    def test_feature_schema(self):
        with patch.dict(trial.MODEL,keys=['wrong']), self.assertRaises(ValueError):
            trial.switch({},None)
