# What the four-player leader traded

[theoryv2](https://openhex.io/bots/73505bf56a214db2) gained **106 cards net from 120 trades** priced at two for two, two for three or one for three. Its other 291 directly executed offers cost it 11 cards net. The useful experiment is to offer a package when it funds a specific purchase and to estimate the buyer’s next purchase before agreeing. Simply copying the leader’s volume would mean roughly quadrupling our proposals per roll.

## Public replay sample

The [ranked research log](RANKED_V2_PROGRESS.md) records the leaderboard snapshot. The 44 cached theoryv2 replays span December 23, 2026 at 20:55:47 through December 25 at 01:29:01.620575 UTC. Our [32 games](auction_ranked_games.csv) end December 25 at 02:10:06.554902 UTC. All were completed four-player, random-dice games to ten. Exclude departures from the table below, including leader game `6d912bcf1d0f463e` and our games 9 and 26. Auction V2.1 won all eight games including the one with a departure.

| Player | Wins | Original offers | Executed directly | All player deals | Net cards |
| --- | ---: | ---: | ---: | ---: | ---: |
| theoryv2 | 26/43 | 20,678 | 411 (1.99%) | 747 | +219 |
| Auction V2, games 1–24 | 8/23 | 3,009 | 222 (7.38%) | 353 | +138 |
| Auction V2.1, games 25–32 | 7/7 | 727 | 123 (16.92%) | 144 | +82 |

A direct execution uses the original offer’s ID. All deals and net cards include counters and trades initiated by others, excluding bank trades. The leader averaged 480.9 originals and 17.4 deals per game. Its own rolls averaged 31.3 originals against our combined 8.0. Our latest eight games all faced the same three hexlab bots. These samples cannot isolate policy strength.

## What the prices bought

| Leader gives → receives | Original offers | Direct deals | Enabled seller purchase | Enabled buyer purchase |
| --- | ---: | ---: | ---: | ---: |
| 2 → 2 | 2,391 | 49 | 24 | 16 |
| 2 → 3 | 2,776 | 36 | 17 | 16 |
| 1 → 3 | 4,392 | 35 | 7 | 17 |

Neither Auction version proposed these three ratios in the clean sample. Their combined direct closure rate for theoryv2 was 120/9,559. Only 14/1,187 closed in slots 1–3 of the active turn, 49/2,580 in slots 4–12 and 57/5,792 thereafter. A third-offer experiment covers a narrow slice of this behavior. Timing also reflects the cards available and how earlier offers went.

The [dependency audit](../evaluations/goal_dependencies.py) removes one exchange, holds later flows fixed and records the first unaffordable spend through each side’s next turn end. A road, settlement, city or development purchase counts. Both sides can benefit. The test misses alternative plays and cannot estimate the trade’s effect on winning.

* **Win, [f0def8a359c547f5](https://openhex.io/games/f0def8a359c547f5), roll 45, trade 491.** One ore bought two sheep and a wheat. After banking four wheat for wood, theoryv2 built a settlement that depended on the exchange.
* **Loss, [0640d79be2894c54](https://openhex.io/games/0640d79be2894c54), roll 11, trade 93.** Two ore bought wood, brick and sheep. The seller ended its turn. The buyer used the ore for a city on roll 12. A third player eventually won.
* **Loss, [a86e670e2a8d4cfe](https://openhex.io/games/a86e670e2a8d4cfe), roll 71, trade 788.** Wood and sheep bought two wheat. The leader upgraded, but could fund that city without this trade. The buyer’s roll-73 settlement depended on the deal and the buyer won that turn.

In 14 of 26 wins theoryv2 acquired both Largest Army and Longest Road at some point, held both simultaneously in 13 and finished with both in 11. It acquired both in zero of 17 losses. These outcomes may simply reflect an already strong economy.

## Reproduce offline

Run from the repository root with completed public replay JSON files named by game ID under `.local/ladder/live2/{leader,replays}`. The public replay path is `https://openhex.io/api/games/{id}/replay`. The script reads only local files. Leader IDs follow in chronological order.

```python
from collections import Counter
import csv, json
from pathlib import Path
from evaluations.goal_dependencies import audit
from evaluations.hexbridge.replay import BUILD_COSTS, summarize

leader = """
f0def8a359c547f5 0640d79be2894c54 40b4c30386c8405e 67e458822cf84d83
7ec68be5b1994a0b 3bd57ae05b8e4051 33ac55b8e18d48b8 1544534e3c9640f8
71cebdd1ebd547e1 fce9018f7c1b465a f7591eb755244a02 45eda502874c440d
173d2417ad194a3c 09be2b9314734ae3 ee1faccbde0f487f b61f45339ef44530
ab374e3bb84648b9 0e9b22c8820b4363 b8dccc3ea1fa4b23 bfc8e3a9775d42cb
b2d110728ed24c91 2a5f9083e9954405 c01853b0dde645ff a0bb1bc29e834744
79979f51f2d24884 c3ff7b162aff4346 d60137e012ba4165 90169981ce264b4a
4e7aea0395264091 2f1cc61624fc406d 6d912bcf1d0f463e 9f0c4b1b549342bb
6617db2eb569422a bc5281eb2c054624 3c35b75e8c5d4824 d624003fd3c54860
fd2cf8633a6a45b6 a86e670e2a8d4cfe 19ce405370d141f5 e8303b408a4a4537
94d5189cdb43400e 4620ed05b53445bd aea41993cf4a415e 9ea3d8782d1c4a21
""".split()
ours = [r["game"] for r in csv.DictReader(open("docs/auction_ranked_games.csv"))]
for folder, ids in [("leader", leader), ("replays", ours[:24]), ("replays", ours[24:])]:
    name = "theoryv2" if folder == "leader" else "CatanOfflineExpert"
    counts, prices = Counter(), Counter()
    for gid in ids:
        g = json.loads(Path(f".local/ladder/live2/{folder}/{gid}.json").read_text())
        assert g["gameId"] == gid and g["status"] == "completed"
        if any(e["type"] == "playerLeft" for e in g["events"]):
            continue
        row, = [p for p in summarize(g)["players"] if p["name"] == name]
        counts.update(games=1, wins=row["won"], deals=row["deals"], rolls=row["rolls"],
                      net=sum(row["trade_net"].values()))
        hero = row["color"]
        trades = {d["trade"]: d for d in audit(g, name)}
        held, ever, together = set(), set(), False
        for e in g["events"]:
            k = e["type"]
            if k in ("largestArmyAwarded", "longestRoadAwarded"):
                (held.add if e.get("player") == hero else held.discard)(k)
                ever.update(held)
                together |= len(held) == 2
            if k == "diceRolled":
                slot = 0
            if k != "tradeProposed" or e.get("player") != hero or e.get("counterTo") is not None:
                continue
            slot += 1
            deal = trades.get(e["tradeId"])
            counts.update(offers=1, direct=int(bool(deal)))
            ratio = tuple(sum(e[key].values()) for key in ("offering", "requesting"))
            if deal:
                counts["direct_net"] += ratio[1] - ratio[0]
            if ratio in ((2, 2), (2, 3), (1, 3)):
                if deal:
                    counts["package_net"] += ratio[1] - ratio[0]
                for group in (ratio, "early" if slot <= 3 else "middle" if slot <= 12 else "late"):
                    prices[group, "offers"] += 1
                    if deal:
                        prices[group, "direct"] += 1
                        for side in ("hero", "partner"):
                            prices[group, side] += deal[side][0] in BUILD_COSTS
        counts.update(both=len(ever) == 2, concurrent=together, final=len(held) == 2,
                      both_in_losses=len(ever) == 2 and not row["won"])
    print(name, counts, prices)
```
