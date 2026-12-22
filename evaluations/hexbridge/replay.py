"""Summarize completed OpenHex games by seat using public replays only."""

import argparse
import json
import re
from collections import Counter

from .ladder import API


def summarize(replay):
    counts = {p["color"]: Counter() for p in replay["players"]}
    awards = {}
    counters = set()
    for event in replay["events"]:
        kind = event["type"]
        actor = event.get("player")
        if kind in ("longestRoadAwarded", "largestArmyAwarded"):
            awards[kind] = actor
        if actor is None:
            continue
        row = counts[actor]
        row[kind] += 1
        if kind == "tradeProposed":
            if event.get("counterTo") is not None:
                counters.add(event["tradeId"])
            row["offers" if event.get("counterTo") is None else "counters"] += 1
        elif kind == "tradeExecuted":
            row["counter_deals"] += event["tradeId"] in counters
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
