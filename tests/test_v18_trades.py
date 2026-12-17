import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from evaluations.v18_corpus import split_for_seed
from evaluations.v18_trades import BASE, PERSONAL, arrays, examples, human_games, offer_features, score, simulator

TERMS = [1, 0, 0, 0, 0, 0, 1, 0, 0, 0]
OFFER = ["BLUE", "OFFER_TRADE", TERMS]
ACCEPT = ["RED", "ACCEPT_TRADE", None]
REJECT = ["RED", "REJECT_TRADE", None]
COUNTER = ["RED", "COUNTER_TRADE", TERMS]


class TradeTests(unittest.TestCase):
    def test_no_response_leak_or_cross_seat_history(self):
        rows = list(examples([OFFER, ACCEPT, OFFER, COUNTER, ["WHITE", "REJECT_TRADE", None]]))
        self.assertEqual(rows[0][1], next(examples([OFFER, REJECT]))[1])
        self.assertEqual(rows[0][1], rows[2][1])
        self.assertEqual([r[2] for r in rows], [2, 1, 0])
        self.assertEqual(rows[1][1][len(BASE):], [1, 1, 0, 1, 1, 0, 0, 0, 1])
        self.assertEqual(len(rows[0][1]), len(BASE + PERSONAL))

    def test_serve_matches_training_in_responder_order(self):
        moves = [OFFER, ACCEPT, ["BLUE", "END_TURN", None]]
        rows = list(examples(moves + [OFFER, REJECT, ["WHITE", "COUNTER_TRADE", TERMS]]))
        self.assertEqual(offer_features(iter(moves), "BLUE", tuple(TERMS), ["WHITE", "RED"]),
                         [rows[2][1], rows[1][1]])

    def test_public_interests_expire(self):
        bid = ["RED", "OFFER_TRADE", TERMS[5:] + TERMS[:5]]
        for turns in (1, 5):
            row = next(examples([bid] + [["BLUE", "ROLL", None]] * turns + [OFFER, ACCEPT]))
            self.assertEqual(row[1][-3:-1], [1, 1] if turns == 1 else [0, 0])

    def test_invalid_sequence(self):
        for moves in ([ACCEPT], [OFFER, ACCEPT, REJECT], [OFFER, ["BLUE", "END_TURN", None], ACCEPT],
                      [["BLUE", "OFFER_TRADE", [0] * 10]]):
            with self.assertRaises(ValueError):
                list(examples(moves))

    def test_human_exports_separate_and_deduplicated(self):
        with TemporaryDirectory() as root:
            paths = []
            for i, status in enumerate(("yes", "unknown", "no", "no")):
                path = Path(root) / f"{i}.json"
                path.write_text(json.dumps(dict(format="practice-public-moves-v1", winner="BLUE",
                    red_assisted=status, moves=[OFFER, ACCEPT, ["WHITE", "COUNTER_TRADE", TERMS]])))
                paths.append(path)
            self.assertEqual(list(human_games(paths[:2])), [])
            self.assertEqual(list(human_games(paths)), [list(examples([OFFER, ACCEPT]))])

    def test_archive_ignores_local_and_test_boards(self):
        with TemporaryDirectory() as root:
            seeds = [next(i for i in range(100) if split_for_seed(i) == split)
                     for split in ("train", "validation", "test")]
            for key in [f"mixed-{i}" for i in seeds] + ["private-19"]:
                with gzip.open(Path(root) / f"{key}.json.gz", "wt") as f:
                    json.dump(dict(matched=True, records=[[OFFER, "hidden"], [REJECT, "secret"]]), f)
            self.assertEqual(dict(simulator(Path(root))),
                             {s: list(examples([OFFER, REJECT])) for s in ("train", "validation")})

    def test_equal_game_weights(self):
        games = [list(examples([OFFER, ACCEPT])), list(examples([OFFER, REJECT] * 3)), []]
        _, _, w = arrays(games)
        self.assertAlmostEqual(w[0], w[1:].sum())
        self.assertTrue(np.allclose(w.mean(), 1))
        self.assertEqual(score(games, {})["games_with_responses"], 2)
        self.assertEqual(score([[]], {})["responses"], 0)
