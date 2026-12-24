import unittest
from evaluations.r_fit import fit


class Learning(unittest.TestCase):
    def rows(self):
        return [dict(id=str(i), x=[dict(pips=18+i%3, city=int(j == i%4)) for j in range(4)],
                     winner=i%4, seat=None, field="public") for i in range(48)]

    def test_holdout_labels_do_not_change_weights(self):
        rows = self.rows()
        model = fit(rows, 32)
        self.assertGreater(model["weights"]["city"], 0)
        self.assertGreater(model["validation"]["improvement"], 0)
        for row in rows[32:]:
            row["winner"] = (row["winner"] + 1) % 4
        altered = fit(rows, 32)
        self.assertEqual(model["weights"], altered["weights"])
        self.assertEqual(model["training_sha256"], altered["training_sha256"])
        self.assertLess(altered["validation"]["improvement"], 0)

    def test_reject_duplicate_boards(self):
        with self.assertRaises(ValueError):
            fit(self.rows()*2, 32)

    def test_reject_empty_test(self):
        with self.assertRaises(ValueError):
            fit(self.rows(), 48)
