"""Opt-in local guard against out-of-sync public OpenHex piece histories."""
from .hexbridge.position import xyz
from .v2delivery import LocalV2Seat


class PieceMismatch(ValueError):
    """The caller must obtain a consistent snapshot before asking for a move."""


class PieceGuard:
    """Check occupied nodes and edges without using private cards or a simulator."""

    def __init__(self, geometry):
        self.geometry = geometry
        self.edges = frozenset(tuple(sorted(edge)) for tile in geometry.map.land_tiles.values()
                               for edge in tile.edges.values())

    def verify(self, d, events):
        try:
            self._verify(d["board"], frozenset(d["turnOrder"]), events)
        except (KeyError, TypeError, IndexError, AttributeError) as exc:
            raise PieceMismatch("Incomplete public piece record") from exc

    def _verify(self, board, players, events):
        def owner(item):
            if item["player"] not in players:
                raise PieceMismatch("Unknown piece owner")
            return item["player"]

        def add_building(buildings, item, city, *, upgrade=False):
            vertex = self.geometry.nodes[xyz(item["vertex"])]
            player = owner(item)
            expected = (player, False) if upgrade else None
            if buildings.get(vertex) != expected:
                raise PieceMismatch("Duplicate building or invalid upgrade")
            buildings[vertex] = (player, city)

        def add_road(roads, item):
            edge = self.geometry.edge(item)
            if edge not in self.edges or edge in roads:
                raise PieceMismatch("Duplicate or invalid road")
            roads[edge] = owner(item)

        buildings, roads = {}, {}
        for event in events:
            kind = event["type"]
            if kind in ("setupSettlementPlaced", "settlementBuilt"):
                add_building(buildings, event, False)
            elif kind == "cityBuilt":
                add_building(buildings, event, True, upgrade=True)
            elif kind in ("setupRoadPlaced", "roadBuilt", "freeRoadPlaced"):
                add_road(roads, event)

        visible, links = {}, {}
        for key in ("settlements", "cities"):
            for item in board.get(key, ()):
                add_building(visible, item, key == "cities")
        for item in board.get("roads", ()):
            add_road(links, item)
        if buildings != visible or roads != links:
            raise PieceMismatch("Public pieces and history differ. Refresh both before deciding.")


class GuardedLocalV2Seat(LocalV2Seat):
    """Evaluation only. Verify first, including before shortcuts that skip projection."""

    def __init__(self, board, *, cached=False, limit=None):
        super().__init__(board, cached=cached, limit=limit)
        self.guard = PieceGuard(self.geometry)

    def decide(self, d, hero, events, *, allow_offers=True):
        if hero in (d.get("leftPlayers") or ()):
            return None
        self.guard.verify(d, events)
        return super().decide(d, hero, events, allow_offers=allow_offers)


def benchmark(seed):
    """Run a completed filtered stress trace and time only the guard itself."""
    from time import perf_counter_ns

    from .v2stress import BASE, ROOT, assignment, decide, differences, distribution, ledger, read_trace

    job = assignment(seed - BASE)
    board, rows, summary = read_trace(ROOT / f"{seed}.jsonl.gz")
    if summary["seed"] != job.seed or summary != ledger(ROOT)[seed - BASE]:
        raise ValueError("Unexpected board or revision")
    durations = []

    class TimedGuard(PieceGuard):
        def verify(self, d, events):
            start = perf_counter_ns()
            super().verify(d, events)
            durations.append(perf_counter_ns() - start)

    seat = GuardedLocalV2Seat(board, cached=True)
    seat.guard = TimedGuard(seat.geometry)
    events = []
    for i, row in enumerate(rows):
        events.extend(row["delta"])
        result = decide(seat, row["state"], row["hero"], events)
        mismatch = differences(row["results"]["sites"], result)
        if mismatch:
            raise AssertionError((seed, i, mismatch))
    if len(durations) != len(rows):
        raise AssertionError("Missing guard check")
    return distribution(durations)


if __name__ == "__main__":
    import argparse
    import json
    from .v2stress import assignment

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--count", type=int, default=1)
    args = parser.parse_args()
    for index in range(args.start, args.start + args.count):
        seed = assignment(index).seed
        print(json.dumps(dict(seed=seed, **benchmark(seed))), flush=True)
