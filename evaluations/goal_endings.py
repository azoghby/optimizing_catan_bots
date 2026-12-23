"""Offline analysis of public OpenHex replays. Never inspect hands or hidden draws."""
import argparse
import json
from collections import Counter, defaultdict, deque
from pathlib import Path

from .goal_competition import EXPERT
from .hexbridge.position import OFFSETS, xyz

PURCHASES = ("cityBuilt", "settlementBuilt", "roadBuilt", "devCardBought")
ROADS = ("roadBuilt", "freeRoadPlaced")
AWARDS = ("longestRoadAwarded", "largestArmyAwarded")


def graph(board):
    edges = defaultdict(set)
    for tile in board["tiles"]:
        center = xyz(tile.get("location") or tile["hex"])
        corners = [tuple(a + b for a, b in zip(center, d)) for d in OFFSETS.values()]
        for u in corners:
            edges[u].update(v for v in corners if sum(abs(i-j) for i, j in zip(u, v)) == 1)
    assert len(edges) == 54 and sum(map(len, edges.values())) == 144
    return edges


def site_distance(edges, buildings, roads, hero):
    """Additional roads to a legal site, ignoring cards, future cuts and races."""
    sources = {v for v, c in buildings.items() if c == hero}
    spare = 15
    for edge, c in roads.items():
        if c == hero:
            spare -= 1
            sources.update(v for v in edge if v not in buildings)
    seen = sources.copy()
    queue = deque((v, 0) for v in sources)
    while queue:
        u, distance = queue.popleft()
        if u not in buildings and buildings.keys().isdisjoint(edges[u]):
            return distance
        if distance < spare:
            for v in edges[u]:
                if v not in seen and v not in buildings and frozenset((u, v)) not in roads:
                    seen.add(v)
                    queue.append((v, distance + 1))
    return None


def analyze(game):
    order = game["turnOrder"]
    rows = {p["color"]: dict(name=p["name"], bot=p["botId"], game=game["gameId"],
                             color=p["color"], won=p["botId"] == game["winnerBotId"],
                             late=Counter(), prior=Counter(), post_four=Counter(), lost_road=0, peak=0)
            for p in game["players"]}
    edges = graph(game["board"])
    buildings, roads, holders = {}, {}, {}
    cities, visible = Counter(), Counter()
    turn = 1
    deck = 25
    active = order[0]
    start = 2
    moves, purchases = Counter(), Counter()
    late_seats = set()
    terminal = None
    for event in game["events"]:
        k, actor = event["type"], event.get("player")
        if k == "devCardBought":
            deck -= 1
        if k == "resourcesProduced":
            for c, cards in event["production"].items():
                if "four" in rows[c]:
                    rows[c]["four"]["payout"].update(cards)
        if k in PURCHASES:
            assert actor == active
            row = rows[actor]
            if visible[actor] >= 7:
                row["late"][k] += 1
                late_seats.add(actor)
                purchases[k] += 1
            if cities[actor] == 4:
                row["post_four"][k] += 1
        if k in ("setupSettlementPlaced", "settlementBuilt"):
            v = xyz(event["vertex"])
            assert v in edges and v not in buildings and buildings.keys().isdisjoint(edges[v])
            buildings[v] = actor
            visible[actor] += 1
        elif k in ROADS or k == "setupRoadPlaced":
            a, b = map(xyz, event.get("vertices") or event["edge"])
            assert b in edges[a] and frozenset((a, b)) not in roads
            roads[frozenset((a, b))] = actor
        elif k == "cityBuilt":
            assert buildings[xyz(event["vertex"])] == actor
            cities[actor] += 1
            visible[actor] += 1
            if cities[actor] == 4:
                rows[actor]["four"] = dict(turn=turn, visible=visible[actor], deck=deck,
                                            payout=Counter(), distance=site_distance(edges, buildings, roads, actor))
        elif k in AWARDS:
            previous = holders.get(k)
            if previous:
                visible[previous] -= 2
                if k == "longestRoadAwarded":
                    rows[previous]["lost_road"] += 1
                    if actor == active:
                        moves["took_road_from"] = previous
            if actor:
                visible[actor] += 2
            holders[k] = actor
        if actor and actor in rows:
            rows[actor]["peak"] = max(rows[actor]["peak"], visible[actor])
        if actor == active and k in (*PURCHASES, *AWARDS, "freeRoadPlaced", "bankTradeExecuted"):
            moves[k] += 1
        if k in ("diceRolled", "turnEnded", *ROADS, "cityBuilt", "settlementBuilt"):
            assert actor == active
        if k == "turnEnded":
            assert event["turnNumber"] == turn
            rows[active]["prior"].update(purchases)
            turn += 1
            active = order[(turn - 1) % len(order)]
            start = visible[active]
            moves, purchases = Counter(), Counter()
        elif k == "gameWon":
            assert actor == active and rows[actor]["won"]
            terminal = dict(turn=turn, winner=actor, start=start, visible=visible[actor],
                            final_points=event["victoryPoints"], events=dict(moves),
                            roads=sum(moves[k] for k in ROADS),
                            owns_road=holders.get("longestRoadAwarded") == actor,
                            owns_army=holders.get("largestArmyAwarded") == actor)
    assert 0 <= deck <= 25
    assert terminal is not None
    assert 0 <= terminal["final_points"] - terminal["visible"] <= 5
    for c, row in rows.items():
        row.update(visible=visible[c], cities=cities[c], eligible=c in late_seats)
        if "four" in row:
            row["four"]["remaining"] = turn - row["four"]["turn"]
    return dict(game=game["gameId"], date=game["completedAt"], terminal=terminal,
                seats=list(rows.values()))


def eligible(game):
    return (game.get("status") == "completed" and len(game["players"]) == 4
            and game["config"]["victoryPoints"] == 10
            and not any(e["type"] == "playerLeft" for e in game["events"]))


def summary(games):
    terminals = [g["terminal"] for g in games]
    seats = [r for g in games for r in g["seats"]]
    groups = {"winners": [r for r in seats if r["won"]],
              "others": [r for r in seats if not r["won"]],
              "expert_losses": [r for r in seats if r["bot"] == EXPERT and not r["won"]]}
    purchases = {}
    for name, group in groups.items():
        counts = sum((r["late"] for r in group), Counter())
        prior = sum((r["prior"] for r in group), Counter())
        purchases[name] = dict(seats=len(group), buyers=sum(r["eligible"] for r in group),
                               reached_seven=sum(r["peak"] >= 7 for r in group),
                               paid=counts, prior=prior,
                               dev_share=counts["devCardBought"] / sum(counts.values()) if counts else None,
                               prior_share=prior["devCardBought"] / sum(prior.values()) if prior else None)
    four = [r for r in seats if "four" in r]
    continuing = [r for r in four if r["four"]["remaining"] > 0]
    return dict(
        games=len(games), purchases=purchases,
        expert_road_losses=sum(r["lost_road"] > 0 for r in groups["expert_losses"]),
        start=Counter(t["start"] for t in terminals),
        owns_road=sum(t["owns_road"] for t in terminals),
        owns_army=sum(t["owns_army"] for t in terminals),
        both=sum(t["owns_road"] and t["owns_army"] for t in terminals),
        road_by_turn=Counter(t["roads"] for t in terminals),
        claims=Counter(t["roads"] for t in terminals if "longestRoadAwarded" in t["events"]),
        steals=Counter(t["roads"] for t in terminals if "took_road_from" in t["events"]),
        free_plus_paid=sum("freeRoadPlaced" in t["events"] and "roadBuilt" in t["events"] for t in terminals),
        final_road_and_bank=sum("longestRoadAwarded" in t["events"] and "bankTradeExecuted" in t["events"]
                                for t in terminals),
        final_road_and_free=sum("longestRoadAwarded" in t["events"] and "freeRoadPlaced" in t["events"]
                                for t in terminals),
        army_claims=sum("largestArmyAwarded" in t["events"] for t in terminals),
        fourth_city=dict(total=len(four), wins=sum(r["won"] for r in four),
                         continuing=len(continuing), later_wins=sum(r["won"] for r in continuing),
                         distances=Counter(str(r["four"]["distance"]) for r in continuing),
                         later_purchases=sum((r["post_four"] for r in continuing), Counter())),
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=Path(".local/openhex"))
    cli.add_argument("--through", help="Upper bound on Expert replay completion time (UTC ISO)")
    args = cli.parse_args()
    cache = args.cache / "competition"
    manifest = json.loads((cache / "manifest.json").read_text())
    ids = sorted({gid for group in manifest["games"].values() for gid in group})
    games = [json.loads((cache / f"{gid}.json").read_text()) for gid in ids]
    cohort = [analyze(g) for g in games if eligible(g)]
    ours = {g["game"]: g for g in cohort if any(r["bot"] == EXPERT for r in g["seats"])}
    for path in [args.cache / "first.json", *args.cache.glob("????????????????.json")]:
        if path.exists():
            game = json.loads(path.read_text())
            if eligible(game) and any(p["botId"] == EXPERT for p in game["players"]):
                ours[game["gameId"]] = analyze(game)
    ranked = sorted((g for g in ours.values() if not args.through or g["date"] <= args.through),
                    key=lambda g: g["date"])
    losses = [g for g in ranked if any(r["bot"] == EXPERT and not r["won"] for r in g["seats"])]
    print(json.dumps(dict(competition=summary(cohort), losses=summary(losses),
                          ranked=ranked, sample=cohort), indent=2))


if __name__ == "__main__":
    main()
