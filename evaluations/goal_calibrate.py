"""Check simulator trading patterns against the same seats in public matches."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from .goal_sample import sample
from .hexbridge.traffic import activity

KEYS = ("offers", "counters", "acceptances", "own_turn", "other_turn",
        "net_cards", "dev_cards_bought", "bank_got")


def ranked():
    for g in sample():
        hero = next(p["color"] for p in g["players"] if p["name"] == "CatanOfflineExpert")
        yield hero, activity(g["events"], g["turnOrder"])


def local(path):
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            yield row["hero"], row["market"]


def report(name, games):
    groups = defaultdict(list)
    for hero, market in games:
        if sum(s.get("net_cards", 0) for s in market.values()):
            raise ValueError("Trade flow imbalance")
        for seat, row in market.items():
            groups["hero" if seat == hero else "field"].append(row)
    for key in ("hero", "field"):
        rows = groups[key]
        print(name, key, len(rows), *(round(mean(r.get(k,0) for r in rows),2) for k in KEYS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="*")
    args = parser.parse_args()
    print("source role seats", *KEYS)
    report("ranked", ranked())
    for path in args.paths:
        report(str(path), local(path))
