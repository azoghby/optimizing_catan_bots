"""Opt-in Sites adapter for one-action award wins after a player leaves."""
from collections import defaultdict

from .goal_v2sites import Candidate as Sites
from .hexbridge.agent import Seat
from .hexbridge.position import point, xyz


def reaches(edges, blocked, target):
    """Can an edge-simple trail reach target, allowing blocked endpoints?"""
    if len(edges) < target:
        return False
    links = defaultdict(list)
    for i, (a, b) in enumerate(edges):
        links[a].append((b, 1 << i))
        links[b].append((a, 1 << i))

    def walk(node, used):
        if used.bit_count() >= target:
            return True
        if used and node in blocked:
            return False
        return any(walk(n, used | bit) for n, bit in links[node] if not used & bit)

    return any(walk(node, 0) for node in links)


def road_win(geometry, board, hero, rivals, free):
    """Check one physical road placement. Departed roads and houses stay put."""
    occupied = {geometry.edge(r): r["player"] for r in board.get("roads", ())}
    own = [edge for edge, owner in occupied.items() if owner == hero]
    target = max(5, 1 + max(p["longestRoadLength"] for p in rivals))
    if len(own) >= 15 or len(own) + 1 < target:
        return None
    buildings = {geometry.nodes[xyz(b["vertex"])]: b["player"]
                 for kind in ("settlements", "cities") for b in board.get(kind, ())}
    blocked = {n for n, owner in buildings.items() if owner != hero}
    starts = ({n for e in own for n in e} | buildings.keys()) - blocked
    edges = {tuple(sorted(e)) for tile in geometry.map.land_tiles.values()
             for e in tile.edges.values()}
    for edge in sorted(edges - occupied.keys()):
        if starts.intersection(edge) and reaches([*own, edge], blocked, target):
            return {"type": "placeFreeRoad" if free else "buildRoad",
                    "edge": [geometry.vertices[n] for n in edge]}
    return None


def departure_win(geometry, d, hero):
    """Use only the current filtered wire state. Never edit the simulation."""
    left = d.get("leftPlayers")
    if not left or hero in left or hero != d["currentPlayer"] or d["isSetupPhase"] or d.get("winner"):
        return None
    config = d["config"]
    due = (d.get("pendingAction") or {}).get("type")
    if (len(d["players"]) != 4 or config["victoryPoints"] != 10
            or config.get("maxRoads", 15) != 15 or config.get("robberMode") != "normal"
            or due not in (None, "rollDice", "placeFreeRoad")):
        return None
    active = {p["color"]: p for p in d["players"] if p["color"] not in left}
    if (hero not in active or len(active) < 2
            or any(d.get(key) is not None and d[key] not in active
                   for key in ("largestArmyPlayer", "longestRoadPlayer"))):
        return None
    me = active[hero]
    rivals = [p for c, p in active.items() if c != hero]
    board = d["board"]
    army = d.get("largestArmyPlayer") == hero
    road = d.get("longestRoadPlayer") == hero
    points = sum(value for kind, value in (("settlements", 1), ("cities", 2))
                 for b in board.get(kind, ()) if b["player"] == hero)
    points += me["devCards"].get("victoryPoint", 0) + 2 * (army + road)
    if points not in (8, 9):
        return None

    # The pinned engine checks victory immediately, including before a pending
    # steal. With normal robber rules any other land hex is legal.
    if (not army and due != "placeFreeRoad" and not d["playedDevCardThisTurn"]
            and me["devCards"].get("knight", 0) > me["devCardsBoughtThisTurn"].get("knight", 0)
            and me["knightsPlayed"] >= max(2, max(p["knightsPlayed"] for p in rivals))):
        for x, z, y in geometry.map.land_tiles:
            location = point((x, y, z))
            if location != board["robberHex"]:
                return {"type": "playKnight", "hex": location}

    free = due == "placeFreeRoad"
    paid = due is None and d.get("dice") is not None and all(
        me["hand"].get(r, 0) >= 1 for r in ("wood", "brick"))
    if not road and (free or paid):
        return road_win(geometry, board, hero, rivals, free)
    return None


class DepartureSeat(Seat):
    """Use Sites unchanged whenever no immediate departure finish is proven."""

    def __init__(self, board):
        super().__init__(board, "expert")
        self.policy = Sites

    def decide(self, d, hero, events, *, allow_offers=True):
        if hero in (d.get("leftPlayers") or ()):
            return None
        return departure_win(self.geometry, d, hero) or super().decide(
            d, hero, events, allow_offers=allow_offers)
