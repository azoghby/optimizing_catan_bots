"""Opt-in OpenHex resource tracking using the seat's filtered event stream.

OpenHex's services/hidden_info.py hides uninvolved thefts and opponents' dev
draws. The public payout, discard and Monopoly reports are richer than the
generic action log. Never use an offline action result to recover this data.
"""

from collections import Counter

from catanatron.models.enums import RESOURCES
from catanatron.state_functions import get_player_freqdeck, player_num_resource_cards

from bots.card_memory import HandMemory, WORLD_COUNT
from bots.practice import Expert
from .hexbridge.replay import BUILD_COSTS

INDEX = {r.lower(): i for i, r in enumerate(RESOURCES)}
LIMIT = 64


def _sample(weights, count):
    """Systematic resampling with no access to any game RNG."""
    it = iter(weights.items())
    world, cumulative = next(it)
    step = sum(weights.values()) / count
    for j in range(count):
        while cumulative < (j + 0.5) * step:
            world, weight = next(it)
            cumulative += weight
        yield world


def _steal(weights, thief, victim, known):
    # Different theft histories can result in the same allocation.
    result = Counter()
    for world, weight in weights.items():
        hand = world[victim:victim + 5]
        total = sum(hand)
        for i, n in enumerate(hand):
            if n and (known is None or known == i):
                after = list(world)
                after[thief + i] += 1
                after[victim + i] -= 1
                result[tuple(after)] += weight * n / total
    return Counter(_sample(result, LIMIT)) if len(result) > LIMIT else result


def _replay(events, offsets, observer):
    # Between thefts and Monopolies all transfers are deterministic. Accumulate
    # their net changes and the minimum starting balance needed at each step.
    width = 5 * len(offsets)
    weights = {(0,) * width: 1.0}
    delta, required = [0] * width, [0] * width
    asks = {}

    def move(player, cards, sign):
        for resource, amount in cards.items():
            i = offsets[player] + INDEX[resource]
            if sign <= 0:
                required[i] = max(required[i], amount - delta[i])
            delta[i] += sign * amount

    def flush():
        return {tuple(a + b for a, b in zip(w, delta)): p for w, p in weights.items()
                if all(a >= b for a, b in zip(w, required))}

    for e in events:
        kind, actor = e["type"], e.get("player")
        if kind in BUILD_COSTS:
            move(actor, Counter(BUILD_COSTS[kind]), -1)
        elif kind == "resourcesProduced":
            for player, cards in e["production"].items():
                move(player, cards, 1)
        elif kind == "setupResourcesGranted":
            move(actor, e["resources"], 1)
        elif kind == "yearOfPlentyPlayed":
            move(actor, Counter(e["resources"]), 1)
        elif kind in ("resourcesDiscarded", "playerLeft"):
            move(actor, e.get("resources", {}), -1)
        elif kind == "tradeProposed":
            # Server checks affordability on both proposal and acceptance.
            asks[e["tradeId"]] = e["requesting"]
            move(actor, e["offering"], 0)
        elif kind == "tradeAccepted":
            move(actor, asks[e["tradeId"]], 0)
        elif kind in ("tradeExecuted", "bankTradeExecuted"):
            move(actor, e["offering"], -1)
            move(actor, e["requesting"], 1)
            if kind == "tradeExecuted":
                move(e["partner"], e["requesting"], -1)
                move(e["partner"], e["offering"], 1)
        elif kind in ("resourceStolen", "monopolyPlayed"):
            weights = flush()
            delta, required = [0] * width, [0] * width
            if kind == "resourceStolen":
                victim = e["target"]
                known = None
                if observer in (actor, victim) and e.get("resource"):
                    known = INDEX[e["resource"]]
                weights = _steal(weights, offsets[actor], offsets[victim], known)
            else:
                r = e["resource"]
                collected = e.get("collected", {})
                for player, start in offsets.items():
                    if player != actor:
                        n = collected.get(player, 0)
                        weights = {w: p for w, p in weights.items() if w[start + INDEX[r]] == n}
                        move(player, {r: n}, -1)
                        move(actor, {r: n}, 1)
            if not weights:
                return {}
    return flush()


def public_worlds(state, observer, events):
    """Return compatible hands or fall back to Expert for an incomplete log."""
    offsets = {c.name.lower(): 5 * i for i, c in enumerate(state.colors)}
    try:
        weights = _replay(events, offsets, observer.name.lower())
    except (KeyError, TypeError, AttributeError):
        return []
    own = tuple(get_player_freqdeck(state, observer))
    start = offsets[observer.name.lower()]
    sizes = [player_num_resource_cards(state, c) for c in state.colors]
    stock = [19 - n for n in state.resource_freqdeck]
    weights = {w: p for w, p in weights.items()
               if w[start:start + 5] == own
               and [sum(w[i::5]) for i in range(5)] == stock
               and [sum(w[i:i + 5]) for i in range(0, len(w), 5)] == sizes}
    if not weights:
        return []
    samples = weights if len(weights) == 1 else _sample(weights, WORLD_COUNT)
    return [{c: list(w[i * 5:i * 5 + 5]) for i, c in enumerate(state.colors)}
            for w in samples]


class Candidate(Expert):
    """Only the OpenHex bridge should call this hook with seat-visible events."""

    def observe_openhex(self, game, events):
        self._hand_memory = None
        worlds = public_worlds(game.state, self.color, events)
        if worlds:
            memory = HandMemory(game, self.color)
            memory.read(game)  # Retain Expert's Knight and bargaining evidence.
            memory.worlds = worlds
            self._hand_memory = memory
