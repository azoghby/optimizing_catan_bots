import unittest
from evaluations.v18_corpus import split_for_seed
from evaluations.v18_recheck import select


class RecheckTests(unittest.TestCase):
    def test_only_changes_on_distinct_validation_seeds(self):
        rows = [dict(seed=i, source=source, move=j) for i in range(200)
                for source in ("human", "mixed") for j in range(3)]
        seen = []

        def changed(r):
            seen.append(r)
            return True if r["move"] else None

        cases = select(rows, 3, changed)
        self.assertEqual(len({r["seed"] for r in cases}), 3)
        self.assertTrue(all(r["move"] == 1 for r in cases))
        self.assertTrue(all(r["source"] == "mixed" and split_for_seed(r["seed"]) == "validation"
                            for r in seen))
