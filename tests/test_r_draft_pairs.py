"""Return choice boundary, resource visibility and grouped split checks."""
from collections import Counter
from types import SimpleNamespace
from unittest import TestCase

from catanatron import Color
from catanatron.models.enums import Action, ActionType as T

from evaluations.r_draft_pairs import BASE, SELECTOR, alternative, fold, preference, summarize, validate
from evaluations.r_learn import features
from evaluations.v2stress import assignment


def board_map():
    def tile(r, n):
        return SimpleNamespace(resource=r, number=n)
    shared = tile("WHEAT", 6)
    return SimpleNamespace(
        adjacent_tiles={
            1: [tile("WOOD", 10), shared, tile("ORE", 5)],
            2: [shared, tile("BRICK", 11), tile("WOOD", 4)],
            3: [tile("SHEEP", 3), tile("WHEAT", 9), tile("ORE", 8)],
        },
        port_nodes={"WOOD": {1, 4}, None: {2, 5}},
    )


class DraftTest(TestCase):
    def test_no_winner_or_future_position_needed_for_the_features(self):
        x = features(board_map(), 1, 2)
        self.assertEqual(len(x), 19)
        self.assertEqual(x["pips"], 22)
        self.assertEqual((x["shared"], x["general"], x["specialty"]), (5, 1, 6))
        self.assertEqual((x["start_road"], x["start_dev"]), (1, 0))
        self.assertEqual(features(board_map(), 1, 3)["start_dev"], 1)
        self.assertEqual(features(board_map(), 3, 1)["start_dev"], 0)

    def test_menu_excludes_factual_site_and_does_not_mutate_original_actions(self):
        a, b = [Action(Color.RED, T.BUILD_SETTLEMENT, n) for n in (2, 3)]
        actions = [a, b]
        observed = []
        move, record = alternative(board_map(), 1, a, actions, lambda menu: observed.extend(menu) or menu[0])
        self.assertEqual(observed, [b])
        self.assertEqual(actions, [a, b])
        self.assertEqual(move, b)
        self.assertEqual(record["x_b"], features(board_map(), 1, 3))
        with self.assertRaises(ValueError):
            alternative(board_map(), 1, a, [a, b], lambda _: a)
        with self.assertRaises(ValueError):
            alternative(board_map(), 1, a, [a], lambda _: b)

    def test_exact_field_and_seat_balance(self):
        counts = Counter()
        for i in range(200):
            job = assignment(i)
            counts[fold(job.seed), job.field, job.seat] += 1
        self.assertEqual(len(counts), 60)
        for (group, _, _), size in counts.items():
            self.assertEqual(size, 6 if group == "train" else 2)
        for seed in (BASE-1, BASE+200):
            with self.assertRaises(ValueError):
                fold(seed)

    def test_predictions_count_only_changes_and_ties_preserve_control(self):
        rows = [dict(seed=i, fold="train", winner_a=a, winner_b=b, delta=b-a,
                     x_a={"pips": 10}, x_b={"pips": pips})
                for i, (a, b, pips) in enumerate(((0, 1, 12), (1, 0, 10), (0, 0, 14), (0, 1, 9)))]
        result = preference(rows, {"pips": .1})
        self.assertEqual((result["switches"], result["wins"], result["delta_pp"]), (2, 2, 25.))
        with self.assertRaises(ValueError):
            preference(rows + [rows[0]], {"pips": 1})
        with self.assertRaises(ValueError):
            summarize(None, "test")

    def test_a_bad_resume_must_not_contaminate_folds(self):
        row = dict(id=str(BASE), seed=BASE, fold="train", field="normal", seat=0,
                   selector=SELECTOR, first=1, a=2, b=3, legal=2, winner_a=1, winner_b=0,
                   delta=-1, x_a=features(board_map(), 1, 2), x_b=features(board_map(), 1, 3))
        validate(row, BASE)
        for change in ({"seed": BASE+1}, {"fold": "test"}, {"seat": 1}, {"delta": 1},
                       {"a": 3}, {"winner_a": 2}, {"x_b": {}}, {"legal": 1}):
            with self.assertRaises(ValueError):
                validate(dict(row, **change), BASE)
