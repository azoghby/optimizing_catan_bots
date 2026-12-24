"""Upper bounds after the development deck empties, keeping rival pieces fixed."""

import argparse
from collections import Counter
import json
from pathlib import Path

from catanatron import Game
from bots.v20_5 import PlanningBoard
from .hexbridge.agent import connected
from .r_corridors import Normal, color, geometry_for, qualifying, xyz
from .r_elite import distance_to_site


def can_take(board, hero, pieces):
    """Enumerate all legal remaining road placements, ignoring their card cost."""
    if not 0 <= pieces <= 2:
        raise ValueError("Restricted to at most two remaining road pieces")
    if board.road_color == hero:
        return True
    if not pieces:
        return False
    for edge in board.buildable_edges(hero):
        if not connected(board, hero, edge):
            continue
        trial = board.copy()
        trial.build_road(hero, edge)
        if can_take(trial, hero, pieces-1):
            return True
    return False


def bound(board, hero, own_vps, own_knights, played, army):
    """Return a conditional upper bound for a seat with a fixed network of homes."""
    pieces = 15 - sum(owner == hero for owner in board.roads.values()) // 2
    if pieces > 2:
        return None
    distance = distance_to_site(board, hero)
    if distance is not None and distance <= pieces:
        return None
    # No additional site means our settlements cannot interrupt a rival road.
    houses = sum(owner == hero for owner, _ in board.buildings.values())
    maximum = houses + min(4, houses) + own_vps
    rival = max((n for c, n in played.items() if c != hero), default=0)
    knights = army == hero or played[hero] + own_knights >= max(3, rival + 1)
    road = can_take(PlanningBoard.snapshot(board), hero, pieces)
    return dict(pieces=pieces, homes=houses, own_vps=own_vps,
                army=knights, road=road, maximum=maximum + 2*knights + 2*road)


def limits(doc):
    """At every completed turn use only the active seat's private identities."""
    if not qualifying(doc):
        raise ValueError("Incomplete or interrupted game")
    geo = geometry_for(doc["board"])
    names = {p["color"]: p["name"] for p in doc["players"]}
    board = Game([Normal(color(c)) for c in names], seed=71, catan_map=geo.map).state.board
    vps, knights, played = Counter(), Counter(), Counter()
    roll = 0
    deck = 25
    army = None
    for event in doc["events"]:
        kind, actor = event["type"], event.get("player")
        owner = color(actor) if actor else None
        if kind == "diceRolled":
            roll += 1
        elif kind in ("setupRoadPlaced", "roadBuilt", "freeRoadPlaced"):
            board.build_road(owner, geo.edge({"edge": event["vertices"]}))
        elif kind in ("setupSettlementPlaced", "settlementBuilt"):
            board.build_settlement(owner, geo.nodes[xyz(event["vertex"])],
                                   kind == "setupSettlementPlaced")
        elif kind == "cityBuilt":
            board.build_city(owner, geo.nodes[xyz(event["vertex"])])
        elif kind == "devCardBought":
            deck -= 1
            vps[owner] += event["card"] == "victoryPoint"
            knights[owner] += event["card"] == "knight"
        elif kind == "knightPlayed":
            played[owner] += 1
            knights[owner] -= 1
        elif kind == "largestArmyAwarded":
            army = owner
        elif kind == "longestRoadAwarded":
            if owner != board.road_color:
                raise ValueError("Road owner mismatch")
        elif kind == "turnEnded" and not deck:
            ceiling = bound(board, owner, vps[owner], knights[owner], played, army)
            yield dict(game=doc["gameId"], name=names[actor], seat=actor, roll=roll,
                       ceiling=ceiling)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--through", default="2026-12-24T18:18:45.707497+00:00")
    args = parser.parse_args()
    for path in sorted(args.folder.glob("*.json")):
        replay = json.loads(path.read_text())
        if qualifying(replay) and replay["completedAt"] <= args.through:
            for row in limits(replay):
                print(json.dumps(row))
