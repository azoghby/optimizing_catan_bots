from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from catanatron.models.enums import ActionType as T
from bots.v18 import BotPlayer, FEATURES, load_model
from bots.v18_offers import funding_terms, offer_before_purchase
from evaluations.v18_league import (ChallengerPlayer, ReferencePlayer, check_block,
                                    comparison, freeze_model, schedule)
from .test_trades import opening, set_hand, set_public_points


class LeagueTests(unittest.TestCase):
    def test_three_frozen_checkpoints_are_isolated(self):
        with TemporaryDirectory() as folder, patch.object(BotPlayer, "model_path"), \
                patch.object(ReferencePlayer, "model_path"), patch.object(ChallengerPlayer, "model_path"):
            a, b, c = (Path(folder) / name for name in ("a", "b", "c"))
            for i, path in enumerate([a, b, c]):
                path.write_text(json.dumps(dict(features=FEATURES, margin=i, weights=[[0]*len(FEATURES)])))
            digest = sha256(a.read_bytes()).hexdigest()
            with self.assertRaises(RuntimeError):
                freeze_model(a, digest, b, digest)
            freeze_model(a, digest, b, sha256(b.read_bytes()).hexdigest(),
                         c, sha256(c.read_bytes()).hexdigest())
            self.assertEqual(load_model(BotPlayer.model_path)["margin"], 0)
            self.assertEqual(load_model(ReferencePlayer.model_path)["margin"], 1)
            self.assertEqual(load_model(ChallengerPlayer.model_path)["margin"], 2)
        load_model.cache_clear()

    def test_crosses_seats_tables_and_rotates_opponents(self):
        self.assertEqual(len({schedule(i)[:2] for i in range(16)}), 16)
        self.assertEqual(len({schedule(i)[2] for i in (3, 19, 35)}), 3)

    def test_practice_table_always_faces_three_v17_bots(self):
        self.assertEqual([schedule(i, True) for i in range(16)],
                         [(0, i % 4, ("normal",)*3) for i in range(16)])

    def test_rejects_partial_overlap_across_runs(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            for name in ("pilot-12.json", "league-12.json"):
                file = path / name
                file.write_text(json.dumps({"boards": [{"seed": 12}]}))
                check_block(path, 13, 2)
                with self.assertRaises(ValueError):
                    check_block(path, 11, 2)
                file.unlink()

    def test_measures_increment_against_same_midgame(self):
        row = dict(actor="RED", winners={"v17": "RED", "v18": "BLUE", "opening": "RED"})
        self.assertEqual(comparison([row], "v18", "opening")["gained"], 1)
        self.assertEqual(comparison([row], "v17", "opening")["gained"], 0)

    def test_no_sacrifice_of_development_or_city_cards(self):
        self.assertFalse(list(funding_terms((0, 0, 1, 2, 2), [T.BUILD_CITY])))
        self.assertEqual(list(funding_terms((1, 0, 1, 2, 2), [T.BUILD_CITY])),
                         [(1, 0, 0, 0, 0, 0, 0, 0, 0, 1)])

    @patch("bots.v18_offers.predictor")
    def test_sends_only_one_fundable_offer(self, model):
        game = opening()
        seat = game.state.current_color()
        set_hand(game, seat, (1, 0, 1, 2, 2))
        set_public_points(game, seat, 4)
        buy = next(a for a in game.playable_actions if a.action_type == T.BUY_DEVELOPMENT_CARD)
        model.return_value.predict_proba.side_effect = lambda x, **kw: np.tile([.6, .1, .3], (len(x), 1))
        move = offer_before_purchase(game, buy)
        self.assertEqual(move.action_type, T.OFFER_TRADE)
        game.execute(move)
        for _ in range(3):
            game.execute(next(a for a in game.playable_actions if a.action_type == T.REJECT_TRADE))
        self.assertEqual(offer_before_purchase(game, buy), buy)
        self.assertEqual(model.call_count, 1)
