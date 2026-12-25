"""Prefix privacy, conservation and first-decision parity for local OpenHex forks."""

import json
from copy import deepcopy
from pathlib import Path
from random import Random
import unittest

from evaluations.r_position import Incompatible, _resources, histories, post_production, sample_prefix

ROOT = Path(__file__).resolve().parents[1] / ".local/ladder/live2/replays"
CASE = ROOT / "7f327bb4b00c4b2d.json"


class ResourceConstraints(unittest.TestCase):
    def test_merged_hidden_histories_keep_a_compatible_reverse_transfer(self):
        events = [
            dict(type="resourcesProduced", production={"blue": {"brick": 1, "wood": 1}}),
            dict(type="resourceStolen", player="red", target="blue"),
            dict(type="resourceStolen", player="blue", target="red"),
            dict(type="roadBuilt", player="blue"),
        ]
        support = set()
        for seed in range(24):
            trial = deepcopy(events)
            hands = _resources(trial, Random(seed))
            self.assertEqual(trial[1]["resource"], trial[2]["resource"])
            self.assertFalse(sum(hands["blue"].values()) or sum(hands["red"].values()))
            support.add(trial[1]["resource"])
        self.assertEqual(support, {"brick", "wood"})

    def test_legal_price_filters_an_unknown_theft(self):
        events = [
            dict(type="resourcesProduced", production={"blue": {"brick": 1, "wood": 1}}),
            dict(type="resourceStolen", player="red", target="blue"),
            dict(type="tradeProposed", player="blue", tradeId=1,
                 offering={"wood": 1}, requesting={"sheep": 1}),
        ]
        _resources(events, Random(42))
        self.assertEqual(events[1]["resource"], "brick")

    def test_reject_unfunded_public_offer(self):
        with self.assertRaises(Incompatible):
            _resources([dict(type="tradeProposed", player="red", tradeId=1,
                             offering={"wood": 1}, requesting={"sheep": 1})])

    def test_zero_haul_can_omit_empty_collection(self):
        events = [dict(type="setupResourcesGranted", player="blue", resources={"ore": 1}),
                  dict(type="monopolyPlayed", player="red", resource="wood")]
        self.assertEqual(_resources(events)["blue"]["ore"], 1)

    def test_reject_wrong_monopoly_haul(self):
        with self.assertRaises(Incompatible):
            _resources([dict(type="resourcesProduced", production={"blue": {"wood": 1}}),
                        dict(type="monopolyPlayed", player="red", resource="wood", collected={})])


@unittest.skipUnless(CASE.exists(), "Optional local completed replay missing")
class ObservedPosition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from evaluations.hexbridge import local
        except ModuleNotFoundError as exc:
            if exc.name == "openhex":
                raise unittest.SkipTest("Optional local OpenHex reference engine missing")
            raise
        cls.ref = local
        cls.doc = json.loads(CASE.read_text())
        cls.stop = 1048

    def test_reject_nonproduction_and_departure(self):
        with self.assertRaises(ValueError):
            post_production(self.doc, self.stop - 1)
        other = deepcopy(self.doc)
        other["events"][0] = {"type": "playerLeft"}
        with self.assertRaises(ValueError):
            post_production(other, self.stop)

    def test_sampling_never_uses_hidden_labels_or_future_actions(self):
        other = deepcopy(self.doc)
        other["events"] = other["events"][:self.stop] + [{"type": "invalid"}]
        for event in other["events"]:
            if event["type"] == "devCardBought" and event["player"] != "blue":
                event["card"] = "invalid"
            elif event["type"] == "resourceStolen" and "blue" not in (event["player"], event["target"]):
                event["resource"] = "invalid"
        self.assertEqual(sample_prefix(other, self.stop, 39), sample_prefix(self.doc, self.stop, 39))
        with self.assertRaises(Incompatible):
            sample_prefix(other, self.stop, 39, attempts=0)

    def test_same_public_state_legal_plays_and_known_first_action(self):
        from evaluations.goal_v2sites import Candidate as Sites
        from openhex.types import STANDARD_DEV_DECK, Resource
        from evaluations.goal_rshield import Candidate as Shield

        def view(state):
            public = self.ref.filter_state_for_player(self.ref.to_json(state), "blue")
            return self.ref.convert_state_field_names(public)

        original = post_production(self.doc, self.stop)
        reference = view(original)
        expected = histories(self.doc, self.stop)["blue"]
        assignments = set()
        for seed in (81, 82, 83, 84):
            prefix = sample_prefix(self.doc, self.stop, seed)
            state = post_production(prefix, self.stop)
            observed = histories(prefix, self.stop)["blue"]
            self.assertEqual(observed, expected)
            self.assertEqual(view(state), reference)
            assignments.add(tuple(e.get("card") for e in prefix["events"] if e["type"] == "devCardBought"))
            for r in Resource:
                self.assertEqual(state.bank[r] + sum(p.hand.get(r, 0) for p in state.players), 19)
            for card, count in STANDARD_DEV_DECK.items():
                used = sum(p.played_dev_cards.get(card, 0) + p.dev_cards.get(card, 0) for p in state.players)
                self.assertEqual(state.dev_card_deck[card] + used, count)
            for policy, action in ((Sites, "buyDevCard"), (Shield, "buildCity")):
                seat = self.ref.Seat(reference["board"], "expert")
                seat.policy = policy
                self.assertEqual(seat.decide(view(state), "blue", observed)["type"], action)
        self.assertGreater(len(assignments), 1)
