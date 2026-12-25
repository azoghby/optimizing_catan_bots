# Price scarce city inputs against the actual board

[Fund](../evaluations/goal_rfund.py) is an isolated research candidate extending frozen Auction V2. The offline game and ranked client are unchanged.

## Why the city gap can mislead

Two wheat and two ore put a player one ore away from a city. One wheat and three ore put the player one wheat away. When the board supplies ore much more frequently than wheat, a trade between those positions can be expensive even if the second hand gains a spare wood or brick. [Games thirteen and fourteen](R_RETENTION.md) exhibited exactly that pattern.

[Game sixteen](https://openhex.io/games/99020721c9bd4873) illustrated a different scarcity profile. Through roll 58 our actual production was 23 wheat, 14 sheep, five wood, one ore and no brick, excluding setup, trades and robbery. We did not collect our first ore from production until roll 47. Three episodes distinguish useful conversions, questionable prices and a competing development strategy.

* On roll 14 we exchanged four wheat for ore and then paid the ore and our remaining wheat for two wood in counter 58. We ended with five wood. Our next settlement arrived on roll 38. On roll 24, sale 107 gave up our sole ore for two sheep, reducing estimated city funding from 26.4% to 6.4%. Even retaining the ore would not have funded a city immediately. Two development purchases on roll 26 yielded knights, leading to Largest Army on roll 33.
* Trade 256 on roll 57 acquired ore for wheat, leaving two ore, four sheep and two wheat. With our 3:1 port and sufficient bank stock, three sheep for ore funded a city on roll 58. We instead bought a victory point and Monopoly. White took Largest Army on roll 60, and our Monopoly helped fund the settlement on roll 62. These outcomes were unknown when we chose the purchases. An earlier city was available, but its counterfactual win effect is unresolved.
* On roll 66 we exchanged brick for wheat in 314 and sold the wheat for two sheep in 319. At 319 our estimated chance of funding a city fell from 62.1% to 41.4%. We eventually built cities on rolls 70 and 74. The second required three sheep-to-ore conversions after a rival played Monopoly on ore.

## Funding calculation

Enumerate four independent fair rolls against the current physical board. Group all resources that pay on the same number, count cities twice and skip the robber’s hex. Track the bank after all public claims on each roll. When stock is insufficient, multiple claimants receive nothing and a lone claimant takes the remaining supply. At the horizon, apply current port rates only to surplus cards after preserving the project’s own ingredients. Cache by public claim pattern, bank, rates, hand and cost. Opponents’ hidden hands and development cards never enter the estimate.

This is a fixed-board forecast of affordability. Seven acts as a zero-production roll. No spending, robber movement, theft, new placements or rival trades occur in the forecast. Unlike the earlier exploratory estimate, the bank can empty due to other players’ intervening production. For game thirteen sale 73 that changes the post-trade city estimate from 53.3% to 51.9%.

## Decision boundary

Below seven actual points, consider a sale of wheat or ore when the player has at least four cards, a settlement available to upgrade, a city piece left and at most two missing ingredients after legal exchanges. Preserve a funded city after the trade and deals that make a previously unavailable development purchase or settlement immediately affordable.

Compare the decline in city funding with a hurdle of 0.15 plus 0.04 per net card gained. Credit 60% of the best positive funding change for a feasible settlement or development purchase. For a seven-to-eight-card transition with neither competing purchase funded, lower the hurdle by the existing hand-value bonus times the four cards at risk times the one-roll probability of seven. These weights are exploratory. The same rule screens ordinary asking prices within the existing menu, incoming acceptances, counteroffers and confirmations. Confirmations preserve potential winning lines and playable Monopoly tactics.

On the recorded first sixteen games the screen flagged ten completed terms, including both seven-card examples, game six sales 188 and 199 and game sixteen sales 107 and 319. This test evaluates terms at the observed decision prefix. Responding differently earlier could change whether a later deal is available.

## Validation plan

The [six unit tests](../tests/test_rfund.py) cover shared numbers, the robber, short banks, exact roll probabilities, ports, scarce input replacement, crossing sale directions, winning confirmations, late-game guards and menu order. The frozen source hash starts with `fca75072c20b`. The initial matched pilot targets 64 boards each against Normal, Mixed, Transfer and Resistant using archived control results. Verify the first control board in each field before accepting the comparison. All 256 seats use matched random streams and rotate through all four positions.

## Was building the city on roll 58 better?

A separate local reconstruction sampled 60 matched triples from the seat-filtered game sixteen position, twenty each with Normal, Mixed and Transfer opponents. The experiment compared the default continuation with a forced exchange of three sheep for ore and an upgrade at either eligible node, then returned control to frozen Auction V2. Dice, theft and development streams were matched. The starting hidden histories were sampled, so these are correlated continuations from one position.

The default won 11 of 60, the mixed-production city at node 10 won six and the wheat city at node 0 won seven. Relative to default, the mixed city gained three and lost eight wins, while the wheat city gained three and lost seven. The paired two-sided p-values were 0.227 and 0.344. There is no clear evidence for forcing either city. Fund leaves the build decision unchanged.

The next two ranked games, seventeen and eighteen, added no executed terms that crossed Fund’s screen. They provide no test of the effect of declining a sale.

## Matched pilot results

Fund won 106 of 256 games (41.4%) against 99 (38.7%) for frozen Auction V2. Eleven boards became wins and four became losses. The observed gain of 2.73 percentage points warrants independent testing. With only fifteen changed wins, the two-sided exact McNemar p-value was 0.118 and the 5,000-resample paired 95% bootstrap interval ran from 0.00 to +5.86 points. These results are insufficient for promotion.

| 64 boards per field | Frozen wins | Fund wins | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| Normal | 20 | 21 | 3 | 2 |
| Mixed | 21 | 23 | 2 | 0 |
| Transfer | 26 | 30 | 5 | 1 |
| Resistant | 32 | 32 | 1 | 1 |

The trial used seeds 2911400–2911527, 3010300–3010363 and 3510000–3510063. The first board from each field reproduced the archived winner, hero, turns, actions, market counts, hero moves and search counts. The mean game-level hero p95 was 49.42 ms, with the slowest observed decision at 521.89 ms. Archived controls had a mean p95 of 41.83 ms under different load. Own-turn deals declined from 10.86 to 10.72 per game and net cards from 5.14 to 4.94. Development purchases rose from 5.23 to 5.33. All three approximate paired intervals include zero.

### Separate first-city ablation

Across 200 earlier stress traces I checked 1,005 development purchase prompts. A scratch policy considered replacing the purchase only before the first city and below seven actual points, when a city was currently affordable but spending on development would push the four-roll city funding forecast below 50%. It selected the first port conversion toward the city or the highest-production available upgrade, leaving other decisions to the frozen player.

Fifteen prompts in eleven boards changed. Replaying all eleven boards yielded three gains and one loss, with exact two-sided paired p = .625. These exploratory results and the single-position continuations point in opposite directions. Neither supports a mandatory city upgrade, and the ablation remains separate from Fund.
