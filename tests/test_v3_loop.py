"""Synthetic walk-forward checks. Real games and replay caches are unnecessary."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import SkipTest, TestCase
from unittest.mock import patch

try:
    from evaluations import v3_loop as loop
except ModuleNotFoundError as exc:
    if exc.name not in ("openhex", "numpy"):
        raise
    raise SkipTest(f"Optional V3 loop dependency missing: {exc.name}") from exc


X = [1., 0., 0., 0., 0., 0., 0.]


def label(i, improves=True):
    pair = [0, 1] if improves else [1, 0]
    return loop.summarize(i, f"board-{i}", X.copy(), [pair, pair], 2)


def root():
    view = dict(turnNumber=37, turnOrder=["red", "blue", "white", "orange"])
    moves = (dict(type="confirmTrade", tradeId=8, partner="white"),
             dict(type="cancelTrade", tradeId=8))
    return loop.Decision(2, 5, {"tiles": []}, view, "red", [], moves, 0., X)


def trial(r, w, *, policy, seed_base):
    assert policy is loop.Frozen
    return dict(index=r.index, prompt=r.prompt, world=w, seed=seed_base + r.index*100 + w,
                inputs=r.inputs, moves=list(r.moves), hero=r.hero, turn=r.view["turnNumber"],
                field=("Normal", "Mixed")[w % 2], logit=r.logit,
                result=[dict(won=0, winner="blue", turns=55, actions=80),
                        dict(won=1, winner="red", turns=57, actions=81)])


class LoopTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_ridge_uses_one_observation_per_board(self):
        rows = [label(0), label(1)]
        model = loop.fit(rows)
        self.assertAlmostEqual(model["weights"][0], 2 / 18)
        self.assertEqual(model["weights"][1:], [0.] * 6)
        self.assertEqual(model["training_sha256"], loop.digest(rows))
        bad = dict(rows[0], x=[1., float("nan"), 0., 0., 0., 0., 0.])
        for invalid in ([], [rows[0], rows[0]], [bad], [dict(rows[1], x=[1.])]):
            with self.assertRaises(ValueError):
                loop.fit(invalid)

    def test_censoring_and_non_binary_results(self):
        for results in ([[1, 0]], [[1, 0], [2, 1]], [[1], [0]], [[1, 0], [None, 1]]):
            with self.assertRaises(ValueError):
                loop.summarize(0, "board", X, results, 2)

    def test_matched_score_bootstraps_the_board_not_individual_worlds(self):
        rows = [loop.summarize(i, str(i), X, [[0, 1], [1, 0]], 2) for i in range(3)]
        result = loop.score(rows, lambda x: True)
        self.assertEqual((result["gained"], result["lost"], result["pairs"]), (3, 3, 6))
        self.assertEqual(result["ci_pp"], [0., 0.])
        self.assertEqual(result["delta_pp"], 0.)
        self.assertIsNone(loop.score(rows, lambda x: False)["ci_pp"])

    def test_walk_forward_freezes_before_each_block(self):
        rows = [label(i, i < 2) for i in range(6)]
        out = loop.cycle(self.folder, rows, [2, 4, 6])
        self.assertEqual([b["train"] for b in out["rounds"]], [2, 4])
        self.assertEqual([b["switches"] for b in out["rounds"]], [2, 0])
        self.assertEqual(out["learned"]["delta_pp"], -50.)
        self.assertEqual(out["cancel"]["delta_pp"], -100.)
        self.assertEqual(out["margin"]["delta_pp"], 0.)
        for name, size in (("model-2", 2), ("model-4", 4), ("next", 6)):
            obj = json.loads((self.folder / f"{name}.json").read_text())
            self.assertEqual(obj, loop.fit(rows[:size]))
        self.assertEqual(out, loop.cycle(self.folder, rows, [2, 4, 6]))
        rows[0] = label(0, False)
        with self.assertRaises(ValueError):
            loop.cycle(self.folder, rows, [2, 4, 6])

    def test_regrouped_board_or_unordered_archive_rejected(self):
        rows = [label(i) for i in range(6)]
        for bad in (rows[::-1], [*rows, dict(rows[0], index=6)], [*rows, dict(label(6), index=5)]):
            with self.assertRaises(ValueError):
                loop.cycle(self.folder, bad, [2, 4, 6])
        for stops in ([2], [2, 4, 4, 6], [2, 4, 3, 6], [2, 4, 5]):
            with self.assertRaises(ValueError):
                loop.cycle(self.folder, rows, stops)

    def test_archive_rejects_ambiguous_skips_and_truncated_outcomes(self):
        path = self.folder / "late.jsonl"
        rows = [dict(index=i, skip="no qualifying confirmation") for i in range(200)]
        for head in (dict(index=1, skip="no qualifying confirmation"),
                     dict(index=0, skip="failed simulation"),
                     dict(index=0, results=[[1, 0]]),
                     dict(index=0, results=[[1, 0], [0, 1]], skip="no qualifying confirmation")):
            path.write_text("\n".join(map(json.dumps, [head, *rows[1:]])))
            with patch.object(loop, "DATA", self.folder), self.assertRaises(ValueError):
                loop.archive("late")

    def test_dry_run_has_no_side_effects_or_games(self):
        folder = self.folder / "unused"
        with patch.object(loop, "ProcessPoolExecutor") as pool:
            for panel, n in (("general", 199), ("late", 85)):
                plan = loop.run(folder, panel=panel, worlds=8, dry_run=True)
                self.assertEqual((plan["roots"], plan["new_games"]), (n, 16 * n))
            smoke = loop.run(folder, worlds=0, dry_run=True, smoke=True)
            self.assertEqual((smoke["roots"], smoke["new_games"]), (6, 0))
            for bad in (-2, 1, 3, 102):
                with self.assertRaises(ValueError):
                    loop.run(folder, worlds=bad, dry_run=True)
            pool.assert_not_called()
        self.assertFalse(folder.exists())

    @patch.dict("os.environ", PYTHONHASHSEED="0")
    @patch.object(loop, "ProcessPoolExecutor")
    def test_manifest_required_and_changed_source_never_scored(self, pool):
        orphan = self.folder / "labels.json"
        orphan.write_text("[]")
        with self.assertRaises(ValueError):
            loop.run(self.folder, smoke=True)
        pool.assert_not_called()
        orphan.unlink()
        with (patch.object(loop, "fingerprint", side_effect=["first", "changed"]),
              self.assertRaisesRegex(ValueError, "Source changed")):
            loop.run(self.folder, smoke=True)
        self.assertFalse(orphan.exists())
        self.assertFalse((self.folder / "report.json").exists())

    def test_collect_resumes_missing_world_and_rejects_changed_observation(self):
        r = root()
        job = self.folder, "late", dict(index=r.index), 2
        probe = dict(us=12, choices=["confirm", "cancel"], x=X)
        with patch.object(loop, "restore", return_value=(r, probe)), patch.object(loop, "pair", side_effect=trial) as play:
            original = loop.collect(job)
            self.assertEqual(original["delta"], 1.)
            self.assertEqual(play.call_count, 2)
            (self.folder / "2/1.json").unlink()
            play.reset_mock()
            self.assertEqual(loop.collect(job), original)
            self.assertEqual(play.call_count, 1)
            self.assertEqual(play.call_args.args[1], 1)
            r.view["turnNumber"] += 1
            with self.assertRaises(ValueError):
                loop.collect(job)

    def test_reject_relabelled_or_unmatched_world(self):
        r, base = root(), 130100000
        good = trial(r, 0, policy=loop.Frozen, seed_base=base)
        good["root_sha256"] = loop.digest([r.board, r.view, r.events])
        loop.validate_trial(good, r, 0, base)
        for changes in (dict(index=3), dict(prompt=2), dict(hero="blue"), dict(field="Mixed"),
                        dict(turn=40), dict(world=1), dict(seed=0), dict(root_sha256="bad"),
                        dict(moves=list(reversed(r.moves))), dict(inputs=[2.] + X[1:]),
                        dict(result=good["result"][:1]),
                        dict(result=[dict(a, won=1) for a in good["result"]]),
                        dict(result=[dict(a, winner="green") for a in good["result"]])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                loop.validate_trial(dict(good, **changes), r, 0, base)
