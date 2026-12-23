# Auction V2 opening experiment

**Question.** When can Auction afford to leave a resource out of its opening? A productive pair is attractive if its surplus can buy the missing ingredient in time to claim a third site. A table full of the same shortage makes that risky.

## Evidence from public games

I reused the [archived four-leader sample](OPENHEX_COMPETITION.md#sample). For each of the 97 distinct leader games, I took the five resource types absent from the opening pair's production and checked which of those types the leader received in a completed player trade through the table's 24th roll. This includes both sides of an executed trade, with the incoming side determined by the leader's role. Bank purchases, steals and new production do not count as domestic imports.

| Opening and early imports | Games | Added a settlement by roll 24 | Won |
| --- | ---: | ---: | ---: |
| Produced all five types | 25 | 18 | 6 |
| Imported every missing type | 46 | 34 | 18 |
| At least one missing type never imported by roll 24 | 26 | 13 | 6 |

Across the 72 incomplete openings, leaders imported sheep in 14 of 15 games lacking it, wheat in 10 of 13, wood in 10 of 18, brick in 13 of 22 and ore in 13 of 22. Some openings lacked multiple types. The sample measures **realized deals**, which also depend on the dice, rival choices and what a player wants to build. These are descriptive counts. They do not establish that choosing a particular gap improves results.

Three daddy-o-0.8 openings lacked only brick. In [a win](https://openhex.io/games/5364ad6416724d0b), it bought two brick on roll 2 in separate trades for wheat and sheep, then expanded on roll 10. In [a loss](https://openhex.io/games/aec146a7ed314756), it secured a brick for sheep on roll 1 but received no other brick in player trades through roll 24. Its first settlement came on roll 29. In [another loss](https://openhex.io/games/b47389a41a004efe), it received three brick in trades through roll 5 and expanded immediately, yet finished with eight points. Early access alone does not determine the outcome.

## Candidate

`evaluations.goal_v2opening.Candidate` inherits Auction and changes only initial placements in four-seat games to ten. Reconstructing each decision from the public board makes it independent of private hands, the development deck, future events and game RNG.

* Rank settlements with Auction's existing land and draft model. Evaluate up to 12 top sites or all free roads under the same seven hypothetical drafts. Use a public first pick to infer opponent preferences, then finish the snake in order. Our predicted second pick uses only what has survived to that point.
* For each distinct complete draft, use the existing 28 common independent-of-game dice paths. Compute all four players' starting payouts and gross production through our second and fourth turns. The same dice feed every player so shared numbers and resource gluts stay correlated.
* Test a city, a development card and a road plus settlement separately. Reserve the recipe, sell whole bank or port lots, then allow one discounted one-for-one exchange from the remainder. A single rival must both have a duplicate of a missing card and lack an export we can spare. Credit .55 for one such match and .70 for multiple matches. These are experimental scoring weights, not fitted acceptance probabilities.
* Value the best funded project per scenario. Credit the stronger upgrade site for a city and the reachable third site's marginal production plus a modest fallback for expansion. Respect fixed roads and each proposed road direction, remove sites swallowed by the remaining draft and discount races visible on the board. Blend the result with the base land score.

## Limits and decision rule

The two snapshots describe alternative first purchases. They do not carry costs or new production across turns. Gross inventories omit rival spending, robber losses, sevens and bank depletion. Unknown road directions are optimistic and future rival corridors are not explicitly sampled. The domestic model excludes premiums, counteroffers and second deals. The baseline already models opening tempo, so the extra score could overweight early production. Keep this as a separate research policy pending matched full-game evidence against Auction. A better opening metric on its own is insufficient for promotion.

Run `python -m unittest tests.test_v2opening` in the project's [development environment](OPENHEX.md#run-a-local-check). The checks cover matching a single partner, avoiding double-spent port lots, public-only replay, directional roads, the full legal snake and delegation after setup.
