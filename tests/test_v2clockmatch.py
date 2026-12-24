"""Clock-match protocol, public trade accounting and paired inference."""
from collections import Counter
from unittest import TestCase

from evaluations.v2clockmatch import BASE, EXTRA, POLICIES, TRANSFER, economics, paired, schedule, summarize


def event(kind, actor="red", **data):
    return dict(type=kind, player=actor, **data)


def domestic(tid, give, receive, actor="red", partner="blue"):
    return event("tradeExecuted", actor, partner=partner, tradeId=tid, offering=give, requesting=receive)


class Economics(TestCase):
    def test_counter_direction_and_same_turn_conversion(self):
        log = [
            event("setupResourcesGranted", resources={"wood": 1, "wheat": 1, "sheep": 1}),
            event("diceRolled"),
            event("tradeProposed", "blue", counterTo=1, tradeId=2),
            domestic(2, {"ore": 1}, {"wood": 1}, "blue", "red"),
            event("tradeCancelled", reason="currentPlayerMoved", tradeId=7),
            event("devCardBought"),
            event("turnEnded"),
            event("diceRolled", "blue"),
            event("resourcesProduced", "blue", production={"red": {"wheat": 1}}),
            event("tradeProposed", counterTo=3, tradeId=4),
            domestic(4, {"wheat": 1}, {"wood": 1, "brick": 1}),
        ]
        totals = economics(log, "red")
        self.assertEqual(totals["active_counter"], 1)
        self.assertEqual(totals["passive_counter"], 1)
        self.assertEqual(totals["active_received"], 1)
        self.assertEqual(totals["passive_received"], 2)
        self.assertEqual((totals["converted"], totals["enabled"], totals["net"]), (1, 1, 1))

    def test_already_funded_and_intervening_bank_purchase(self):
        log = [
            event("diceRolled"),
            event("resourcesProduced", production={"red": {"wood": 2, "brick": 2, "ore": 4}}),
            domestic(1, {"wood": 1}, {"sheep": 1}),
            event("roadBuilt"),
            domestic(2, {"sheep": 1}, {"wheat": 1}),
            event("bankTradeExecuted", offering={"ore": 4}, requesting={"wood": 1}),
            event("roadBuilt"),
        ]
        totals = economics(log, "red")
        self.assertEqual(totals["active"], 2)
        self.assertEqual(totals["converted"], 1)
        self.assertEqual(totals["enabled"], 0)

    def test_only_last_transaction_gets_credit_and_only_for_first_purchase(self):
        log = [
            event("diceRolled"),
            event("resourcesProduced", production={"red": {"wood": 2, "ore": 2}}),
            domestic(1, {"ore": 1}, {"wheat": 1}),
            domestic(2, {"ore": 1}, {"brick": 2}),
            event("roadBuilt"),
            event("roadBuilt"),
        ]
        totals = economics(log, "red")
        self.assertEqual((totals["active"], totals["converted"], totals["enabled"]), (2, 1, 1))

    def test_unseen_theft_empty_monopoly_and_visible_transfers(self):
        log = [
            event("diceRolled"),
            event("monopolyPlayed", resource="wood"),  # Empty haul omits collected.
            event("resourceStolen", "blue", target="orange"),  # No private card.
            event("resourceStolen", target="blue", resource="brick"),
            event("resourceStolen", "blue", target="red", resource="brick"),
            event("monopolyPlayed", resource="wheat", collected={"blue": 2, "orange": 2}),
            event("monopolyPlayed", "blue", resource="wheat", collected={"red": 4}),
            event("yearOfPlentyPlayed", resources=["wood", "brick"]),
            event("roadBuilt"),
        ]
        self.assertEqual(economics(log, "red"), {"net": 0})

    def test_invalid_observed_balance_is_not_silently_accepted(self):
        with self.assertRaisesRegex(ValueError, "negative visible hand"):
            economics([event("roadBuilt")], "red")


def sample(i, policy, won):
    seed, seat, field = schedule(i)
    seats = ("red", "blue", "white", "orange")
    return dict(i=i, seed=seed, seat=seat, field=field, policy=policy, hero=seats[seat],
                winner=seats[seat] if won else seats[(seat + 1) % 4],
                extra=EXTRA, won=won, version="v", margins=[1000, 9000], misses=[],
                ms95=12, msmax=24, turns=2, legal=7, calls={}, clock={},
                stats={"net_cards": -1}, trade={"net": -1})


class Protocol(TestCase):
    def test_report_rejects_coherent_pairs_under_wrong_filenames(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from evaluations.v2clockmatch import main

        with TemporaryDirectory() as tmp:
            for transfer in (False, True):
                root = Path(tmp) / "transfer" if transfer else Path(tmp)
                root.mkdir(exist_ok=True)
                args = ["clockmatch", "--out", tmp, "--report", "--count", "1"]
                if transfer:
                    args.append("--transfer")
                # Index 8 has the same seat and field as index 0. Both rows
                # agree on the wrong board, so pairing alone cannot catch it.
                for i, names in ((8, POLICIES), (0, POLICIES[::-1])):
                    for name, policy in zip(POLICIES, names):
                        row = sample(i, policy, 0)
                        if transfer:
                            row.update(field="transfer", seed=TRANSFER + i)
                        (root / f"000-{name}.json").write_text(json.dumps(row))
                    with self.subTest(transfer=transfer, index=i), patch("sys.argv", args):
                        with self.assertRaisesRegex(ValueError, "unexpected report assignment"):
                            main()

    def test_transfer_is_disjoint_with_one_of_each_rival(self):
        from evaluations.v2field import field_for

        self.assertEqual(TRANSFER, 8460000)
        primary = {schedule(i)[0] for i in range(128)}
        assigned = Counter()
        for i in range(48):
            seed, seat, field = schedule(i, transfer=True)
            self.assertNotIn(seed, primary)
            self.assertEqual(field, "transfer")
            opponents = field_for(seed, seat)
            self.assertIsNone(opponents[seat])
            self.assertEqual(sorted(p.__name__ for p in opponents if p),
                             ["Candidate", "Dealer", "Skeptic"])
            self.assertEqual(opponents, field_for(seed, seat))
            assigned[seat] += 1
        self.assertEqual(assigned, {s: 12 for s in range(4)})

    def test_transfer_rows_are_never_pooled_with_primary(self):
        primary = [sample(0, p, 0) for p in POLICIES]
        transfer = [dict(r, seed=TRANSFER, field="transfer") for r in primary]
        with self.assertRaises(ValueError):
            paired(transfer)
        with self.assertRaises(ValueError):
            paired(primary, transfer=True)
        self.assertEqual(paired(transfer, transfer=True)["n"], 1)

    def test_unique_boards_balanced_in_each_block(self):
        self.assertEqual(BASE, 8450000)
        self.assertEqual(EXTRA, 6000)
        for start in (0, 64):
            boards = [schedule(i) for i in range(start, start + 64)]
            self.assertEqual(len({b[0] for b in boards}), 64)
            self.assertEqual(Counter(b[1:] for b in boards),
                             {(s, f): 8 for s in range(4) for f in ("normal", "mixed")})

    def test_paired_sign_test_and_negative_net(self):
        rows = [sample(i, policy, int(policy == "sites")) for i in range(3) for policy in POLICIES]
        result = paired(list(reversed(rows)))
        self.assertEqual((result["n"], result["gains"], result["losses"]), (3, 3, 0))
        self.assertEqual(result["sign_p"], .25)
        self.assertEqual(result["ci95"], [100., 100.])
        self.assertEqual(result["auction"]["trade"]["net"], -3)
        self.assertEqual(result["sites"]["legal"], 21)
        self.assertEqual(summarize(rows)["stats"]["net_cards"], -6)

    def test_same_outcome_is_not_an_independent_success(self):
        stats = paired([sample(0, p, 1) for p in POLICIES])
        self.assertEqual((stats["gains"], stats["losses"], stats["sign_p"]), (0, 0, 1.))

    def test_incomplete_or_mismatched_pairs_fail(self):
        a, b = [sample(1, p, 0) for p in POLICIES]
        missing = b.copy()
        del missing["winner"]
        for other in [a, dict(b, seat=3), dict(b, hero="red"), dict(b, extra=0),
                      dict(b, won=1), dict(b, winner="invalid"), missing,
                      dict(b, seed=42), dict(b, field="mixed"), dict(b, version="v2")]:
            with self.subTest(other=other), self.assertRaises(ValueError):
                paired([a, other])
        with self.assertRaises(ValueError):
            paired([a])
        with self.assertRaises(ValueError):
            paired([dict(r, hero="red") for r in (a, b)])


class DeadlineAudit(TestCase):
    """Replay each observed missed window with the recorded start and wire key.

    The 24-observation buffer is fully replaced before the final bid. Earlier
    windows need not be replayed to reproduce the critical reserve or latency.
    """

    @staticmethod
    def window(seed, number, left):
        from evaluations.v2clockmatch import Controller

        c = Controller(f"clockmatch:{seed}", EXTRA)
        c.network.window = number - 1
        c.left = left
        return c

    def test_auction_timeout_after_marginal_sixth_offer(self):
        from evaluations.v2clockmatch import Step

        c = self.window(8450091, 67, 59372)
        for i in range(6):
            self.assertTrue(c.prepare(Step("", False, False)))
            if i == 5:
                self.assertEqual((c.left, c.guard.reserve()), (26361, 26272))
            c.submit("proposeTrade", False)
        self.assertFalse(c.prepare(Step("", True, True)))
        self.assertEqual(c.left, 401)
        c.submit("tradeWithBank", True)
        self.assertEqual(c.margins, [-618])
        self.assertEqual(c.count["miss_timeout"], 1)

    def test_sites_timeout_after_late_confirmation(self):
        from evaluations.v2clockmatch import Step

        for confirm in (True, False):
            with self.subTest(confirm=confirm):
                c = self.window(8460046, 61, 59593)
                offer = Step("proposeTrade", False, False)
                cancel = Step("cancelTrade", True, True)
                reject = Step("rejectTrade", True, False)
                for action in [offer] * 2 + [offer, cancel, reject] * 3 + [offer]:
                    self.assertTrue(c.prepare(action))
                    c.submit(action.kind, action.live)
                self.assertFalse(c.prepare(Step("", True, True)))
                self.assertEqual((c.left, c.guard.reserve()), (6277, 32430))
                if confirm:
                    c.submit("confirmTrade", True)
                    self.assertFalse(c.prepare(Step("", False, False)))
                    self.assertEqual(c.left, -1332)
                c.submit("endTurn", not confirm)
                self.assertEqual(c.margins, [-3397 if confirm else 3517])
                self.assertEqual(c.count["miss"], int(confirm))
                self.assertEqual(c.count["timeouts"], 1)


class Fingerprints(TestCase):
    def test_actual_engine_and_field_dependencies_are_included(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch
        from evaluations.v2clockmatch import source_files

        # Exercise the path logic even on machines without a reference checkout.
        packages = {name: SimpleNamespace(__name__=name, __file__=__file__)
                    for name in ("openhex", "catanatron")}
        packages["services"] = SimpleNamespace(hidden_info=SimpleNamespace(__file__=__file__))
        with patch.dict(sys.modules, packages):
            files = source_files()
        for name in ("evaluations/v2field.py", "evaluations/eval_trade_styles.py",
                     "experiments/midgame_world.py", "browser/engine.py",
                     "bots/models/responses.json", "patches/longest-road.patch",
                     "engine/catanatron/test_v2clockmatch.py", "engine/openhex/test_v2clockmatch.py",
                     "engine/services/hidden_info.py"):
            self.assertIn(name, files)

    def test_named_source_and_engine_revisions_both_matter(self):
        from unittest.mock import Mock, patch
        from evaluations.v2clockmatch import source_id

        engine = Mock()
        engine.read_bytes.return_value = b"original"
        revisions = {"openhex": "one", "catanatron_upstream": "two"}
        with patch("evaluations.v2clockmatch.source_files", return_value={"engine.py": engine}):
            baseline = source_id(revisions)
            self.assertEqual(baseline, source_id(dict(reversed(list(revisions.items())))))
            for key in revisions:
                self.assertNotEqual(baseline, source_id({**revisions, key: "other"}))
            engine.read_bytes.return_value = b"local patch"
            self.assertNotEqual(baseline, source_id(revisions))

    def test_legacy_reports_read_without_an_engine_and_do_not_mix(self):
        from unittest.mock import patch

        legacy = [sample(0, p, 0) for p in POLICIES]
        new = [dict(r, engines={"openhex": "one", "catanatron_upstream": "two"}) for r in legacy]
        with patch("evaluations.v2clockmatch.engine_revisions", side_effect=AssertionError):
            self.assertEqual(paired(legacy)["n"], 1)
            self.assertEqual(paired(new)["n"], 1)
            with self.assertRaises(ValueError):
                paired([legacy[0], new[1]])
            with self.assertRaises(ValueError):
                paired([new[0], dict(new[1], engines={"openhex": "other"})])

    def test_legacy_block_cannot_be_extended_even_if_current_indices_are_empty(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from evaluations.v2clockmatch import run

        with TemporaryDirectory() as tmp, patch("evaluations.v2clockmatch.play") as play, \
                patch("evaluations.v2clockmatch.engine_revisions", return_value={"openhex": "abc"}), \
                patch("evaluations.v2clockmatch.source_id", return_value="v"), \
                patch("evaluations.v2clockmatch.check_output", return_value="git"):
            path = Path(tmp) / "000-auction.json"
            initial = json.dumps(sample(0, "auction", 0))
            path.write_text(initial)
            with self.assertRaisesRegex(ValueError, "fresh --out"):
                run(1, 1, output=Path(tmp))
            play.assert_not_called()
            self.assertEqual(path.read_text(), initial)
            self.assertEqual(list(path.parent.iterdir()), [path])
