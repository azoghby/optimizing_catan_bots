"""Post-match diagnostics from completed public OpenHex replays only."""
from collections import Counter
from pathlib import Path
import json
import re
import sys

from .goal_competition import EXPERT, profile, replay
from .goal_dependencies import audit
from .hexbridge.position import OFFSETS, TERRAIN, xyz
from .hexbridge.replay import BUILD_COSTS


def income(game, seat):
    """Gross roll surprise conditional on sites owned before each roll.

    Ignore robber and bank on BOTH sides. This isolates number exposure,
    without treating blocks as dice luck or implying independent outcomes.
    """
    tiles = {}
    for tile in game["board"]["tiles"]:
        center = xyz(tile.get("location") or tile["hex"])
        for d in OFFSETS.values():
            v = tuple(a+b for a, b in zip(center, d))
            payouts = tiles.setdefault(v, [])
            if TERRAIN[tile["terrain"]]:
                payouts.append(tile["number"])
    claims = Counter()
    observed = expected = 0
    for e in game["events"]:
        kind = e["type"]
        if kind == "diceRolled":
            observed += claims[e["die1"] + e["die2"]]
            expected += sum(n * (6 - abs(k-7)) for k, n in claims.items())
        elif e.get("player") == seat:
            if kind in ("setupSettlementPlaced", "settlementBuilt", "cityBuilt"):
                claims.update(tiles[xyz(e["vertex"])])
            elif kind == "playerLeft":
                break
    return observed, round(expected/36, 2)


def offers(events, hero):
    """Count direct acceptances once per offer. Attribute executed counters separately."""
    originals = {}
    parents = {}
    accepted = set()
    executed = set()
    stats = Counter()
    for e in events:
        tid = e.get("tradeId")
        if e["type"] == "tradeProposed":
            if e.get("counterTo") is not None:
                parents[tid] = e["counterTo"]
            elif e["player"] == hero:
                price = sum(e["offering"].values()), sum(e["requesting"].values())
                originals[tid] = "premium" if price == (1, 2) else "other"
        elif e["type"] == "tradeAccepted":
            accepted.add(tid)
        elif e["type"] == "tradeExecuted":
            executed.add(tid)
    countered = {parents[t] for t in executed if t in parents}
    for tid, group in originals.items():
        stats[group] += 1
        stats[group+"_accepted"] += int(tid in accepted)
        stats[group+"_closed"] += int(tid in executed)
        stats[group+"_counter_closed"] += int(tid in countered)
    return dict(stats)


def study(game, bot=EXPERT):
    if game["status"] != "completed":
        raise ValueError("Expected a completed replay")
    hero = profile(game, bot)
    deals = audit(game, hero["name"])
    if len(deals) != hero["deals"]:
        raise ValueError("Trade counts disagree")
    hero["funnel"] = offers(game["events"], hero["color"])
    hero["discarded"] = sum(sum(e["resources"].values()) for e in game["events"]
                            if e["type"] == "resourcesDiscarded" and e["player"] == hero["color"])
    hero["dependencies"] = deals
    hero["gross"], hero["expected"] = income(game, hero["color"])
    hero["winner"] = profile(game, game["winnerBotId"])
    hero["opponents"] = [p["name"] for p in game["players"] if p["botId"] != bot]
    return hero


def completed(log):
    ids = dict.fromkeys(re.findall(r"^Playing ([a-f0-9]{16})$", log.read_text(), re.M))
    for gid in ids:
        path = log.parent.parent / "ranked" / (gid + ".json")
        if path.exists():
            result = json.loads(path.read_text())["result"]
            if result["id"] == gid and result["status"] == "completed":
                yield gid


def main(log):
    rows = []
    for gid in completed(log):
        doc = replay(gid, log.parent / "replays")
        record = json.loads((log.parent.parent / "ranked" / (gid + ".json")).read_text())
        player = next(p for p in doc["players"] if p["color"] == record["result"]["seat"])
        if player["name"] != record.get("profile", "CatanOfflineExpert"):
            raise ValueError("Unexpected ranked profile")
        h = study(doc, player["botId"])
        rows.append(h)
        print(gid, "W" if h["won"] else "L", h["points"], h["winner"]["name"],
              h["game_rolls"], h["pips"], round(h["gross"]-h["expected"], 1),
              h["missed_total"], h["stolen_from"], h["deals"],
              *(sum(d[k][0] in BUILD_COSTS for d in h["dependencies"])
                for k in ("hero", "partner")), h["first"])
    log.with_suffix(".json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
