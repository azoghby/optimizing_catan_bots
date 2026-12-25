"""Chronological intervention and board-level split checks for ranked replays."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from evaluations.r_ranked_pairs import (
    ARCHIVE, FIELDS, THROUGH, TRAIN, VALIDATION, canonical_board, grouped, public_prefix, report, schedule,
)


def replay(i, seat=1):
    order = ["red", "white", "orange", "blue"]
    events = []
    for n, c in enumerate(order + order[::-1]):
        events.append(dict(type="setupSettlementPlaced", player=c, vertex=n))
        if n >= 4:
            events.append(dict(type="setupResourcesGranted", player=c, resources={"ore": n}))
        events.append(dict(type="setupRoadPlaced", player=c, vertices=[n, n+1]))
    return dict(status="completed", gameId=f"{i:016x}", completedAt=str(i),
                players=[dict(color=c, name="CatanOfflineExpert" if seat == j else c)
                         for j, c in enumerate(order)],
                turnOrder=order, events=events, board={"tiles": [i]},
                config=dict(diceMode="random", victoryPoints=10))


class RankedPairTest(TestCase):
    def test_every_seat_stops_before_its_own_return(self):
        for seat in range(4):
            doc = replay(1, seat)
            data = public_prefix(doc)
            self.assertEqual(set(data), {"order", "seat", "board", "config", "prefix"})
            self.assertEqual(len(data["prefix"]), 2*(7-seat))
            self.assertEqual([c for c, _ in data["prefix"][::2]],
                             (doc["turnOrder"] + doc["turnOrder"][::-1])[:7-seat])
            self.assertEqual(sum(c == data["order"][seat] for c, _ in data["prefix"]), 2)

    def test_suffix_and_setup_resources_cannot_change_the_prefix(self):
        doc = replay(1, 2)
        prior = public_prefix(doc)
        altered = deepcopy(doc)
        altered["events"] = [e for e in altered["events"][:11]
                             if e["type"] != "setupResourcesGranted"]
        altered["events"].append({"type": "future", "player": "private"})
        altered["winnerBotId"] = "different"
        self.assertEqual(prior, public_prefix(altered))

    def test_malformed_drafts_are_rejected(self):
        for choice in ("seat", "board", "short"):
            bad = replay(1)
            if choice == "seat":
                bad["events"][0]["player"] = "orange"
            if choice == "board":
                bad["board"]["roads"] = [7]
            if choice == "short":
                bad["events"] = bad["events"][:3]
            with self.assertRaises(ValueError):
                public_prefix(bad)

    def test_repeated_seeds_are_grouped_per_board(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for i in range(1, 5):
                doc = replay(i)
                (root / (doc["gameId"] + ".json")).write_text(json.dumps(doc))
            rows = [r for r, _ in schedule(root, "3", "1", "2", 100, 2)]
            self.assertEqual(len(rows), 24)
            self.assertEqual(len({r["seed"] for r in rows}), 24)
            self.assertEqual(len({(r["fold"], r["id"]) for r in rows}), 3)
            self.assertEqual({r["fold"] for r in rows}, {"train", "validation", "test"})
            self.assertEqual(Counter(r["field"] for r in rows), dict.fromkeys(FIELDS, 6))
            later = [r for r, _ in schedule(root, "4", "1", "2", 100, 2, after="3")]
            self.assertEqual(len(later), 8)
            self.assertEqual({r["fold"] for r in later}, {"test"})
            for key in ("seed", "id", "board_key"):
                self.assertTrue({r[key] for r in rows}.isdisjoint({r[key] for r in later}))
            with self.assertRaises(ValueError):
                list(schedule(root, "4", "1", "2", 100, 2, after="2.5"))
            doc = replay(5)
            doc.update(completedAt="2", board=replay(1)["board"])
            (root / (doc["gameId"] + ".json")).write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                list(schedule(root, "3", "1", "2", 100, 2))

    def test_reordered_tiles_and_ports_cannot_cross_folds(self):
        x = dict(tiles=[1, 3], ports=[dict(vertices=[2, 3]), dict(vertices=[5, 6])])
        y = dict(tiles=[3, 1], ports=[dict(vertices=[6, 5]), dict(vertices=[2, 3])])
        self.assertEqual(canonical_board(x), canonical_board(y))

    def test_repetitions_are_one_observation(self):
        rows = [dict(seed=i, id="board", board_key="k", repeat=0, date="1", field=f,
                     seat=1, selector="rule", fold="train", a=3, b=2, first=8,
                     x_a={"pips": 11}, x_b={"pips": 10}, winner_a=int(i == 0),
                     winner_b=int(i > 0), delta=1 if i > 0 else -1)
                for i, f in enumerate(FIELDS)]
        result, = grouped(rows, 1)
        self.assertEqual((result["n"], result["rate_a"], result["mean_delta"]), (4, .25, .5))
        with self.assertRaises(ValueError):
            list(grouped(rows[:-1], 1))
        for patch in (dict(fold="validation"), dict(seed=1), dict(delta=1),
                      dict(field=FIELDS[-1]), dict(a=8)):
            with self.assertRaises(ValueError):
                list(grouped([dict(rows[0], **patch), *rows[1:]], 1))

    def test_frozen_rule_preserves_control_at_the_switching_threshold(self):
        board = dict(id="first", fold="validation", n=8, x_a={"pips": 20}, x_b={"pips": 21},
                     rate_a=.5, rate_b=.75)
        self.assertEqual(report([board], {"pips": .025})["model"], 4)
        self.assertEqual(report([board], {"pips": .026})["model"], 6)
        with self.assertRaises(ValueError):
            report([board, dict(board, id="second", fold="train")], {"pips": .026})
        with self.assertRaises(ValueError):
            report([board], {"wrong": 10})

    @skipUnless((ARCHIVE / "ef9f1723c4f74b12.json").exists(), "Optional ranked fixtures absent")
    def test_first_24_ranked_games_exclude_departure(self):
        rows = [r for r, _ in schedule(ARCHIVE, THROUGH, TRAIN, VALIDATION, 96800000, 1)]
        self.assertEqual(len(rows), 92)
        self.assertEqual(Counter(r["fold"] for r in rows), {"train": 60, "validation": 16, "test": 16})
        self.assertFalse(any(r["id"] == "7a90a76712434467" for r in rows))
