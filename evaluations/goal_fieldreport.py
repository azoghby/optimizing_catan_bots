"""Compare all seats in the same ranked games, including non-winners."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean

from .goal_competition import profile


def main():
    seats = defaultdict(list)
    for path in Path(".local/ladder/ranked").glob("*.json"):
        game = json.loads((Path(".local/openhex") / path.name).read_text())
        for player in game["players"]:
            row = profile(game, player["botId"])
            group = "hero" if row["name"] == "CatanOfflineExpert" else "field"
            row["production36"] = 36 * row["production_total"] / row["game_rolls"]
            row["expanded24"] = row["settlement24"] > 0
            row["income24"] = row["route24"]["pips"]
            seats[group].append(row)
            if group == "field":
                seats["winner" if row["won"] else "other"].append(row)
    print(list(seats), [len(group) for group in seats.values()])
    for key in ("pips","numbers","resources","wood_brick","ore_wheat","pip_gap","expanded24",
                "income24","production36","city24","dev24","dev_cards_bought","own_turn",
                "other_turn","offers","counters","net_cards","bank_got","missed_total","points"):
        print(key,*(round(mean(p[key] for p in group),2) for group in seats.values()))


if __name__ == "__main__":
    main()
