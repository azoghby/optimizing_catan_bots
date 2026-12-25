"""Export an auditable, public-only results ledger from completed cohorts."""
import argparse
import csv
import json
import re
from pathlib import Path

from .hexbridge.replay import BUILD_COSTS


def display_name(name):
    return "'" + name if name.lstrip().startswith(("=", "+", "-", "@")) else name


def ledger(files):
    seen = set()
    for cohort in files:
        for h in json.loads(cohort.read_text()):
            gid = h["game"]
            if not re.fullmatch("[a-f0-9]{16}", gid):
                raise ValueError("Invalid public game ID")
            if gid in seen:
                raise ValueError("Repeated game")
            seen.add(gid)
            log = json.loads((cohort.parent.parent / "ranked" / (gid + ".json")).read_text())
            game = log["result"]
            if game["id"] != gid or game["seat"] != h["color"] or game["status"] != "completed":
                raise ValueError("Mismatched replay and client records")
            yield dict(game=gid, policy=game["policy"], revision=game["revision"],
                       seat=h["seat"], opponents=display_name(" | ".join(h["opponents"])),
                       winner=display_name(h["winner"]["name"]),
                       won=int(h["won"]), points=h["points"], departed=" | ".join(game["left"]),
                       rolls=h["game_rolls"], pips=h["pips"], produced=h["production_total"],
                       gross_surprise=round(h["gross"] - h["expected"], 2),
                       blocked=h["missed_total"], stolen=h["stolen_from"], discarded=h["discarded"],
                       offers=h["offers"], premium=h["funnel"].get("premium", 0),
                       direct_premium=h["funnel"].get("premium_closed", 0), trades=h["deals"],
                       net=h["net_cards"], our_builds=sum(d["hero"][0] in BUILD_COSTS for d in h["dependencies"]),
                       rival_builds=sum(d["partner"][0] in BUILD_COSTS for d in h["dependencies"]),
                       dev_buys=h["dev_cards_bought"], bank_paid=h["bank_paid"], max_ms=h["max_ms"],
                       reported_rating=round(log["after"]["elo_4p"],2),
                       reported_rank=log["after"]["rank_4p"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    rows = list(ledger(args.files))
    with args.output.open("x", newline="") as f:
        csvout = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        csvout.writeheader()
        csvout.writerows(rows)
