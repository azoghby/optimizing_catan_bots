"""Offline tests of rconvert with seat-filtered local OpenHex prompts."""

import argparse
from collections import Counter
from copy import deepcopy
from random import Random
from time import perf_counter

from catanatron import state_functions as sf
from openhex import GameState, OpenHexEngine, from_json
from openhex.types import STANDARD_DEV_DECK

from .goal_rconvert import Candidate
from .goal_rfinish import finish
from .goal_v2win import secure
from .hexbridge import local
from .r_position import Incompatible, _cards, _resources
from .v2stress import BASE, ROOT, read_trace


def restore(board, view, events, seed, *, simulator_history=False):
    """Reconstruct a reference state from a filtered view, no opponent labels."""
    rng = Random(seed)
    hero = view["currentPlayer"]
    state = deepcopy(view)
    raw = state["board"]
    raw["tiles"] = deepcopy(board["tiles"])
    raw["ports"] = deepcopy(board["ports"])
    raw["robber"] = raw.pop("robberHex")
    for tile in raw["tiles"]:
        tile["location"] = tile.pop("hex")
    for link in raw["ports"] + raw.get("roads", []):
        link["vertices"] = link.pop("edge")
    history = [dict(e) for e in events]
    hands = _resources(history, rng)
    for _ in range(512):
        try:
            _cards(history, hero, rng)
            break
        except Incompatible:
            continue
    else:
        raise Incompatible("Could not assign development histories")

    remaining = Counter({face.value: n for face, n in STANDARD_DEV_DECK.items()})
    for p in state["players"]:
        owner = p["color"]
        draws = Counter(e["card"] for e in history if e.get("player") == owner and e["type"] == "devCardBought")
        remaining.subtract(draws)
        draws.subtract(p["playedDevCards"])
        if owner == hero:
            if Counter(p["hand"]) != hands[owner] or Counter(p["devCards"]) != draws:
                raise ValueError("Observer mismatch")
        else:
            if sum(draws.values()) != p["devCardCount"] or sum(hands[owner].values()) != p["handSize"]:
                raise ValueError("Public count mismatch")
            p.update(hand=dict(+hands[owner]), devCards=dict(+draws))
    if min(remaining.values()) < 0 or sum(remaining.values()) != state["devCardDeck"]["remaining"]:
        raise ValueError("Deck mismatch")
    state["devCardDeck"] = dict(remaining)
    restored = from_json(state, GameState)
    if filtered(restored, hero) != view:
        raise ValueError("Restoring hidden information changed the public position")
    # A full history may only be consumed by the simulator and must be
    # filtered separately before handing any event to a seat.
    return (restored, history) if simulator_history else restored


def filtered(state, hero):
    return local.convert_state_field_names(local.strip_static_board(
        local.filter_state_for_player(local.to_json(state), hero)))


class Prompt(Exception):
    def __init__(self, move):
        self.move = move


class Probe(Candidate):
    """Classify the exact action menu without evaluating the fallback policy."""

    def observe_openhex(self, game, events):
        pass

    def decide(self, game, actions):
        s = game.state
        gap = 10 - sf.get_actual_victory_points(s, self.color)
        if self.color == s.colors[s.current_turn_index] and 1 <= gap <= 4:
            if self.detector(s, self.color, actions, gap):
                raise Prompt("new")
            if secure(self, game, actions):
                raise Prompt("old")
        raise Prompt(None)


def status(board, view, events, short=False, *, finder=finish):
    class Inspect(Probe):
        detector = staticmethod(finder)

    inspector = local.Seat(board, "expert")
    inspector.policy = Inspect
    try:
        inspector.decide(view, view["currentPlayer"], events, allow_offers=not short)
    except Prompt as exc:
        return exc.move


def route(board, state, prefix, policy=Candidate, *, short=False, finder=finish):
    """Recreate the acting API seat after every action and run the reference rules."""
    engine = OpenHexEngine(Random(758))
    hero = state.current_player.value
    events = list(prefix)
    path = []
    for _ in range(24):
        view = filtered(state, hero)
        proof = status(board, view, events, short, finder=finder)
        actor = local.Seat(board, "expert")
        actor.policy = policy
        move = actor.decide(view, hero, events, allow_offers=not short)
        path.append((proof, move))
        if move["type"] in ("proposeTrade", "buyDevCard", "endTurn", "rollDice"):
            return "uncertain", path
        action = local._action_from_json(dict(local.normalize_action_fields(move), player=hero))
        response = engine.execute_action(state, action)
        if not response.success:
            return f"invalid {response.error}", path
        state = response.state
        for event in response.events:
            events.append(local.convert_event_field_names(
                local.filter_event_for_player(local.to_json(event), hero)))
        if state.winner:
            return "won" if state.winner.value == hero else "rival", path
    return "limit", path


def eligible(view, hero):
    if view["currentPlayer"] != hero or view["isSetupPhase"]:
        return False
    if (view.get("pendingAction") or {}).get("type") not in (None, "rollDice", "placeFreeRoad"):
        return False
    points = next(p["devCards"].get("victoryPoint", 0) for p in view["players"] if p["color"] == hero)
    for kinds, gain in (("cities", 2), ("settlements", 1)):
        points += sum(gain for x in view["board"].get(kinds, ()) if x["player"] == hero)
    points += 2 * int(view["longestRoadPlayer"] == hero) + 2 * int(view["largestArmyPlayer"] == hero)
    return 6 <= points < 10


def audit(start=0, count=200, *, policy=Candidate, finder=finish):
    stats = Counter()
    begin = perf_counter()
    for i in range(start, start + count):
        board, frames, summary = read_trace(ROOT / f"{BASE + i}.jsonl.gz")
        events = []
        for j, frame in enumerate(frames):
            events.extend(frame["delta"])
            view = frame["state"]
            if not eligible(view, frame["hero"]):
                continue
            stats["eligible"] += 1
            if status(board, view, events, finder=finder) != "new":
                continue
            stats["roots"] += 1
            try:
                state = restore(board, view, events, BASE + i)
            except Incompatible as exc:
                stats["unresolved"] += 1
                print("unresolved", i, j, exc)
                continue
            for short in ((False, True) if view["trades"] else (False,)):
                result, path = route(board, deepcopy(state), events, policy, short=short, finder=finder)
                stats["short" if short else "normal"] += 1
                stats[result] += 1
                stats["longest"] = max(stats["longest"], len(path))
                if not short and path[0][1] != frame["results"]["sites"]["move"]:
                    stats["changed"] += 1
                if any(proof is None for proof, move in path):
                    stats["fallback"] += 1
                    print("fallback", i, j, short, path, flush=True)
                if result != "won":
                    print("failure", i, j, short, result, path, flush=True)
        stats["games"] += 1
        if stats["games"] % 20 == 0:
            print(stats, round(perf_counter() - begin, 1), flush=True)
    return stats


def adversarial(start=0, count=200, variants=32, *, policy=Candidate, finder=finish):
    """Stress legal execution after injecting cards into actual late boards.

    Do not interpret these deliberately artificial holdings as self-play or
    game outcomes. The replay prefix may cease to explain a modified hand.
    """
    from openhex import DevCard as D, Resource

    recipes = (
        (3, 3, 0, 0, 0), (2, 2, 1, 1, 0), (2, 2, 2, 2, 0), (0, 0, 0, 4, 6),
        (1, 1, 1, 3, 3), (1, 1, 1, 1, 0), (2, 2, 0, 2, 3), (1, 1, 0, 2, 3),
    )
    stats = Counter()
    begin = perf_counter()
    for i in range(start, start + count):
        rng = Random(2610000 + i)
        board, frames, _ = read_trace(ROOT / f"{BASE + i}.jsonl.gz")
        events = []
        turns = set()
        samples = []
        for j, frame in enumerate(frames):
            events.extend(frame["delta"])
            view = frame["state"]
            if (not eligible(view, frame["hero"]) or view["trades"] or view["pendingAction"]
                    or view["playedDevCardThisTurn"] or view["turnNumber"] in turns):
                continue
            turns.add(view["turnNumber"])
            samples.append((j, view, events.copy()))
        for j, view, prefix in samples[-3:]:
            try:
                actual = restore(board, view, prefix, BASE + i)
            except Incompatible as exc:
                stats["unresolved"] += 1
                print("unresolved", i, j, exc)
                continue
            stats["boards"] += 1
            for t in range(variants):
                state = deepcopy(actual)
                owner = state.current_player
                seat = state.get_player(owner)
                card = (D.YEAR_OF_PLENTY, D.MONOPOLY, D.ROAD_BUILDING, D.KNIGHT, None)[t % 5]
                if card and state.dev_card_deck.get(card, 0) and not seat.dev_cards.get(card, 0):
                    state.dev_card_deck[card] -= 1
                    seat.dev_cards[card] = 1
                cards = list(recipes[t % len(recipes)])
                if t % 3 == 1:
                    for _ in range(2):
                        cards[rng.choice([k for k, n in enumerate(cards) if n])] -= 1
                if t % 3 == 2:
                    cards[rng.randrange(5)] += rng.randrange(2, 9)
                for resource, n in zip(Resource, cards, strict=True):
                    total = state.bank.get(resource, 0) + seat.hand.get(resource, 0)
                    seat.hand[resource] = min(total, n)
                    state.bank[resource] = total - seat.hand[resource]
                stats["positions"] += 1
                current = filtered(state, owner.value)
                if status(board, current, prefix, finder=finder) != "new":
                    continue
                stats["roots"] += 1
                result, path = route(board, state, prefix, policy, finder=finder)
                stats[result] += 1
                stats["longest"] = max(stats["longest"], len(path))
                if any(proof is None for proof, move in path):
                    stats["fallback"] += 1
                    if stats["fallback"] <= 8:
                        print("fallback", i, j, t, path, flush=True)
                if result != "won":
                    print("failure", i, j, t, result, path, flush=True)
        stats["games"] += 1
        if stats["games"] % 10 == 0:
            print(stats, round(perf_counter() - begin, 1), flush=True)
    return stats


def four_road_counterexample(seed=98395014, *, short=True):
    """One selected diagnostic on a legal fork. Never count as a new trial."""
    from unittest.mock import patch
    from .goal_rproof import Candidate as Safe
    from .goal_v2sites import Candidate as Sites
    from .v2field import field_for

    board, frames, _ = read_trace(ROOT / f"{BASE + 155}.jsonl.gz")
    view = frames[317]["state"]
    prefix = [e for frame in frames[:318] for e in frame["delta"]]
    state, hidden = restore(board, view, prefix, BASE + 155, simulator_history=True)
    hero = state.current_player.value

    def step(kind, rng):
        action = local._action_from_json(dict(type=kind, player=state.current_player.value))
        response = OpenHexEngine(Random(rng)).execute_action(state, action)
        if not response.success:
            raise ValueError(response.error)
        hidden.extend(local.convert_event_field_names(local.to_json(e)) for e in response.events)
        return response.state

    # Four passes between Orange's rolls at turns 56 and 60. The seeds
    # generate rolls 3, 8, 6, 3, 9 through the unmodified reference engine.
    for i, rng in enumerate((15, 0, 6, 15, 9)):
        if i:
            state = step("endTurn", 140)
        state = step("rollDice", rng)
    if state.current_player.value != hero or state.turn_number != 60:
        raise ValueError("Unexpected branch seat or turn")

    def run(policy):
        prefixes = {
            c.value: [local.filter_event_for_player(event, c.value) for event in hidden]
            for c in state.turn_order
        }
        if prefixes[hero][:len(prefix)] != prefix:
            raise ValueError("Reconstruction changed the acting seat's history")

        class Resume(local.Seat):
            def decide(self, current, name, events, **options):
                if name in prefixes:
                    events[:0] = prefixes.pop(name)
                if short and name == hero and current["turnNumber"] == 60:
                    options["allow_offers"] = False
                return super().decide(current, name, events, **options)

        seat = state.turn_order.index(state.current_player)
        with patch.object(local, "Seat", Resume):
            row = local.run(seed, "expert", seat, initial=deepcopy(state), matched=True,
                            hero_policy=policy, rival_policy=field_for(seed, seat), action_limit=4000)
        return {k: row[k] for k in ("seed", "hero", "winner", "turns", "actions")}

    return {policy.LABEL: run(policy) for policy in (Sites, Candidate, Safe)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--variants", type=int, default=0,
                        help="Run injected-hand execution checks per late board instead of original prompts")
    parser.add_argument("--rproof", action="store_true", help="Audit the isolated split-budget successor")
    parser.add_argument("--counterexample", action="store_true", help="Replay the selected four-road loss")
    args = parser.parse_args()
    if args.counterexample:
        print(four_road_counterexample())
        raise SystemExit
    kwargs = {}
    if args.rproof:
        from . import goal_rproof
        kwargs = dict(policy=goal_rproof.Candidate, finder=goal_rproof.finish)
    print(adversarial(args.start, args.count, args.variants, **kwargs) if args.variants
          else audit(args.start, args.count, **kwargs))
