"""Restore a completed local OpenHex replay immediately after a production roll.

The simulator needs all hands. Policy instances receive a filtered view and
their own prefix only. No file, network or account access occurs here.
"""

from collections import Counter, defaultdict
from random import Random
from unittest.mock import patch

from .hexbridge.replay import BUILD_COSTS


def post_production(doc, stop):
    """Simulator-only restore. Observe each seat through OpenHex filtering below."""
    events = _prefix(doc, stop)
    return _restore(doc, events, events[-2])


def _restore(doc, events, roll):
    """Rebuild board, bank and hands. Does not reconstruct pending trades."""
    from openhex import DevCard, GameState, OpenHexEngine, PlayerColor, Resource
    from openhex.json_codec import _board_from_json, _config_from_json
    from openhex.state import DiceResult

    config = _config_from_json(doc["config"])
    raw = dict(doc["board"], settlements=[], roads=[], cities=[])
    order = [PlayerColor(c) for c in doc["turnOrder"]]
    state = GameState.new_game(config, _board_from_json(raw), order)
    state.pending_action = None
    state.is_setup_phase = False
    state.turn_number = 1
    hands = _resources(events)
    held = defaultdict(Counter)
    played = defaultdict(Counter)
    for event in events:
        c, kind = event.get("player"), event["type"]
        if kind in ("playerLeft", "gameWon"):
            raise ValueError("A departure or win preceded the requested position")
        if kind in ("setupSettlementPlaced", "settlementBuilt"):
            raw["settlements"].append(dict(vertex=event["vertex"], player=c))
        elif kind == "cityBuilt":
            building = dict(vertex=event["vertex"], player=c)
            raw["settlements"].remove(building)
            raw["cities"].append(building)
        elif kind in ("setupRoadPlaced", "roadBuilt", "freeRoadPlaced"):
            raw["roads"].append(dict(vertices=event["vertices"], player=c))
        elif kind == "tradeProposed":
            state.next_trade_id = max(state.next_trade_id, event["tradeId"] + 1)
        elif kind == "devCardBought":
            card = DevCard(event["card"])
            held[c][card] += 1
            state.dev_card_deck[card] -= 1
        elif kind == "largestArmyAwarded":
            state.largest_army_player = PlayerColor(c) if c else None
        elif kind == "longestRoadAwarded":
            state.longest_road_player = PlayerColor(c) if c else None
        elif kind == "turnEnded":
            state.turn_number = event["turnNumber"] + 1
            state.played_dev_card_this_turn = False
        if kind in ("knightPlayed", "robberMoved"):
            raw["robber"] = event["location"]
        if kind in ("monopolyPlayed", "knightPlayed", "roadBuildingPlayed", "yearOfPlentyPlayed"):
            face = DevCard(kind.removesuffix("Played"))
            played[c][face] += 1
            held[c][face] -= 1
            state.played_dev_card_this_turn = True

    state.board = _board_from_json(raw)
    state.current_player = PlayerColor(roll["player"])
    state.dice = DiceResult(roll["die1"], roll["die2"])
    engine = OpenHexEngine()
    for p in state.players:
        name = p.color.value
        if any(n < 0 for n in (*hands[name].values(), *held[name].values())):
            raise ValueError("Inconsistent replay holdings")
        p.hand = {Resource(key): n for key, n in hands[name].items() if n}
        p.dev_cards = dict(+held[name])
        p.played_dev_cards = dict(played[name])
        p.knights_played = played[name][DevCard.KNIGHT]
        p.longest_road_length = engine._compute_longest_road(state, p.color)
        for resource, count in p.hand.items():
            state.bank[resource] -= count
    if any(n < 0 for n in (*state.bank.values(), *state.dev_card_deck.values())):
        raise ValueError("Inconsistent replay bank")
    return state


def histories(doc, stop):
    from .hexbridge import local as ref
    return {name: [ref.convert_event_field_names(ref.filter_event_for_player(e, name))
                   for e in doc["events"][:stop]] for name in doc["turnOrder"]}


def branch(doc, stop, policy, seed, rivals, *, recorded=False):
    """Re-run one local matched continuation with a filtered prefix per seat."""
    from .hexbridge import local as ref
    if not recorded:
        doc = sample_prefix(doc, stop, seed)
    state = post_production(doc, stop)
    order = state.turn_order
    prefixes = histories(doc, stop)

    class Resume(ref.Seat):
        def decide(self, view, hero, events, **kwargs):
            if hero in prefixes:
                events[:0] = prefixes.pop(hero)
            return super().decide(view, hero, events, **kwargs)

    with patch.object(ref, "Seat", Resume):
        return ref.run(seed, "expert", order.index(state.current_player), initial=state,
                       hero_policy=policy, rival_policy=rivals, matched=True, action_limit=6000)


class Incompatible(ValueError):
    """The proposed hidden history contradicts a public event."""


def _prefix(doc, stop):
    events = doc["events"][:stop]
    if (doc["status"] != "completed" or len(events) != stop or stop < 2
            or events[-1]["type"] != "resourcesProduced" or events[-2]["type"] != "diceRolled"
            or doc["config"]["diceMode"] != "random" or len(doc["turnOrder"]) != 4
            or doc["config"]["victoryPoints"] != 10
            or any(e["type"] in ("playerLeft", "gameWon") for e in events)):
        raise ValueError("Expected a standard completed replay through a production event")
    return events


def _resources(events, rng=None):
    """Accumulate public constraints between hidden thefts, merging equal hands.

    Each segment has fixed transfers. A future payment imposes a lower bound on
    cards at its start. A Monopoly additionally reveals an exact count. Histories
    reaching the same four hands have identical future constraints. Retain their
    total probability and one weighted representative path for the simulator.
    """
    names = set()
    for event in events:
        names.update(event.get(key) for key in ("player", "target", "partner"))
        names.update(event.get("production", {}))
        names.update(event.get("collected", {}))
    names.discard(None)
    names = sorted(names)
    units = [(c, r) for c in names for r in ("wood", "brick", "sheep", "wheat", "ore")]
    offsets = {key: i for i, key in enumerate(units)}
    worlds = {(0,) * len(units): (1., ())}
    delta = [0] * len(units)
    floor, exact, bids = {}, {}, {}
    unknown = []
    observations = []

    def require(player, amounts, *, consume=False):
        for resource, n in amounts.items():
            i = offsets[player, resource]
            if n > delta[i]:
                floor[i] = max(floor.get(i, 0), n - delta[i])
            if consume:
                delta[i] -= n

    def add(player, amounts):
        for resource, n in Counter(amounts).items():
            delta[offsets[player, resource]] += n

    def advance(steal=None):
        nonlocal worlds
        merged = {}
        if steal:
            victim = offsets[steal["target"], "wood"]
            actor = offsets[steal["player"], "wood"]
        for cards, (mass, path) in worlds.items():
            if any(cards[i] < n for i, n in floor.items()) or any(cards[i] != n for i, n in exact.items()):
                continue
            for i, shift in observations:
                # Every possible allocation has the same victim hand size.
                mass *= cards[i] + shift
            end = tuple(h + change for h, change in zip(cards, delta))
            if not steal:
                merged[end] = mass, path
                continue
            available = end[victim:victim + 5]
            for r, count in enumerate(available):
                if not count:
                    continue
                after = list(end)
                after[victim + r] -= 1
                after[actor + r] += 1
                key = tuple(after)
                weight = mass * count / sum(available)
                old, representative = merged.get(key, (0., ()))
                if not old or rng.random() < weight / (old + weight):
                    representative = path + (units[victim + r][1],)
                merged[key] = old + weight, representative
        if not merged or len(merged) > 50000:
            raise Incompatible("Resource history impossible or support exceeds audit budget")
        worlds = merged
        delta[:] = [0] * len(units)
        floor.clear()
        exact.clear()
        observations.clear()

    for event in events:
        c, kind = event.get("player"), event["type"]
        if kind in BUILD_COSTS:
            require(c, Counter(BUILD_COSTS[kind]), consume=True)
        elif kind == "tradeProposed":
            require(c, event["offering"])
            bids[event["tradeId"]] = event["requesting"]
        elif kind == "tradeAccepted":
            require(c, bids[event["tradeId"]])
        elif kind in ("tradeExecuted", "bankTradeExecuted"):
            require(c, event["offering"], consume=True)
            add(c, event["requesting"])
            if kind == "tradeExecuted":
                require(event["partner"], event["requesting"], consume=True)
                add(event["partner"], event["offering"])
        elif kind == "resourceStolen":
            if not event.get("resource"):
                if rng is None:
                    raise Incompatible("A simulator hand requires a complete transfer history")
                advance(event)
                unknown.append(event)
            else:
                resource = event["resource"]
                i = offsets[event["target"], resource]
                observations.append((i, delta[i]))
                require(event["target"], {resource: 1}, consume=True)
                add(c, [resource])
        elif kind == "resourcesProduced":
            for recipient, cards in event["production"].items():
                add(recipient, cards)
        elif kind == "resourcesDiscarded":
            require(c, event["resources"], consume=True)
        elif kind in ("setupResourcesGranted", "yearOfPlentyPlayed"):
            add(c, event["resources"])
        elif kind == "monopolyPlayed":
            resource = event["resource"]
            for victim in names:
                if victim == c:
                    continue
                i = offsets[victim, resource]
                n = event.get("collected", {}).get(victim, 0)
                if exact.setdefault(i, n - delta[i]) != n - delta[i]:
                    raise Incompatible("Conflicting Monopoly hauls")
                require(victim, {resource: n}, consume=True)
                add(c, {resource: n})
    advance()
    end = (next(iter(worlds)) if len(worlds) == 1 else
           rng.choices(list(worlds), weights=[v[0] for v in worlds.values()])[0])
    for e, resource in zip(unknown, worlds[end][1], strict=True):
        e["resource"] = resource
    hands = defaultdict(Counter)
    for (c, r), n in zip(units, end):
        hands[c][r] = n
    return hands


def _cards(events, hero, rng):
    """Match each revealed play to an older draw, then shuffle remaining identities."""
    from openhex.types import STANDARD_DEV_DECK

    pool = Counter({face.value: n for face, n in STANDARD_DEV_DECK.items()})
    unknown = defaultdict(list)
    turn = 0
    for i, event in enumerate(events):
        c, kind = event.get("player"), event["type"]
        if kind == "turnEnded":
            turn += 1
        elif kind == "devCardBought":
            if c == hero:
                pool[event["card"]] -= 1
            else:
                unknown[c].append((turn, i))
        elif c != hero and kind in ("monopolyPlayed", "yearOfPlentyPlayed", "knightPlayed", "roadBuildingPlayed"):
            eligible = [slot for slot in unknown[c] if slot[0] < turn]
            if not eligible:
                raise ValueError("Public development play has no prior-turn draw")
            chosen = rng.choice(eligible)
            unknown[c].remove(chosen)
            face = kind.removesuffix("Played")
            events[chosen[1]]["card"] = face
            pool[face] -= 1
    if min(pool.values()) < 0:
        raise ValueError("Impossible development inventory")
    undealt = list(pool.elements())
    rng.shuffle(undealt)
    for slots in unknown.values():
        for _, i in slots:
            events[i]["card"] = undealt.pop()

    # Counterfactual points must not imply a win on an earlier own turn.
    points = Counter()
    army = road = None
    for event in events:
        c, kind = event.get("player"), event["type"]
        if kind in ("setupSettlementPlaced", "settlementBuilt", "cityBuilt"):
            points[c] += 1
        elif kind == "devCardBought":
            points[c] += int(event["card"] == "victoryPoint")
        elif kind == "largestArmyAwarded":
            army = c
        elif kind == "longestRoadAwarded":
            road = c
        elif kind == "turnEnded" and points[c] + 2 * (int(c == army) + int(c == road)) >= 10:
            raise Incompatible("Simulated seat would have won before the branch")


def sample_prefix(doc, stop, seed, attempts=512):
    """Sample a compatible simulator history without using hidden replay labels.

    This neutral prior checks legal public observations. It is not an estimate
    of opponents' playing styles. Fail explicitly if rejection sampling stalls.
    """
    from services.hidden_info import filter_event_for_player

    raw = _prefix(doc, stop)
    hero = raw[-2]["player"]
    events = [filter_event_for_player(e, hero) for e in raw]
    rng = Random(f"position-{seed}")
    _resources(events, rng)
    for _ in range(attempts):
        try:
            _cards(events, hero, rng)
            break
        except Incompatible:
            continue
    else:
        raise Incompatible("No compatible hidden development assignment within the attempt limit")
    return {k: doc[k] for k in ("board", "config", "turnOrder", "status")} | {"events": events}
