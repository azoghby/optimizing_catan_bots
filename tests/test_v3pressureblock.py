from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T

from bots.trade_policy import PublicSeat, TradeTable
from evaluations import goal_v3pressureblock as trial
from tests.test_v2block import B, O, R, W, WHEAT, position


def action(coord, c):
    return Action(B, T.MOVE_ROBBER, (coord, c))


class ProductionTieBreak(TestCase):
    def setUp(self):
        game, _ = position(red=(0, 1, 0, 0, 0))
        self.board = game.state.board
        self.actions = game.playable_actions
        self.new = action(WHEAT, O)
        self.old = next(a for a in self.actions if a.value[1] == R
                        and O not in trial.exposure(self.board, a.value[0]))
        self.assertIn(self.new, self.actions)
        self.table = TradeTable(tuple(PublicSeat(c, 3, 2, forecast=object()) for c in (B, O, R, W)),
                                B, own_points=3, bank=(15,) * 5, plan_blocks=True)
        self.income = {c: ((27 if c == O else 21) / 36, 0, 0, 0, 0) for c in (B, O, R, W)}
        self.hand = (0,) * 5

    def scores(self, total=11.5, block=7.6):
        return {self.old: 12., self.new: total,
                action(self.old.value[0], None): 8., action(WHEAT, None): block}

    def choose(self, **kwargs):
        return trial.choose_close(self.old, [self.new], self.scores(**kwargs), 6)

    def adjust(self, table=None, deadline=float('inf')):
        def score(board, hero, table, goal, hand, actions, pressure):
            return {a: self.scores().get(a, 1.) for a in actions}
        with patch.object(trial, 'production_rates', return_value=self.income), patch.object(
                trial, 'LandPlan'), patch.object(trial, 'robber_scores', side_effect=score):
            return trial.redirect(B, self.hand, self.board, self.actions, table or self.table,
                                  None, self.old, deadline)

    def test_tradeoff_cannot_override_large_dependency_or_theft_gaps(self):
        self.assertEqual(self.choose(), self.new)
        self.assertEqual(self.choose(total=11.7, block=7.), self.old)
        self.assertEqual(self.choose(total=11.4, block=8.), self.old)
        self.assertEqual(self.choose(total=10.8, block=7.2), self.old)
        self.assertEqual(self.choose(total=13.), self.old)

    def test_production_leader_must_beat_self_and_every_opponent(self):
        self.assertEqual(trial.leader(self.table, B, self.income), (O, 6))
        for c in (B, R, W):
            with patch.dict(self.income, {c: (24/36, 0, 0, 0, 0)}):
                self.assertIsNone(trial.leader(self.table, B, self.income))

    def test_legal_retarget_and_clock_release(self):
        self.assertEqual(self.adjust(), self.new)
        self.assertEqual(self.adjust(deadline=0), self.old)
        self.assertEqual(self.adjust(replace(self.table, bank=(0,)*5)), self.old)
        self.assertEqual(self.adjust(replace(self.table, own_points=6)), self.old)
        self.assertEqual(self.adjust(replace(self.table, plan_blocks=False)), self.old)
        self.hand = (0, 0, 0, 0, 7)
        self.assertEqual(self.adjust(), self.old)

    def test_no_contest_with_tactical_pressure(self):
        for change in [dict(points=4, dev_count=1), dict(points=6), dict(knights=2),
                       dict(road_length=4), dict(dev_count=4)]:
            seats = tuple(replace(s, **change) if s.color == W else s for s in self.table.seats)
            self.assertEqual(self.adjust(replace(self.table, seats=seats)), self.old)

    def test_own_block_and_current_production_target_stay_unchanged(self):
        tile = self.board.map.land_tiles[WHEAT]
        node = next(n for n in tile.nodes.values() if n not in self.board.buildings)
        with patch.dict(self.board.buildings, {node: (B, 'CITY')}):
            self.assertEqual(trial.exposure(self.board, WHEAT)[B], 10)
            self.assertEqual(self.adjust(), self.old)
        self.old = self.new
        self.assertEqual(self.adjust(), self.old)

    def test_no_knight_or_non_robber_override(self):
        bot = trial.Candidate(B)
        knight = Action(B, T.PLAY_KNIGHT_CARD, None)
        with patch.object(trial.Champion, 'select_move', return_value=knight), patch.object(
                trial, 'redirect', side_effect=AssertionError):
            self.assertEqual(bot.select_move(B, self.hand, self.board, [knight], False, self.table), knight)
