"""Audit matched Auction/Core trials and replay a fixed, outcome-stratified sample locally."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from random import Random
from statistics import mean, stdev
from unittest.mock import patch

ARMS = ("auction", "v2core")
FIELDS = ("normal", "mixed")
SEED = 281219
CHECKS = ("seed", "seat", "field", "candidate", "hero", "matched", "mode", "winner",
          "turns", "actions", "counts", "market", "hero_moves", "search")


def check(test, *details):
    if not test:
        raise ValueError(details)


def read_pairs(root):
    tables = []
    revisions = set()
    for arm in ARMS:
        rows = {}
        for line in (root / f"{arm}.jsonl").read_text().splitlines():
            row = json.loads(line)
            seed, hero = row["seed"], row["hero"]
            check(seed not in rows and row["candidate"] == arm and row["matched"], arm, seed)
            revisions.add(row["revision"])
            market = row["market"]
            check(len(market) == 4 and hero in market and row["winner"] in market, arm, seed)
            check(sum(m.get("net_cards", 0) for m in market.values()) == 0, arm, seed)
            check(sum(m.get("own_turn", 0) for m in market.values())
                  == sum(m.get("other_turn", 0) for m in market.values())
                  == row["counts"].get("confirmTrade", 0), arm, seed)
            check(sum(row["counts"].values()) == row["actions"], arm, seed)
            check(row["counts"]["placeInitialSettlement"] == row["counts"]["placeInitialRoad"] == 8,
                  arm, seed)
            moves = row["hero_moves"]
            check(moves.get("proposeTrade", 0) == sum(market[hero].get(k, 0) for k in ("offers", "counters"))
                  and moves.get("buyDevCard", 0) == market[hero].get("dev_cards_bought", 0), arm, seed)
            check(row["search"].get("pairs", 0) == 4 * row["search"].get("forks", 0), arm, seed)
            rows[seed] = row
        tables.append(rows)
    a, b = tables
    check(len(revisions) == 1 and a.keys() == b.keys() and a, revisions, len(a), len(b))
    first = min(a)
    for i, seed in enumerate(sorted(a)):
        left, right = a[seed], b[seed]
        check(seed == first + i and left["hero"] == right["hero"]
              and left["seat"] == right["seat"] == i % 4
              and left["field"] == right["field"] == FIELDS[(i // 4) % 2], seed)
        yield left, right


def won(row):
    return int(row["hero"] == row["winner"])


def sample(pairs):
    rng = Random(SEED)
    return [pair for field in FIELDS for change in (1, -1)
            for pair in rng.sample([p for p in pairs if p[0]["field"] == field
                                    and won(p[1]) - won(p[0]) == change], 4)]


def replay(row):
    from .goal_arena import play
    from .hexbridge import local

    capture = []
    activity = local.activity

    def collect(events, colors):
        # The adapter gives activity the hero's already-filtered event log after victory.
        capture.extend(events)
        return activity(events, colors)

    with patch.object(local, "activity", collect):
        result = play(tuple(row[k] for k in ("candidate", "seed", "seat", "field", "matched")))
    check(capture[-1]["type"] == "gameWon" and capture[-1]["player"] == result["winner"], result)
    return dict(result=result, events=capture)


def all_games(pairs):
    """Whole-game paired estimates. Intervals are descriptive normal approximations."""
    def features(r):
        moves, market = r["hero_moves"], r["market"][r["hero"]]
        costs = {"buildCity": 5, "buildSettlement": 4, "buildRoad": 2, "buyDevCard": 3}
        spent = sum(cost * moves.get(k, 0) for k, cost in costs.items())
        return dict(win=won(r), spent=spent, **{k: market.get(k, 0) for k in
                    ("offers", "counters", "own_turn", "other_turn", "net_cards", "bank_got")},
                    **{k: moves.get(k, 0) for k in
                    ("buildCity", "buildSettlement", "buildRoad", "buyDevCard", "rollDice",
                     "playKnight", "playMonopoly", "discardResources")})

    data = [(features(a), features(b)) for a, b in pairs]
    print("metric, Auction, Core, change, lower, upper")
    for k in data[0][0]:
        diff = [b[k] - a[k] for a, b in data]
        error = 1.96 * stdev(diff) / len(data) ** .5
        values = [mean(a[k] for a, _ in data), mean(b[k] for _, b in data),
                  mean(diff), mean(diff) - error, mean(diff) + error]
        print(k, *[round(x, 4) for x in values])
    groups = defaultdict(list)
    for i, ((a, b), row) in enumerate(zip(pairs, data)):
        for task in (("seat", a["seat"]), ("field", a["field"]),
                     ("change", won(b) - won(a)), ("block", i // 64)):
            groups[task].append(row)
    print("group, n, (wins, net cards, cities, dev purchases) for Auction and Core")
    for task, group in sorted(groups.items()):
        print(*task, len(group), *[tuple(sum(r[k] for r in arm) for k in
              ("win", "net_cards", "buildCity", "buyDevCard")) for arm in zip(*group)])


def ledger(events, hero, horizon=None):
    """Use the observed seat's public events and its own private development draws."""
    stats, counters = Counter(), set()
    active = None
    for event in events:
        k, c = event["type"], event.get("player")
        if k == "turnEnded":
            active = None
            if horizon is not None and event["turnNumber"] == horizon:
                break
        elif k == "diceRolled":
            active = c
            stats["rolls"] += 1
        elif k in ("longestRoadAwarded", "largestArmyAwarded"):
            stats[k] = int(c == hero)
        elif k == "resourcesProduced":
            stats["production"] += sum(event["production"].get(hero, {}).values())
        elif k == "resourceStolen":
            stats["steals"] += (c == hero) - (event["target"] == hero)
        elif k == "monopolyPlayed":
            collected = event.get("collected", {})
            stats["monopoly"] += sum(collected.values()) if c == hero else -collected.get(hero, 0)
        elif k == "tradeProposed" and event.get("counterTo") is not None:
            counters.add(event["tradeId"])
        elif k == "tradeExecuted" and hero in (c, event["partner"]):
            source = ("own" if active == hero else "off") + (
                "_counter" if event["tradeId"] in counters else "_direct")
            net = sum(event["requesting"].values()) - sum(event["offering"].values())
            net *= 1 if c == hero else -1
            stats[source] += 1
            stats[source + "_net"] += net
            stats["net"] += net
            stats["net_sign_" + str((net > 0) - (net < 0))] += 1
        elif c == hero:
            if k == "bankTradeExecuted":
                stats["bank_cost"] += sum(event["offering"].values()) - sum(event["requesting"].values())
            elif k == "resourcesDiscarded":
                stats["lost"] += sum(event["resources"].values())
            elif k == "devCardBought":
                stats["draws"] += 1
                stats["vp"] += int(event["card"] == "victoryPoint")
            elif k in ("settlementBuilt", "cityBuilt", "setupSettlementPlaced"):
                stats[k] += 1
    stats["points"] = (stats["setupSettlementPlaced"] + stats["settlementBuilt"] + stats["cityBuilt"]
                       + 2 * (stats["largestArmyAwarded"] + stats["longestRoadAwarded"]) + stats["vp"])
    return stats


def validate_trace(row, path):
    doc = json.loads(path.read_text())
    result, events = doc["result"], doc["events"]
    check(all(row[k] == result[k] for k in CHECKS), path, [k for k in CHECKS if row[k] != result[k]])
    hero = row["hero"]
    stats = ledger(events, hero)
    check(stats["net"] == row["market"][hero].get("net_cards", 0), path, stats)
    check((stats["points"] >= 10) == bool(won(row)), path, stats)
    if won(row):
        check(stats["points"] == events[-1]["victoryPoints"], path, stats)
    for e in events:
        if e["type"] == "devCardBought":
            check(("card" in e) == (e["player"] == hero), path)
    return events


def material(events):
    """Drop pending/failed messages and compare actual transfers without trade IDs."""
    for e in events:
        k = e["type"]
        if k == "tradeExecuted":
            yield (k, {e["player"]: e["offering"], e["partner"]: e["requesting"]})
        elif not k.startswith("trade"):
            yield (k, e)


def compare_traces(chosen, out):
    grouped = {k: (Counter(), Counter()) for k in ("gain", "loss", "early")}
    totals, replies = Counter(), Counter()
    for a, b in chosen:
        left, right = [validate_trace(r, out / f"{r['seed']}-{r['candidate']}.json") for r in (a, b)]
        hero = a["hero"]
        dice = [[(e["die1"], e["die2"]) for e in log if e["type"] == "diceRolled"] for log in (left, right)]
        check(all(x == y for x, y in zip(*dice)), a["seed"], "dice")
        draws = [[e.get("card") for e in log if e["type"] == "devCardBought"] for log in (left, right)]
        check(all(x == y for x, y in zip(*draws) if x and y), a["seed"], "draws")
        i = next(i for i, (x, y) in enumerate(zip(left, right)) if x != y)
        label = "gain" if won(b) else "loss"
        horizon = min(32, *(sum(e["type"] == "turnEnded" for e in log) for log in (left, right)))
        print(a["seed"], label, hero, horizon, "fork", i, left[i], right[i])
        fork = next((x, y) for x, y in zip(material(left), material(right)) if x != y)
        print("first change", fork)
        totals["actions"] += a["actions"] + b["actions"]
        totals["common dice"] += min(map(len, dice))
        totals["common draws"] += sum(bool(x and y) for x, y in zip(*draws))
        totals["trade fork"] += any(k == "tradeExecuted" for k, _ in fork)
        totals["hero trade fork"] += any(k == "tradeExecuted" and hero in payload for k, payload in fork)
        replies[left[i]["type"], right[i]["type"]] += 1
        if right[i].get("counterTo") is not None:
            totals["first counters"] += 1
            totals["first counters filled"] += any(e["type"] == "tradeExecuted"
                                                   and e["tradeId"] == right[i]["tradeId"] for e in right)

        for j, log in enumerate((left, right)):
            final = ledger(log, hero)
            grouped[label][j].update(final)
            grouped["early"][j].update(ledger(log, hero, horizon))
            print("net/cities/settlements/road/army/vps/draws/total", *(final[k] for k in
                  ("net", "cityBuilt", "settlementBuilt", "longestRoadAwarded",
                   "largestArmyAwarded", "vp", "draws", "points")), log[-2]["type"])
    print("common checks", totals, replies)
    for label, pair in grouped.items():
        print(label, *pair, sep="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(".local/ladder/r24"))
    parser.add_argument("--out", type=Path, default=Path(".local/disagreement"))
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    pairs = list(read_pairs(args.root))
    print("paired boards", len(pairs), "first seed", pairs[0][0]["seed"], "revision", pairs[0][0]["revision"])
    all_games(pairs)
    chosen = sample(pairs)
    print("preselection", [a["seed"] for a, _ in chosen], flush=True)
    if args.replay:
        args.out.mkdir(exist_ok=True, parents=True)
        for pair in chosen:
            for row in pair:
                path = args.out / f"{row['seed']}-{row['candidate']}.json"
                if not path.exists():
                    path.write_text(json.dumps(replay(row)))
                validate_trace(row, path)
                print(path.name, "ok", flush=True)
    if args.out.is_dir():
        complete = [p for p in chosen if all((args.out / f"{r['seed']}-{r['candidate']}.json").exists()
                                             for r in p)]
        print("complete trace pairs", len(complete))
        if complete:
            compare_traces(complete, args.out)


if __name__ == "__main__":
    main()
