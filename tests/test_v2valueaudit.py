"""Small offline invariants for the paired, seat-filtered mechanism study."""
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from evaluations import v2valueaudit as audit
from evaluations.v2valueaudit import (
    Bounds, confirmation_margin, first_change, first_effect, next_spend, outcome, selection, shadow_stats, stratified, trace_flow,
)


def deal(actor="red"):
    primary = dict(type="tradeExecuted", player="red", partner="blue", tradeId=8,
                   offering={"wood": 1}, requesting={"ore": 1})
    if actor == "red":
        return primary
    return dict(primary, player="blue", partner="red", offering=primary["requesting"],
                requesting=primary["offering"])


def example(actor="red"):
    events = [
        dict(type="setupResourcesGranted", player="red", resources={"ore": 2, "wheat": 2, "wood": 1}),
        dict(type="setupResourcesGranted", player="blue", resources={"ore": 1}),
        dict(type="diceRolled", player="red", die1=2, die2=5),
        deal(actor),
        dict(type="cityBuilt", player="red"),
    ]
    return dict(result=dict(hero="blue", seed=1), events=events, frames=[])


def frame(kind):
    return dict(at=0, active="red", context="reply", turn=1, move=dict(type=kind), target=None,
                hand={"ore": 1}, dev={}, trades=[], players={"red": [], "blue": []})


class Audit(TestCase):
    def setUp(self):
        self.task = dict(seed=98530001, seat=1, field="transfer", group="new")
        self.row = dict(seed=98530001, seat=1, field="transfer", candidate="auction", matched=True,
                        hero="blue", mode="expert", winner="orange", hero_moves={"endTurn": 1})
        self.doc = dict(result=self.row, frames=[{}], events=[dict(type="gameWon", player="orange")])

    def test_reject_wrong_identity_even_when_both_arms_agree(self):
        audit.validate(self.doc, self.task, "auction")
        for wrong in (dict(seed=98530002), dict(seat=0), dict(seat=True), dict(field="ladder"),
                      dict(hero="red"), dict(matched=False), dict(matched=1), dict(candidate="v2sites"),
                      dict(mode="normal"), dict(winner="blue"), dict(hero_moves={})):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                audit.validate(dict(self.doc, result=dict(self.row, **wrong)), self.task, "auction")
        for wrong in (dict(field="ladder"), dict(seat=2), dict(seed=98530097)):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                audit.validate(dict(self.doc, result=dict(self.row, **wrong)), dict(self.task, **wrong), "auction")

    def test_manifest_includes_both_engines_weights_and_transfer_policies(self):
        # No external checkouts are required to exercise the manifest assembly.
        with TemporaryDirectory() as tmp:
            engine = Path(tmp) / "engine.py"
            engine.write_text("# Stub")
            stub = SimpleNamespace(__file__=str(engine), PlayerColor=[SimpleNamespace(value=c) for c in audit.COLORS])
            modules = dict(catanatron=stub, openhex=stub, services=SimpleNamespace(hidden_info=stub),
                           numpy=SimpleNamespace(__version__="stub"))
            with patch.dict(sys.modules, modules), patch.object(audit, "inputs", return_value={}):
                sources = audit.run_manifest([self.task])["sources"]
        for name in ("openhex/engine.py", "catanatron/engine.py",
                     "models/responses.json", "v2field", "eval_trade_styles", "hidden_info",
                     "experiments/midgame_world.py", "browser/engine.py"):
            self.assertIn(name, sources)

    def test_resume_checks_saved_rows_before_skipping_and_rejects_cross_run_copy(self):
        with TemporaryDirectory() as tmp, patch.object(audit, "OUT", Path(tmp)), \
                patch.object(audit, "run_manifest", return_value={"source": "v1"}) as manifest:
            plan = [self.task]
            old = audit.prepare(plan, False)
            self.assertEqual(old, audit.prepare(plan, False))
            manifest.return_value = {"source": "v2"}
            new = audit.prepare(plan, False)
            self.assertNotEqual(old, new)
            with patch.object(audit, "OUT", new), patch.object(audit, "replay") as play:
                path = audit.filename(self.task, "auction")
                manifest.return_value = {"source": "v3"}
                with self.assertRaises(ValueError):
                    audit.save(path, dict(self.doc, manifest=new.name), plan)
                self.assertFalse(path.exists())
                manifest.return_value = {"source": "v2"}
                for tag, field in ((old.name, "transfer"), (new.name, "ladder")):
                    with gzip.open(path, "wt") as stream:
                        json.dump(dict(self.doc, manifest=tag, result=dict(self.row, field=field)), stream)
                    with self.assertRaises(ValueError):
                        audit.queue(plan, [], 1, 0)
                    play.assert_not_called()
                path.unlink()
                audit.save(path, dict(self.doc, manifest=new.name), plan)
                with self.assertRaises(ValueError):
                    audit.save(path, dict(self.doc, manifest=new.name), plan)
                self.assertEqual(audit.load(self.task, "auction")["result"], self.row)
            (new / "manifest.json").write_text("{}")
            with self.assertRaises(ValueError):
                audit.prepare(plan, False)

    def test_archive_digest_includes_every_arm_and_branch_and_ignores_derived_reports(self):
        with TemporaryDirectory() as tmp, patch.object(audit, "OUT", Path(tmp)), \
                patch.object(audit, "inputs", return_value={}):
            plan = [self.task]
            (audit.OUT / "selection.json").write_text(json.dumps(plan))
            paths = [audit.filename(self.task, arm) for arm in audit.ARMS]
            paths.extend(audit.OUT / f"refused-{seed}.json.gz" for seed in audit.REFUSALS)
            for path in paths:
                path.write_bytes(b"original")
            with patch.object(audit, "ARCHIVE_DIGEST", audit.archive_digest(plan)):
                (audit.OUT / "summary.json").write_text("{}")
                self.assertEqual(audit.prepare(plan, True), audit.OUT)
                for path in paths:
                    path.write_bytes(b"changed")
                    with self.assertRaises(ValueError):
                        audit.prepare(plan, True)
                    path.write_bytes(b"original")

    def test_fixed_selection_honors_all_strata_and_order(self):
        pairs = []
        for field in ("normal", "mixed"):
            for seat in range(4):
                for w1 in ("red", "blue"):
                    for w2 in ("red", "blue"):
                        for _ in range(3):
                            row = dict(hero="red", field=field, seat=seat, seed=len(pairs))
                            pairs.append((dict(row, winner=w1), dict(row, winner=w2)))
        plan = selection(pairs)
        self.assertEqual(selection(reversed(pairs)), plan)
        self.assertEqual(len(set(t["seed"] for t in plan)), 160)
        cells = Counter((t["field"], t["seat"], t["group"]) for t in plan[:64])
        self.assertEqual(len(cells), 32)
        self.assertEqual(set(cells.values()), {2})
        for t in plan[:64]:
            self.assertEqual(t["group"], outcome(*pairs[t["seed"]]))
        self.assertEqual(Counter(t["seat"] for t in plan[64:]), Counter({i: 24 for i in range(4)}))

    def test_poststratification_uses_original_board_frequencies(self):
        pairs, sample = [], []
        for field, count, changes in (("normal", 6, (2, 4)), ("mixed", 2, (-3, -3))):
            row = dict(hero="red", winner="red", field=field, seat=0)
            pairs.extend([(row, row)] * count)
            for change in changes:
                metrics = [dict(early=dict(net=x), final=dict(net=x), shadow={}) for x in (0, change)]
                sample.append(dict(field=field, seat=0, outcome="both", metrics=metrics))
        data = stratified(sample, pairs)["final"]["net"]
        self.assertEqual(data["delta"], 1.5)
        self.assertAlmostEqual(data["se"]**2, .75**2 * (1 - 2/6))
        with self.assertRaises(ValueError):
            stratified(sample[:-1], pairs)

    def test_unknown_theft_bounds_cover_all_feasible_hand_assignments(self):
        b = Bounds()
        b.credit("red", {"wood": 1, "ore": 2})
        b.credit("blue", {"wood": 1, "ore": 1})
        worlds = {(1, 2, 1, 1)}
        for victim, thief in ((0, 1), (0, 1), (1, 0), (1, 0)):
            colors = ("red", "blue")
            b.apply(dict(type="resourceStolen", player=colors[thief], target=colors[victim]))
            possibilities = set()
            for prior in worlds:
                for r in range(2):
                    cards = list(prior)
                    if cards[2 * victim + r] > 0:
                        cards[2 * victim + r] -= 1
                        cards[2 * thief + r] += 1
                        possibilities.add(tuple(cards))
            self.assertTrue(possibilities)
            for cards in possibilities:
                for j, color in enumerate(colors):
                    for r, resource in enumerate(("wood", "ore")):
                        self.assertLessEqual(b.lo[color][resource], cards[2 * j + r])
                        self.assertGreaterEqual(b.hi[color][resource], cards[2 * j + r])
            worlds = possibilities

    def test_private_theft_is_an_interval_until_public_evidence(self):
        b = Bounds()
        b.credit("red", {"wood": 1, "ore": 1})
        b.apply(dict(type="resourceStolen", player="blue", target="red"))
        self.assertEqual(b.n, {"red": 1, "blue": 1})
        for c in ("red", "blue"):
            self.assertEqual(b.lo[c]["ore"], 0)
            self.assertEqual(b.hi[c]["ore"], 1)
        b.apply(dict(type="tradeProposed", player="blue", tradeId=1, offering={"wood": 1},
                     requesting={"ore": 1}))
        self.assertEqual(b.hi["blue"]["ore"], 0)
        b.apply(dict(type="tradeAccepted", player="red", tradeId=1))
        self.assertEqual(b.lo["red"]["ore"], 1)
        b.apply(dict(type="monopolyPlayed", player="blue", resource="ore", collected={"red": 1}))
        self.assertEqual(b.lo["blue"], Counter(wood=1, ore=1))
        self.assertEqual(b.n["red"], 0)

    def test_active_partner_needs_third_ore_in_both_trade_directions(self):
        for actor in ("red", "blue"):
            doc = example(actor)
            flow = trace_flow(doc)
            self.assertEqual(flow["partner_active"], 1)
            self.assertEqual(flow["partner_short_cityBuilt"], 1)
            self.assertEqual(flow["net"], 0)
            self.assertEqual(flow["held"], 1)
            self.assertEqual(flow["hero_spend"], 0)
            doc["result"]["hero"] = "red"
            other = trace_flow(doc)
            self.assertEqual(other["hero_short_cityBuilt"], 1)
            self.assertEqual(other["spent"], 5)
            self.assertEqual(other["held"], 0)

    def test_chatter_ignored_but_new_funding_stops_attribution(self):
        log = example()["events"]
        rich = Counter(ore=3, wheat=2)
        log.insert(4, dict(type="tradeRejected", tradeId=9))
        self.assertEqual(next_spend(log, 3, "red", rich), ("cityBuilt", False))
        log.insert(5, dict(type="yearOfPlentyPlayed", player="red", resources=["ore", "wood"]))
        self.assertEqual(next_spend(log, 3, "red", Counter()), (None, False))

    def test_chatter_and_material_changes_are_distinct(self):
        a = example()
        b = example("blue")
        b["events"].insert(3, dict(type="tradeRejected", player="blue", tradeId=12))
        self.assertIsNone(first_effect(a, b, "blue"))
        b["events"][4]["requesting"] = {"brick": 1}
        self.assertTrue(first_effect(a, b, "blue")["hero_deal"])

    def test_fork_must_start_from_same_observation(self):
        a = dict(result={"hero": "blue", "seed": 10}, events=[], frames=[frame("rejectTrade")])
        b = deepcopy(a)
        self.assertIsNone(first_change(a, b))
        b["frames"][0]["move"] = dict(type="proposeTrade", counterTo=1)
        self.assertEqual(first_change(a, b)["label"], "rejectTrade -> counter")
        b["frames"][0]["hand"] = {"wheat": 1}
        with self.assertRaises(ValueError):
            first_change(a, b)

    def test_shadow_orientation_is_auction_then_sites(self):
        observed = frame("rejectTrade")
        observed["shadow"] = frame("acceptTrade")
        doc = dict(result=dict(candidate="v2sites"), frames=[observed])
        stats = shadow_stats(doc)
        self.assertEqual(stats["choice_acceptTrade -> rejectTrade"], 1)
        self.assertEqual(stats["changed_reply"], 1)

    def test_quote_margin_tracks_actual_payer(self):
        f = dict(trades=[dict(tradeId=1, proposer="blue", offering={"ore": 2}, requesting={"wood": 1}),
                         dict(tradeId=2, proposer="red", offering={"ore": 1}, requesting={"wood": 1})])
        confirm = dict(type="confirmTrade", tradeId=1)
        self.assertEqual(confirmation_margin(f, confirm, "blue"), -1)
        self.assertEqual(confirmation_margin(f, confirm, "red"), 1)
        self.assertEqual(confirmation_margin(f, dict(confirm, tradeId=2), "red"), 0)
        self.assertIsNone(confirmation_margin(f, dict(type="cancelTrade"), "red"))

    def test_audit_rejects_mismatched_hero_cards(self):
        doc = example()
        doc["frames"] = [dict(frame("acceptTrade"), at=3, hand={"sheep": 1},
                              players={"red": [5], "blue": [1]})]
        with self.assertRaises(ValueError):
            trace_flow(doc)
