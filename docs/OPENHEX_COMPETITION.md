# What the OpenHex leaders did

The best opening experiment is to **price the route to a third settlement while choosing the first two**. Count the roads needed, expected starting cards, chance of losing the site and the resources or port that become available on arrival. Test that change separately from any bonus for raw production.

## Sample

The [four-player ladder](https://openhex.io/api/leaderboard/4p) at 00:41 UTC on December 23, 2026 ranked [daddy-o-0.8](https://openhex.io/bots/e72155bdfcb14094), [daddy-o-0.9](https://openhex.io/bots/9993863a1c39447a), [Quo](https://openhex.io/bots/e721e6a81eb94145) and [puffer-4p-v4s](https://openhex.io/bots/12cd8b9468a549af) first through fourth. I took the latest 25 finished games by creation time per bot and all three [Expert games](https://openhex.io/bots/d56fa91c3e5d4678). I excluded one aborted game and two with departures. All 100 retained games were distinct.

The groups differ in opponents, dates, seats and game length. Two ladder entries share a name family. Expert's three losses used different revisions. These observations suggest experiments and cannot establish that copying a move improves win rate.

| Mean per game | Leaders' 30 wins | Leaders' 67 losses | Expert's 3 losses |
| --- | ---: | ---: | ---: |
| Opening pips | 20.10 | 20.03 | 18.33 |
| Wood and brick pips | 8.63 | 7.24 | 4.00 |
| Ore and wheat pips | 8.03 | 8.52 | 11.00 |
| Distinct opening numbers | 5.43 | 5.06 | 5.00 |
| Player deals on own turn | 3.97 | 4.27 | 1.67 |
| Player deals on other turns | 4.37 | 4.79 | 5.33 |
| Cards bought from bank | 5.17 | 4.00 | 2.33 |

One pip represents one expected card per 36 rolls before blocks and bank shortages. The leaders chose a second site within one pip of the highest legal production in 74 of 97 games. Expert gave up two pips each time. I verified all 100 opening totals and gaps against the [reference engine](https://github.com/bovard/open-hex/tree/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/openhex). A higher pip count can still leave a worse hand.

## Decisions worth testing

1. **Plan both picks when drafting fourth.** In [Expert's first loss](https://openhex.io/games/3218543055a24830), Red opened on 18 pips with no brick and one sheep pip. A legal pair at `(-1, 2, 0)` then `(-1, 1, 2)` offered 19 pips across six numbers and all five resources. It would start with wood, brick and sheep but cut wheat from eight pips to two. Simulate both continuations before preferring either.
2. **Value a reachable port.** Only 13 of 97 leaders opened on a port. In 44 games the first new settlement was on one. [Puffer](https://openhex.io/games/de8bccbbbed84443) opened with 11 wood pips and no wheat, added a wood port on roll 18 and bought both wheat and ore with wood on roll 22 to draw Road Building. [Quo](https://openhex.io/games/57962317b70b4bb7) took a two-pip sheep site with a brick port and exchanged brick for wheat on rolls 22 and 26 before building a city.
3. **Measure the cost of waiting.** By the table's 24th roll the leaders had expanded in 24 of 30 wins and 41 of 67 losses. [Daddy-o-0.9](https://openhex.io/games/de4e43b3c989418f) started without sheep or ore, added seven sheep pips on roll 6 and eventually used a general port to buy three ore for a city. In a [loss with similar starting resources](https://openhex.io/games/6a68578a641d436a), daddy-o-0.8 first expanded on roll 23, secured its wood port on roll 35 and built its first city on roll 51.
4. **Judge deals by what they fund.** Daddy-o-0.9 averaged 32.6 original offers and 3.6 counters. Quo averaged 15.4 and 43.5. The leaders closed slightly fewer deals in wins than losses. Compare a profitable same-turn purchase against the best bank alternative and what the partner gains. Likewise, buying a development card by roll 24 occurred in 18 of 30 wins and 44 of 67 losses. Avoid a fixed early purchase quota.

## Reproduce

Use the [development environment](OPENHEX.md#run-a-local-check). This command uses the same [public game history query](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/firebase/public/js/bot.js) as the bot pages and the [completed replay API](https://openhex.io/api/games/3218543055a24830/replay). No account is required.

```sh
.venv/bin/python -m evaluations.goal_competition --limit 25 \
  --through 2026-12-23T00:41:04.119646+00:00 \
  --bots e72155bdfcb14094 9993863a1c39447a e721e6a81eb94145 12cd8b9468a549af \
  > .local/openhex-competition.json
```

Omit the cutoff and IDs for today's leaders. The JSON includes per-game rows, excluded IDs, group summaries and a manifest. Each fresh sample replaces `.local/openhex/competition/manifest.json`. Save a copy for `--manifest` to reuse a fixed sample and cached public replays.
