import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from catanatron.models.enums import Action, ActionType as T
from catanatron import Color

from evaluations.eval_replay_learning import fit
from practice.turn import featured_position
from bots.replay_labels import review_rows, save_review_labels
from bots.replay_learning import BASE, decision_pair, learned_seat, promoted_seats, trade_context


class ReplayLearningTest(unittest.TestCase):
    def test_real_discovery_changes_action_only_under_learned_rule(self):
        game = featured_position("army")
        seat = game.state.current_player()
        action = seat.decide(game, game.playable_actions)
        key, draw = decision_pair(game, action, game.playable_actions)
        self.assertEqual(key, "OFFER_TRADE/loses-draw/army-race")
        self.assertEqual(draw.action_type, T.BUY_DEVELOPMENT_CARD)
        for rules, expected in (([], action), ([key], draw)):
            player = learned_seat(type(seat), rules)(seat.color)
            self.assertEqual(player.decide(game, game.playable_actions), expected)

    def test_keeps_draw_is_based_on_the_actual_exchange(self):
        trade = Action(Color.RED, T.MARITIME_TRADE, ("SHEEP", "SHEEP", None, None, "ORE"))
        self.assertEqual(trade_context(trade, (0, 0, 3, 1, 1), 0, 2),
                         "MARITIME_TRADE/keeps-draw/ordinary")
        self.assertEqual(trade_context(trade, (0, 0, 2, 1, 1), 0, 2),
                         "MARITIME_TRADE/loses-draw/ordinary")

    def test_duplicate_boards_do_not_manufacture_support_and_losses_can_reverse_a_rule(self):
        row = dict(key="trade", move=10, board=0, worlds=8, gained=4, lost=0)
        self.assertEqual(fit([row] * 100)[0], [])
        rows = [dict(row, board=i) for i in range(8)]
        self.assertEqual(fit(rows)[0], ["trade"])
        rows += [dict(row, board=8+i, gained=0, lost=8) for i in range(12)]
        self.assertEqual(fit(rows)[0], [])

    def test_only_self_play_screens_feed_training_and_promotions_keep_their_identity(self):
        report = dict(revision="v_17", sources=[dict(seed=42)], screened=[
            dict(board=42, move=5, actor="RED", played_knights={"RED": 2, "BLUE": 2},
                 hand="4 brick, 2 sheep, 1 wheat, 1 ore",
                 actions=[["RED", "OFFER_TRADE", [0,0,0,0,1,0,1,0,0,0]],
                          ["RED", "BUY_DEVELOPMENT_CARD", None]],
                 results=[dict(worlds=6, gained=0, lost=3)])],
            verified=[dict(gained=100)])
        rows = review_rows(report)
        self.assertEqual((rows[0]["gained"], rows[0]["lost"]), (0, 3))
        with TemporaryDirectory() as directory:
            store = Path(directory)
            save_review_labels(report, store)
            save_review_labels(report, store)
            self.assertEqual(len(list((store / "reviews").glob("*.json"))), 1)
            for n, promoted in enumerate((False, True, False), 1):
                folder = store / f"round-{n:05d}"
                folder.mkdir()
                (folder / "result.json").write_text(json.dumps(dict(
                    round=n, base=BASE, champion=["A"], evaluation=dict(promoted=promoted))))
            self.assertEqual(list(promoted_seats(store)), [("Replay round 2", ["A"])])
        del report["sources"]
        self.assertEqual(review_rows(report), [])
