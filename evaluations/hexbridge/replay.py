"""Summarize completed OpenHex games by seat using public replays only."""

import argparse
import json
import re
from collections import Counter

from .ladder import API
from .position import OFFSETS, TERRAIN, xyz


BUILD_COSTS = {
    "roadBuilt": ("wood", "brick"),
    "settlementBuilt": ("wood", "brick", "wheat", "sheep"),
    "cityBuilt": ("ore", "ore", "ore", "wheat", "wheat"),
    "devCardBought": ("wheat", "ore", "sheep"),
}


def payout(claims, stock):
    """OpenHex pays a short bank's remainder only to a sole claimant."""
    if sum(claims.values()) <= stock:
        return claims
    if len(claims) == 1:
        return Counter({next(iter(claims)): stock})
    return Counter()


def robber_losses(replay):
    """Compare each actual roll with that roll alone unblocked, at pre-roll stock."""
    board = replay.get("board") or {}
    if not board.get("tiles"):
        return None
    tiles = {}
    for tile in board["tiles"]:
        coord = xyz(tile.get("location") or tile["hex"])
        vertices = [tuple(a + b for a, b in zip(coord, d)) for d in OFFSETS.values()]
        tiles[coord] = tile.get("number"), TERRAIN[tile["terrain"]], vertices

    start = board.get("robber") or board.get("robberHex")
    robber = xyz(start) if start else None
    bank = Counter({r.lower(): 19 for r in TERRAIN.values() if r})
    buildings = {}
    left = set()
    missed = {p["color"]: Counter() for p in replay["players"]}
    for event in replay["events"]:
        kind = event["type"]
        actor = event.get("player")
        if kind in BUILD_COSTS:
            bank.update(BUILD_COSTS[kind])
        if kind in ("setupSettlementPlaced", "settlementBuilt", "cityBuilt"):
            buildings[xyz(event["vertex"])] = actor, 2 if kind == "cityBuilt" else 1
        elif kind in ("robberMoved", "knightPlayed"):
            location = event.get("location") or event.get("hex")
            if location:
                robber = xyz(location)
        elif kind in ("setupResourcesGranted", "yearOfPlentyPlayed"):
            bank.subtract(event["resources"])
        elif kind in ("resourcesDiscarded", "playerLeft"):
            bank.update(event.get("resources", {}))
            if kind == "playerLeft":
                left.add(actor)
        elif kind == "bankTradeExecuted":
            bank.update(event["offering"])
            bank.subtract(event["requesting"])
        elif kind == "resourcesProduced":
            for cards in event["production"].values():
                bank.subtract(cards)
        elif kind == "diceRolled" and robber in tiles:
            number, resource, _ = tiles[robber]
            if not resource or number != event["die1"] + event["die2"]:
                continue
            # Another hex paying the same resource can exhaust the bank or
            # create a second claimant, so compare the full roll both ways.
            other, blocked = Counter(), Counter()
            for coord, (roll, item, vertices) in tiles.items():
                if (roll, item) != (number, resource):
                    continue
                claims = blocked if coord == robber else other
                for vertex in vertices:
                    if vertex in buildings:
                        owner, cards = buildings[vertex]
                        if owner not in left:
                            claims[owner] += cards
            key = resource.lower()
            loss = payout(other + blocked, bank[key]) - payout(other, bank[key])
            for owner, cards in loss.items():
                missed[owner][key] += cards
    return missed


def summarize(replay):
    counts = {p["color"]: Counter() for p in replay["players"]}
    missed = robber_losses(replay)
    production = {c: Counter() for c in counts}
    net = {c: Counter() for c in counts}
    awards = {}
    counters = set()
    for event in replay["events"]:
        kind = event["type"]
        actor = event.get("player")
        if kind in ("longestRoadAwarded", "largestArmyAwarded"):
            awards[kind] = actor
        if kind == "resourcesProduced":
            for color, cards in event["production"].items():
                production[color].update(cards)
        if actor is None:
            continue
        row = counts[actor]
        row[kind] += 1
        if kind == "resourceStolen":
            counts[event["target"]]["stolen_from"] += 1
        elif kind == "tradeProposed":
            if event.get("counterTo") is not None:
                counters.add(event["tradeId"])
            row["offers" if event.get("counterTo") is None else "counters"] += 1
        elif kind == "tradeExecuted":
            partner = event["partner"]
            row["counter_deals" if event["tradeId"] in counters else "direct_deals"] += 1
            counts[partner]["partner_deals"] += 1
            for giver, receiver, cards in (
                (actor, partner, event["offering"]),
                (partner, actor, event["requesting"]),
            ):
                net[giver].subtract(cards)
                net[receiver].update(cards)
            row["deals"] += 1
            counts[event["partner"]]["deals"] += 1
        elif kind == "devCardBought" and event.get("card") == "victoryPoint":
            row["hidden"] += 1
        elif kind in ("setupSettlementPlaced", "settlementBuilt", "cityBuilt"):
            row["build_points"] += 1
    players = []
    for p in replay["players"]:
        c = p["color"]
        stats = counts[c]
        timing = replay.get("durationStats", {}).get(p["botId"], {})
        players.append(
            {
                "name": p["name"],
                "color": c,
                "won": p["botId"] == replay.get("winnerBotId"),
                "points": stats["build_points"]
                + stats["hidden"]
                + 2 * list(awards.values()).count(c),
                "rolls": stats["diceRolled"],
                "dev_cards_bought": stats["devCardBought"],
                "offers": stats["offers"],
                "produced": dict(production[c]),
                "production_total": sum(production[c].values()),
                "stolen_by": stats["resourceStolen"],
                "stolen_from": stats["stolen_from"],
                "missed_production": dict(missed[c]) if missed is not None else None,
                "missed_total": sum(missed[c].values()) if missed is not None else None,
                "trade_net": dict(net[c]),
                "direct_deals": stats["direct_deals"],
                "partner_deals": stats["partner_deals"],
                "counter_deals": stats["counter_deals"],
                "counters": stats["counters"],
                "acceptances": stats["tradeAccepted"],
                "rejections": stats["tradeRejected"],
                "deals": stats["deals"],
                "bank": stats["bankTradeExecuted"],
                "left": bool(stats["playerLeft"]),
                "timed_actions": timing.get("count"),
                "max_ms": timing.get("maxMs"),
            }
        )
    return {"game": replay["gameId"], "status": replay["status"], "players": players}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args()
    for gid in args.ids:
        if not re.fullmatch("[a-f0-9]{16}", gid):
            parser.error("Expected a 16-character OpenHex game ID")
        print(json.dumps(summarize(API()(f"games/{gid}/replay")), indent=2))
