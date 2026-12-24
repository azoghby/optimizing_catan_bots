"""Seat-local incremental observations for Auction V2 Core and Sites."""
from copy import copy, deepcopy

from bots.card_memory import HandMemory
from .goal_inference import public_worlds
from .goal_v2core import Candidate as Core
from .goal_v2sites import Candidate as Sites


class ObservationCache:
    """Replay only the new suffix of the projected, seat-visible action records."""

    def __init__(self):
        self.rebuilds = self.replayed = self.reused = 0
        self.clear()

    def clear(self):
        self._evidence = None
        self._prefix = ()
        self._order = ()

    def observe(self, game, hero, events):
        state = game.state
        # Reconcile the full filtered event stream against the current bank and
        # personal hand every time. This is separate from the evidence sampler.
        worlds = public_worlds(state, hero, events)
        if not worlds:
            self.clear()
            return None

        records = state.action_records
        prefix = tuple(records)
        memory = self._evidence
        # Geometry creates fresh Game instances and immutable projected records.
        # A later theft can replace a robber record without changing log length.
        if (memory is None or memory.observer != hero
                or memory.tiles is not state.board.map.land_tiles
                or self._order != tuple(state.colors)
                or prefix[:len(self._prefix)] != self._prefix):
            memory = HandMemory(game, hero)
            self.rebuilds += 1

        # Do not leave a partially advanced prefix available if read() fails.
        self._evidence = None
        self.reused += memory.index
        self.replayed += len(records) - memory.index
        memory.game_id = game.id
        memory.records_id = id(records)
        memory.read(game)
        self._order = tuple(state.colors)
        self._prefix = prefix
        self._evidence = memory

        # Keep the original sampler, RNG, Knight odds and response evidence
        # separate from the bot. During discard selection it can append moves.
        # Only immutable terrain is shared. The public posterior replaces the
        # sampled worlds on the decision copy, exactly as in goal_inference.
        return deepcopy(memory, {id(memory.tiles): memory.tiles, id(memory.worlds): worlds})


class _Observer:
    def __init__(self, color, cache):
        super().__init__(color)
        self._cache = cache

    def observe_openhex(self, game, events):
        # Preserve Core's three observation hooks without replaying HandMemory.
        self._observed = self._hand_memory = self._cache.observe(game, self.color, events)
        self._messages = events


class _CoreActor(_Observer, Core):
    pass


class _SitesActor(_Observer, Sites):
    pass


class CachedCore:
    """Set seat.policy = CachedCore() once per seat. Actors remain single-use."""

    actor = _CoreActor
    reference = Core

    def __init__(self):
        self.observer = None
        self.cache = ObservationCache()

    def __call__(self, color):
        if self.observer != color:
            # Never hand a new actor a reference to another seat's cache,
            # including before observe_openhex or when events are missing.
            self.cache = ObservationCache()
            self.observer = color
        return self.actor(color, self.cache)


class CachedSites(CachedCore):
    """Sites preserves its own return-pick policy and inherits Core's observations."""

    actor = _SitesActor
    reference = Sites


def benchmark(seed, name="core"):
    """Pair actors on R24, R25 or a disjoint local transfer range."""
    if 2710000 <= seed < 2710512 and name == "core":
        index = seed - 2710000
    elif 2810000 <= seed < 2810512:
        index = seed - 2810000
    elif 91004000 <= seed < 91004512:
        index = seed - 91004000
    else:
        raise ValueError("Choose a Core R24, Core/Sites R25 or memory transfer seed")

    from time import perf_counter
    from unittest.mock import patch

    from .goal_arena import Mixed
    from .hexbridge import local
    from .v2field import field_for

    policy = {"core": CachedCore, "sites": CachedSites}[name]()
    timings = [[], []]

    class CheckedSeat(local.Seat):
        def decide(self, d, hero, events, *, allow_offers=True):
            if self.policy is not policy:
                return super().decide(d, hero, events, allow_offers=allow_offers)
            if not hasattr(self, "reference"):
                # Separate mutable seat state while sharing the same immutable map.
                self.reference = copy(self)
                self.reference.policy = policy.reference
                self.reference.search_stats = self.search_stats.copy()
            # Alternate first mover to distribute shared immutable terrain cache hits.
            methods = (self.reference.decide, super().decide)
            moves = [None, None]
            for i in ((0, 1) if (seed + len(timings[0])) % 2 else (1, 0)):
                start = perf_counter()
                moves[i] = methods[i](d, hero, events, allow_offers=allow_offers)
                timings[i].append(1000 * (perf_counter() - start))
            if (moves[0] != moves[1] or self.reference.search_stats != self.search_stats
                    or self.reference.target != self.target):
                raise AssertionError((seed, len(events), moves, self.reference.search_stats,
                                      self.search_stats))
            return moves[1]

    seat = index % 4
    transfer = seed >= 91004000
    rivals = field_for(seed, seat) if transfer else Mixed if index // 4 % 2 else None
    with patch.object(local, "Seat", CheckedSeat):
        outcome = local.run(seed, "expert", seat, hero_policy=policy, rival_policy=rivals,
                            matched=True, action_limit=6000 if transfer else 2500)
    cache = policy.cache
    return (outcome["winner"], outcome["actions"], cache.rebuilds, cache.replayed,
            cache.reused, timings)


if __name__ == "__main__":
    import argparse
    from statistics import median

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", choices=("core", "sites"), default="core")
    parser.add_argument("seeds", type=int, nargs="+")
    args = parser.parse_args()
    results = [[], []]
    for seed in args.seeds:
        winner, actions, rebuilds, replayed, reused, times = benchmark(seed, args.policy)
        print(seed, winner, actions, rebuilds, replayed, reused, len(times[0]),
              *(round(sum(t), 1) for t in times), flush=True)
        for out, row in zip(results, times):
            out.extend(row)
    for name, values in zip((args.policy, "cached"), results):
        print(name, "count, total ms, median, p95, max", len(values),
              *(round(x, 2) for x in (sum(values), median(values),
                                      sorted(values)[int(.95 * (len(values)-1))], max(values))))
