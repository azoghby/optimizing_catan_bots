"""Collect public OpenHex results for descriptive strategy research, never live play."""

import argparse
import json
import re
import time
from collections import Counter
from pathlib import Path
from statistics import mean
from urllib.request import Request, urlopen

from .hexbridge.position import OFFSETS, TERRAIN, xyz
from .hexbridge.replay import summarize

API = "https://openhex.io/api/"
# Public read query used by OpenHex's own bot profile page.
HISTORY = "https://firestore.googleapis.com/v1/projects/open-hex/databases/(default)/documents:runQuery"
EXPERT = "d56fa91c3e5d4678"


def fetch(url, query=None):
    time.sleep(1)
    body = json.dumps(query).encode() if query else None
    req = Request(url, body, {"Content-Type": "application/json"})
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def recent(bot_id, limit, through=None):
    filters = [
        ("playerBotIds", "ARRAY_CONTAINS", {"stringValue": bot_id}),
        ("status", "IN", {"arrayValue": {"values": [
            {"stringValue": "completed"}, {"stringValue": "aborted"}
        ]}}),
    ]
    if through:
        filters.append(("createdAt", "LESS_THAN_OR_EQUAL", {"stringValue": through}))
    query = {
        "from": [{"collectionId": "games"}],
        "limit": limit,
        "select": {"fields": [{"fieldPath": "status"}]},
        "where": {"compositeFilter": {"op": "AND", "filters": [
            {"fieldFilter": {"field": {"fieldPath": field}, "op": op, "value": value}}
            for field, op, value in filters
        ]}},
        "orderBy": [{"field": {"fieldPath": "createdAt"}, "direction": "DESCENDING"}],
    }
    return [r["document"]["name"].split("/")[-1]
            for r in fetch(HISTORY, {"structuredQuery": query}) if "document" in r]


def sample(top, limit, ids=None, through=None):
    if ids:
        leaders = [{"bot_id": bid} for bid in ids]
        as_of = through
    else:
        board = fetch(API + "leaderboard/4p")
        leaders = [x for x in board["entries"] if x["rank"] and x["bot_id"] != EXPERT][:top]
        as_of = board["computed_at"]
    ids = [b["bot_id"] for b in leaders] + [EXPERT]
    return {"as_of": as_of, "leaders": leaders,
            "games": {bid: recent(bid, limit, through) for bid in ids}}


def replay(game_id, cache):
    if not re.fullmatch("[a-f0-9]{16}", game_id):
        raise ValueError("Expected an OpenHex game id")
    path = cache / f"{game_id}.json"
    if path.exists():
        return json.loads(path.read_text())
    data = fetch(f"{API}games/{game_id}/replay")
    if data.get("gameId") != game_id or data.get("status") not in ("completed", "aborted"):
        raise ValueError(f"Unexpected replay response for {game_id}")
    path.write_text(json.dumps(data))
    return data


def opening(board, vertices, cities=()):
    """Raw expected income per 36 rolls, before blocks, shortages and new builds."""
    pips = Counter()
    numbers = set()
    ports = []
    for tile in board["tiles"]:
        resource = TERRAIN[tile["terrain"]]
        if not resource:
            continue
        loc = xyz(tile.get("location") or tile["hex"])
        for offset in OFFSETS.values():
            v = tuple(x + y for x, y in zip(loc, offset))
            if v in vertices:
                roll = tile["number"]
                pips[resource.lower()] += (6 - abs(roll - 7)) * (2 if v in cities else 1)
                numbers.add(roll)
    for port in board["ports"]:
        if vertices.intersection(map(xyz, port["vertices"])):
            ports.append(port.get("resource", "any"))
    return {
        "pips": sum(pips.values()), "by_resource": dict(pips),
        "numbers": len(numbers), "resources": len(pips), "ports": ports,
        "ore_wheat": pips["ore"] + pips["wheat"],
        "wood_brick": pips["wood"] + pips["brick"],
    }


def second_pick(game, hero):
    """Reconstruct the draft at the second pick, excluding all later placements."""
    occupied = set()
    first = None
    for e in game["events"]:
        if e["type"] != "setupSettlementPlaced":
            continue
        vertex = xyz(e["vertex"])
        if e["player"] == hero:
            if first is not None:
                break
            first = vertex
        occupied.add(vertex)
    else:
        raise ValueError(f"Incomplete setup in {game['gameId']}")
    # A legal vertex must touch land and have no settlement on it or one edge away.
    nodes = set()
    for tile in game["board"]["tiles"]:
        loc = xyz(tile.get("location") or tile["hex"])
        nodes.update(tuple(a + b for a, b in zip(loc, diff)) for diff in OFFSETS.values())
    options = {
        v: opening(game["board"], {first, v}) for v in sorted(nodes)
        if all(sum(abs(x - y) for x, y in zip(v, o)) > 1 for o in occupied)
    }
    chosen = options[vertex]
    alternatives = [
        (v, opt) for v, opt in options.items()
        if opt["pips"] >= chosen["pips"] and opt["wood_brick"] > chosen["wood_brick"]
        and "wood" in opt["by_resource"] and "brick" in opt["by_resource"]
        and opt["resources"] >= chosen["resources"] and opt["numbers"] >= chosen["numbers"]
    ]
    alt = max(alternatives, key=lambda item: (item[1]["pips"], item[1]["wood_brick"]),
              default=None)
    return {
        **chosen, "first_vertex": first, "second_vertex": vertex,
        "pip_gap": max(o["pips"] for o in options.values()) - chosen["pips"],
        "road_alternative": {"vertex": alt[0], **alt[1]} if alt else None,
    }


def profile(game, bot):
    player = next(p for p in game["players"] if p["botId"] == bot)
    hero = player["color"]
    row = next(p for p in summarize(game)["players"] if p["color"] == hero)
    events = game["events"]
    row.update(second_pick(game, hero))
    row.update(game=game["gameId"], bot=bot, seat=player["seat"], date=game["completedAt"])
    builds = {"cityBuilt", "settlementBuilt", "devCardBought"}
    counts = Counter()
    early = Counter()
    roller = None
    rolls = 0
    first = {}
    sites = [row["first_vertex"], row["second_vertex"]]
    cities = set()
    first_expansion = None
    for e in events:
        k = e["type"]
        if k == "diceRolled":
            rolls += 1
            roller = e["player"]
        if k == "turnEnded":
            roller = None
        if k == "tradeExecuted" and hero in (e["player"], e["partner"]):
            counts["own_turn_deals" if roller == hero else "other_turn_deals"] += 1
        if e.get("player") != hero:
            continue
        if k in builds:
            first.setdefault(k, rolls)
            if rolls <= 24:
                early[k] += 1
        if k == "settlementBuilt" and first_expansion is None:
            v = xyz(e["vertex"])
            first_expansion = opening(game["board"], {v})
        if k == "settlementBuilt" and rolls <= 24:
            sites.append(xyz(e["vertex"]))
        if k == "cityBuilt" and rolls <= 24:
            cities.add(xyz(e["vertex"]))
        if k == "bankTradeExecuted":
            counts["bank_paid"] += sum(e["offering"].values())
            counts["bank_got"] += sum(e["requesting"].values())
        counts[k] += 1
    row.update(
        first_expansion=first_expansion,
        route24=opening(game["board"], set(sites), cities),
        game_rolls=rolls, first=first, city24=early["cityBuilt"],
        settlement24=early["settlementBuilt"], dev24=early["devCardBought"],
        cities=counts["cityBuilt"], settlements=counts["settlementBuilt"],
        own_turn=counts["own_turn_deals"], other_turn=counts["other_turn_deals"],
        bank_paid=counts["bank_paid"], bank_got=counts["bank_got"],
        net_cards=sum(row["trade_net"].values()),
    )
    return row


def aggregate(rows):
    if not rows:
        return {"n": 0}
    keys = ("pips", "pip_gap", "resources", "numbers", "ore_wheat", "wood_brick", "city24",
            "settlement24", "dev24", "cities", "settlements", "dev_cards_bought",
            "game_rolls", "offers", "counters", "own_turn", "other_turn",
            "net_cards", "bank_paid", "bank_got", "missed_total", "points")
    return {
        "n": len(rows), "wins": sum(p["won"] for p in rows),
        "open_port": sum(bool(p["ports"]) for p in rows),
        "port24": sum(bool(p["route24"]["ports"]) for p in rows),
        "first_expansion_port": sum(bool((p["first_expansion"] or {}).get("ports")) for p in rows),
        "within_one_pip": sum(p["pip_gap"] <= 1 for p in rows),
        "expanded24": sum(bool(p["settlement24"]) for p in rows),
        "developed24": sum(bool(p["dev24"]) for p in rows),
        "wood_and_brick": sum("wood" in p["by_resource"] and "brick" in p["by_resource"]
                              for p in rows),
        "road_alternative": sum(bool(p["road_alternative"]) for p in rows),
        "means": {k: round(mean(p[k] for p in rows), 2) for k in keys},
    }


def study(manifest, cache):
    rows, excluded = [], []
    for bot, games in manifest["games"].items():
        for game_id in dict.fromkeys(games):
            game = replay(game_id, cache)
            reason = None
            if game["status"] != "completed":
                reason = game["status"]
            elif len(game["players"]) != 4 or game["config"]["victoryPoints"] != 10:
                reason = "different rules"
            elif any(e["type"] == "playerLeft" for e in game["events"]):
                reason = "departure"
            if reason:
                excluded.append({"bot": bot, "game": game_id, "reason": reason})
                continue
            rows.append(profile(game, bot))
    leaders = [r for r in rows if r["bot"] != EXPERT]
    groups = {bot: [r for r in rows if r["bot"] == bot] for bot in manifest["games"]}
    groups.update(leaders=leaders, leader_wins=[r for r in leaders if r["won"]],
                  leader_losses=[r for r in leaders if not r["won"]])
    return {"manifest": manifest, "excluded": excluded, "rows": rows,
            "summary": {k: aggregate(v) for k, v in groups.items()}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--top", type=int, default=4)
    cli.add_argument("--limit", type=int, default=25)
    cli.add_argument("--bots", nargs="+", help="Explicit comparison bot IDs instead of current leaders")
    cli.add_argument("--through", help="Include only games created by this UTC timestamp")
    cli.add_argument("--cache", type=Path, default=Path(".local/openhex/competition"))
    cli.add_argument("--manifest", type=Path, help="Reuse an existing sample instead of resampling")
    args = cli.parse_args()
    if args.through and not args.bots:
        cli.error("--through requires --bots to avoid using current ranks for past games")
    if args.top < 1 or args.limit < 1:
        cli.error("--limit and --top must both be positive")
    args.cache.mkdir(parents=True, exist_ok=True)
    manifest = (json.loads(args.manifest.read_text()) if args.manifest
                else sample(args.top, args.limit, args.bots, args.through))
    if not args.manifest:
        (args.cache / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(study(manifest, args.cache), indent=2))


if __name__ == "__main__":
    main()
