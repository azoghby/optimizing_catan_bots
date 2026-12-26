"""Synthetic paired trials. No games, network, or ranked credentials required."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, SkipTest
from unittest.mock import patch

try:
    from evaluations import v3_arena as arena
except ModuleNotFoundError as exc:
    if exc.name not in ("openhex", "numpy"):
        raise
    raise SkipTest(f"Optional V3 arena dependency missing: {exc.name}") from exc


COLORS = ("red", "blue", "white", "orange")
ARMS = ("auctionv22", "auctionv21")


def trial(key, control=False, candidate=False):
    seed, seat, field = key
    hero = COLORS[seat]

    def game(policy, win):
        us = [1000] * 9 if seat else [100000]
        monitors = [dict(moves=1, peak=1000, over_budget=0, missing=0, fallback=0)
                    for _ in COLORS]
        monitors[seat].update(moves=len(us), peak=max(us))
        market = {c: dict(offers=2 if c == hero else 11) for c in COLORS}
        return dict(seed=seed, seat=seat, field=field, policy=policy, matched=True,
                    winner=hero if win else COLORS[(seat + 1) % 4], hero=hero,
                    market=market, monitors=monitors, us=us, actions=3 + len(us))

    return dict(key=list(key), games={ARMS[0]: game(ARMS[0], control),
                                      ARMS[1]: game(ARMS[1], candidate)})


class ArenaTests(TestCase):
    def test_distinct_boards_with_complete_seat_field_blocks(self):
        keys = arena.grid(400, 32)
        self.assertEqual([k[0] for k in keys], list(range(400, 432)))
        self.assertEqual(Counter((s, f) for _, s, f in keys),
                         {(s, f): 2 for s in range(4)
                          for f in ("normal", "mixed", "resistant", "novel")})
        for count, fields in [(0, ("normal",)), (4, ()), (4, ("unknown",)),
                              (8, ("normal", "normal")), (12, arena.FIELDS)]:
            with self.subTest(count=count, fields=fields), self.assertRaises(ValueError):
                arena.grid(400, count, fields)

    def test_challenge_is_separate_and_balanced(self):
        self.assertNotIn('challenge', arena.FIELDS)
        for fields, count in [(('challenge',), 48), (('challenge','mixed'),96)]:
            with self.assertRaises(ValueError):
                arena.grid(400,count,fields)
        keys = arena.grid(400,96,('challenge',))
        counts = Counter(arena.opponents(*key) for key in keys)
        self.assertEqual(len(counts),24)
        self.assertEqual(set(counts.values()),{4})

    def test_novel_table_reserves_hero_seat_in_reproducible_lineup(self):
        for seat in range(4):
            lineup = arena.opponents(421, seat, "novel")
            self.assertEqual(lineup, arena.opponents(421, seat, "novel"))
            self.assertIsNone(lineup[seat])
            self.assertCountEqual(lineup, (None, arena.Champion, arena.Selective, arena.Dealer))

    @patch.object(arena, "game", return_value={})
    def test_execution_order_balances_within_seat_and_field(self, play):
        first = Counter()
        for key in arena.grid(400, 32):
            arena.paired((key, ARMS))
            order = [call.args[0] for call in play.call_args_list]
            self.assertCountEqual(order, ARMS)
            first[key[1:], order[0]] += 1
            play.reset_mock()
        self.assertEqual(len(first), 32)

    def test_no_partial_grid_or_reused_board(self):
        keys = arena.grid(400, 4, ("mixed",))
        rows = [trial(k) for k in keys]
        arena.checked(rows, keys, ARMS)
        for bad in (rows[:-1], rows + rows[:1], rows[::-1], rows[:1] * 4):
            with self.assertRaises(ValueError):
                arena.checked(bad, keys, ARMS)
        keys[1] = (400, 1, "mixed")
        with self.assertRaises(ValueError):
            arena.checked([trial(k) for k in keys], keys, ARMS)

    def test_monitor_distinguishes_missing_worlds_from_pre_search_timeout(self):
        class FakeSeat:
            def __init__(self):
                self.policy = arena.Champion
                self.search_stats = Counter()

            def decide(self):
                arena.practice.monotonic()
                arena.practice.monotonic()

        def simulate(seed, mode, seat, **options):
            self.assertTrue(options["matched"])
            self.assertIs(options["hero_policy"], arena.Champion)
            players = [arena.local.Seat() for _ in COLORS]
            players[seat].search_stats.update(forks=1, pairs=3)
            players[seat].decide()
            players[seat].decide()
            return {}

        original_clock = arena.practice.monotonic
        with (patch.object(arena.local, "Seat", FakeSeat),
              patch.object(arena.local, "run", simulate),
              patch.object(arena, "monotonic", side_effect=[0, .1, 1, 2.3]),
              patch.object(arena, "perf_counter", side_effect=[0, .125, 1, 2.5])):
            result = arena.game(ARMS[0], (401, 1, "normal"))
        self.assertIs(arena.practice.monotonic, original_clock)
        self.assertEqual(result["us"], [125000, 1500000])
        hero = result["monitors"][1]
        self.assertEqual((hero["worlds"],hero["fallback_calls"]), (4,1))
        self.assertEqual((hero["missing"], hero["fallback"], hero["over_budget"]), (1, 1, 1))

    def test_reject_wrong_arm_assignment_outcome_and_incomplete_timings(self):
        keys = arena.grid(400, 4, ("normal",))
        rows = [trial(k) for k in keys]
        for field, value in dict(policy=ARMS[0], seed=402, field="mixed", matched=False,
                                 seat=0, hero="white", winner=None, actions=42, us=[],
                                 market={"blue": {}, "white": {}}).items():
            bad = deepcopy(rows)
            bad[1]["games"][ARMS[1]][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                arena.checked(bad, keys, ARMS)
        del rows[0]["games"][ARMS[0]]
        with self.assertRaises(ValueError):
            arena.checked(rows, keys, ARMS)

    def test_paired_report_counts_both_directions_and_pools_decisions(self):
        keys = arena.grid(400, 32)
        rows = [trial(k, i in (7, 8), i < 7 or i == 8) for i, k in enumerate(keys)]
        result = arena.report(rows, keys, ARMS)
        self.assertEqual(result, arena.report(rows, keys, ARMS))
        self.assertEqual(result["pairs"], 32)
        self.assertEqual((result["gains"], result["losses"]), (7, 1))
        self.assertEqual(result["p"], 18/256)
        self.assertEqual(result["delta_pp"], 18.75)
        self.assertEqual(result["flips"], list(range(400, 408)))
        self.assertEqual(result["seats"], {"0": 25, "1": 25, "2": 25, "3": 0})
        self.assertEqual(result["fields"], dict(normal=50, mixed=25, resistant=0, novel=0))
        for policy, wins in zip(ARMS, (2, 8)):
            arm = result["arms"][policy]
            self.assertEqual((arm["wins"], arm["offers"], arm["moves"]), (wins, 64, 224))
            self.assertEqual(arm["latency_ms"], [1, 1, 100, 100])

    def test_no_flips_does_not_imply_exact_equivalence(self):
        keys = arena.grid(400, 32)
        result = arena.report([trial(k, True, True) for k in keys], keys, ARMS)
        self.assertEqual((result["p"], result["delta_pp"], result["flips"]), (1, 0, []))
        self.assertIsNone(result["ci_pp"])

    def test_stratification_preserves_constant_within_cell_effect(self):
        keys = arena.grid(400, 64)
        rows = [trial(k, False, k[1] == 0 and k[2] == "normal") for k in keys]
        result = arena.report(rows, keys, ARMS)
        # Every sample contains four gains. A positive interval alone
        # would be misleading with only four discordant pairs.
        self.assertEqual(result["ci_pp"], [6.25, 6.25])
        self.assertEqual(result["p"], .125)

    @patch.dict("os.environ", PYTHONHASHSEED="0", OPENBLAS_NUM_THREADS="1")
    @patch.object(arena, "ProcessPoolExecutor")
    def test_resume_only_missing_pairs_and_reject_changed_manifest(self, pool):
        worker = pool.return_value.__enter__.return_value
        worker.map.side_effect = lambda fn, jobs: [trial(k) for k, _ in jobs]
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            args = (folder, 400, 16, ARMS[1], 1)
            first = arena.run(*args)
            (folder / "406.json").unlink()
            worker.map.reset_mock()
            self.assertEqual(arena.run(*args), first)
            self.assertEqual(worker.map.call_args.args[1], [((406, 2, "mixed"), ARMS)])
            pool.reset_mock()
            self.assertEqual(arena.run(*args), first)
            with self.assertRaises(ValueError):
                arena.run(folder, 400, 32, ARMS[1], 1)
            with patch.object(arena, "fingerprint", return_value="different"), self.assertRaises(ValueError):
                arena.run(*args)
            (folder / "manifest.json").unlink()
            with self.assertRaises(ValueError):
                arena.run(*args)
            pool.assert_not_called()

    @patch.dict("os.environ", PYTHONHASHSEED="0")
    @patch.object(arena, "ProcessPoolExecutor")
    def test_drift_is_sticky_after_interruption(self, pool):
        worker=pool.return_value.__enter__.return_value
        worker.map.side_effect=RuntimeError('aborted worker')
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            args=(folder,400,16,ARMS[1],1)
            with patch.object(arena,'fingerprint',side_effect=['a','b']):
                with self.assertRaisesRegex(ValueError,'Source changed'):
                    arena.run(*args)
            self.assertTrue((folder/'failures.jsonl').is_file())
            with self.assertRaisesRegex(ValueError,'Quarantined'):
                arena.run(*args)
