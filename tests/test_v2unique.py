"""Behavioral controls and optional offline diagnostics for the counter guard."""
from collections import Counter
from copy import copy
from itertools import combinations_with_replacement
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch

from catanatron.models.enums import Action, ActionType as T

from evaluations.goal_v2sites import Candidate as Sites
from evaluations.goal_v2unique import Candidate, repeated_price
from evaluations.hexbridge.agent import Seat
from evaluations.hexbridge.position import Geometry, terms
from . import test_v2privacy as privacy
from .test_trades import opening


def serial(seed, seat, field):
    """Compare full seat outputs once per prompt. No ranked client is involved."""
    from bots.practice import Normal
    from evaluations.goal_arena import Mixed
    from evaluations.hexbridge import local
    from evaluations.v2field import field_for

    counts = Counter()

    class PairSeat(Seat):
        def decide(self, view, hero, events, **kw):
            if self.policy != Candidate:
                return super().decide(view, hero, events, **kw)
            if not hasattr(self, "baseline"):
                self.baseline = copy(self)
                self.baseline.policy = Sites
                self.baseline.search_stats = Counter()
            move = super().decide(view, hero, events, **kw)
            control = Seat.decide(self.baseline, view, hero, events, **kw)
            if move != control or self.target != self.baseline.target:
                raise AssertionError((seed, hero, len(events), move, control))
            counts["actions"] += 1
            if view["trades"] and view["currentPlayer"] != hero:
                counts["replies"] += 1
            if move.get("counterTo") is not None:
                counts["counters"] += 1
            return move

    rival = {"normal": Normal, "mixed": Mixed, "transfer": field_for(seed, seat)}[field]
    with patch.object(local, "Seat", PairSeat):
        local.run(seed, "expert", seat, hero_policy=Candidate, rival_policy=rival,
                  matched=True, action_limit=6000)
    return counts


def serial_sample():
    totals = Counter()
    for i in range(12):
        field = ("normal", "mixed", "transfer")[i // 4]
        counts = serial(98420000 + i, i % 4, field)
        print(i, field, counts, flush=True)
        totals.update(counts)
    return totals


class Unique(TestCase):
    def test_overlap_rejects_repeat_and_keeps_first_bid(self):
        self.assertEqual(privacy.overlapping(True, 0), privacy.overlapping(True, 1))
        for second in (True, False):
            for attempts in range(3):
                original = privacy.overlapping(second, attempts)
                with patch.object(privacy, "Sites", Candidate):
                    new = privacy.overlapping(second, attempts)
                if second and attempts == 1:
                    self.assertEqual(new, dict(type="rejectTrade", tradeId=1))
                else:
                    self.assertEqual(original, new)

    @skipUnless(privacy.oh, "OpenHex reference engine unavailable")
    def test_reference_engine_overlapping_offers(self):
        import openhex as oh
        from openhex.state import DiceResult
        from openhex.json_codec import (
            _action_from_json, convert_state_field_names, normalize_action_fields, strip_static_board,
        )
        from services.hidden_info import filter_state_for_player

        engine = oh.OpenHexEngine()
        state = oh.GameState.new_game(oh.GameConfig(), oh.generate_standard_board(1),
                                      list(oh.PlayerColor))
        state.is_setup_phase, state.pending_action, state.dice = False, None, DiceResult(3, 5)
        active, hero, *_ = state.turn_order
        state.current_player = active
        # Minimal synthetic inventory, then only reference-engine transitions.
        payout = {active.value: {"sheep": 2, "ore": 2}, hero.value: {"wheat": 2}}
        events = [dict(type="resourcesProduced", production=payout)]
        for player in (active, hero):
            for name, count in payout[player.value].items():
                resource = oh.Resource(name)
                state.get_player(player).hand[resource] = count
                state.bank[resource] -= count

        def send(actor, move):
            nonlocal state
            action = _action_from_json(dict(normalize_action_fields(move), player=actor.value))
            result = engine.execute_action(state, action)
            self.assertTrue(result.success, result.error)
            state = result.state
            events.extend(map(oh.to_json, result.events))

        def choose(policy):
            view = filter_state_for_player(oh.to_json(state), hero.value)
            seat = Seat(convert_state_field_names(view)["board"], "expert")
            seat.policy = policy
            return seat.decide(convert_state_field_names(strip_static_board(view)), hero.value, events)

        for resource in ("ore", "sheep"):
            send(active, dict(type="proposeTrade", offering={resource: 1}, requesting={"wheat": 2}))
        first = choose(Sites)
        self.assertEqual(first["counterTo"], 1)
        self.assertEqual(choose(Candidate), first)
        send(hero, first)
        send(active, dict(type="rejectTrade", tradeId=3))
        self.assertEqual(market(events)["window"], 1)
        self.assertEqual(choose(Sites), first)
        different = choose(Candidate)
        self.assertEqual(different, dict(type="rejectTrade", tradeId=1))
        send(hero, different)
        self.assertNotEqual(choose(Candidate)["type"], "proposeTrade")

    def test_exact_price_and_turn_boundaries(self):
        quote = dict(type="tradeProposed", player="blue", tradeId=5, counterTo=3,
                     offering={"brick": 1}, requesting={"ore": 1, "sheep": 1})
        price = terms(quote)
        refusal = dict(type="tradeRejected", player="orange", tradeId=5)
        history = [quote, refusal]
        self.assertTrue(repeated_price(history, "blue", price))
        self.assertTrue(repeated_price([dict(quote, counterTo=0), refusal], "blue", price))
        self.assertFalse(repeated_price(history, "orange", price))
        self.assertFalse(repeated_price(history, "blue", price[5:] + price[:5]))
        self.assertFalse(repeated_price([dict(quote, counterTo=None), refusal], "blue", price))
        self.assertFalse(repeated_price([dict(quote, requesting={"ore": 2}), refusal], "blue", price))
        self.assertFalse(repeated_price([*history, dict(type="turnEnded")], "blue", price))
        self.assertFalse(repeated_price([quote, dict(refusal, tradeId=6)], "blue", price))
        self.assertFalse(repeated_price([quote, dict(type="tradeExecuted", tradeId=5)], "blue", price))
        self.assertFalse(repeated_price([quote, dict(type="tradeCancelled", tradeId=5,
                                                    reason="currentPlayerMoved")], "blue", price))

    def test_every_single_card_counter_price(self):
        # Bargain pays one card for one or two. Test every pair of legal
        # disjoint prices, including two cards of the same resource.
        resources = ("wood", "brick", "sheep", "wheat", "ore")
        quotes = [dict(type="tradeProposed", player="blue", counterTo=1, tradeId=2,
                       offering={give: 1}, requesting=dict(Counter(take)))
                  for give in resources for size in (1, 2)
                  for take in combinations_with_replacement(resources, size) if give not in take]
        self.assertEqual(len(quotes), 70)
        prices = list(map(terms, quotes))
        for i, quote in enumerate(quotes):
            evidence = [quote, dict(type="tradeRejected", tradeId=2)]
            filtered = [j for j, price in enumerate(prices) if repeated_price(evidence, "blue", price)]
            self.assertEqual(filtered, [i])

    def test_only_suppresses_own_counters(self):
        game = opening()
        hero = game.state.colors[1]
        bot = Candidate(hero)
        quote = dict(type="tradeProposed", player=hero.name.lower(), tradeId=3, counterTo=1,
                     offering={"brick": 1}, requesting={"ore": 1})
        v = terms(quote)
        price = v[5:] + v[:5]
        counter = Action(hero, T.COUNTER_TRADE, price)
        reject = Action(hero, T.REJECT_TRADE, price)
        accept = Action(hero, T.ACCEPT_TRADE, price)
        with patch.object(Sites, "decide", return_value=counter):
            self.assertEqual(bot.decide(game, [reject]), counter)
            bot._messages = [quote, dict(type="tradeRejected", tradeId=3)]
            self.assertEqual(bot.decide(game, [reject]), reject)
        with patch.object(Sites, "decide", return_value=accept):
            self.assertEqual(bot.decide(game, [accept, reject]), accept)


def market(events, leader_seats=()):
    """Count public proposals, closed prices and possible retry windows in one game."""
    counts = Counter(games=1)
    originals, counters, answered, previous, older = {}, {}, set(), {}, set()
    copies, refused, past = set(), set(), []
    attempts = Counter()
    automatic, after_move = set(), set()
    for event in events:
        kind, actor = event["type"], event.get("player")
        tid = event.get("tradeId")
        if kind == "turnEnded":
            originals.clear()
            counters.clear()
            previous.clear()
            answered.clear()
            older.clear()
            copies.clear()
            refused.clear()
            past.clear()
            attempts.clear()
            automatic.clear()
            after_move.clear()
        elif kind == "tradeProposed":
            parent = event.get("counterTo")
            if parent is None:
                counts["original"] += 1
                counts["overlap"] += bool(originals)
                originals[tid] = actor
            else:
                counts["counter"] += 1
                attempts[actor] += 1
                counts["leader_counter"] += actor in leader_seats
                if parent in originals and parent != next(reversed(originals)):
                    counts["older"] += 1
                    older.add(tid)
                key = actor, terms(event)
                if repeated_price(past, *key):
                    refused.add(tid)
                    counts["after_refusal"] += 1
                    counts["within_cap"] += attempts[actor] <= 2
                    counts["leader_after_refusal"] += actor in leader_seats
                    # Check whether the ordinary bridge already retained it.
                    projected = SimpleNamespace(action_records=[])
                    Geometry.__new__(Geometry).history(projected, past)
                    retained = any(
                        a.action_type == T.COUNTER_TRADE and
                        (a.color.name.lower(), a.value[5:] + a.value[:5]) == key
                        for a in (record.action for record in projected.action_records)
                    )
                    counts["within_cap_retained"] += attempts[actor] <= 2 and retained
                if key in previous:
                    counts["repeat"] += 1
                    copies.add(tid)
                    prior, original = previous[key]
                    if prior in automatic:
                        after_move.add(tid)
                    counts["same_original"] += original == parent
                    counts["prior_older"] += prior in older
                previous[key] = tid, parent
                counters[tid] = (actor, parent)
        elif kind in ("tradeAccepted", "tradeRejected"):
            if tid in originals:
                answered.add((actor, tid))
        elif kind == "tradeAnswerWithdrawn":
            answered.discard((actor, tid))
        elif kind in ("tradeCancelled", "tradeExecuted"):
            originals.pop(tid, None)
            if tid in counters:
                seat, parent = counters.pop(tid)
                if kind == "tradeExecuted":
                    counts["executed"] += 1
                    counts["repeat_executed"] += tid in copies
                    counts["after_move_executed"] += tid in after_move
                    counts["after_refusal_executed"] += tid in refused
                    counts["older_executed"] += tid in older
                elif event.get("reason") == "currentPlayerMoved":
                    automatic.add(tid)
                elif event.get("reason") == "allRejected" and tid in older:
                    counts["older_rejected"] += 1
                    if (parent in originals and (seat, parent) not in answered
                            and (seat, parent) not in counters.values()):
                        counts["window"] += 1
        if kind.startswith("trade"):
            past.append(event)
    for key in ("overlap", "older", "repeat", "window", "after_refusal"):
        counts["games_" + key] = int(counts[key] > 0)
    return counts


def historical_sample():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / ".local/openhex/competition"
    manifest = json.loads((root / "manifest25.json").read_text())
    leaders = {leader["bot_id"] for leader in manifest["leaders"]}
    ids = sorted({gid for leader in leaders for gid in manifest["games"][leader]})
    total = Counter()
    for gid in ids:
        doc = json.loads((root / (gid + ".json")).read_text())
        if doc["status"] == "completed" and not any(e["type"] == "playerLeft" for e in doc["events"]):
            seats = {p["color"] for p in doc["players"] if p["botId"] in leaders}
            total.update(market(doc["events"], seats))
    return total
