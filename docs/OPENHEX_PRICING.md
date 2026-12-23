# Where the extra cards went

Expert sent **29 more cards than it received** across 206 completed player exchanges in ranked games 4–20. The biggest net outflow came from accepting offers on other players' turns. Counteroffers initiated by Expert recovered ten cards net.

| Completed exchange from Expert's perspective | Deals | Cards received minus cards sent | Paid two for one | No recorded use by turn end among those payments |
| --- | ---: | ---: | ---: | ---: |
| Accepted the active player's original offer | 108 | −22 | 29 | 12 |
| Active player took Expert's counter | 37 | +10 | 1 | 1 |
| Expert confirmed its own original offer | 39 | −15 | 23 | 10 |
| Expert took another player's counter | 22 | −2 | 5 | 4 |
| Total | 206 | −29 | 58 | 27 |

Only executed exchanges count. Each trade is classified by the initiating seat and whether the accepted price was a counter. Removing that trade alone, hold the other transactions, production, thefts and purchases fixed. A payment shows no recorded use if Expert could cover every recorded outflow through the end of its current or next active turn without the acquired card. This includes cases with duplicate cards. The audit cannot value a future plan, a discarded alternative offer or a changed opponent response. It does not assign win probability to individual deals.

## Which premiums to test

Expert's own original offers paid two identical cards for one on 11 occasions. Seven had no recorded use that turn. When Expert sent two different cards for one, only three of 12 had no recorded use. In [game 20](https://openhex.io/games/e295316234b045aa) Expert held four brick on roll 34. Its first offer sent two brick to White for one wheat. Expert could buy nothing with the resulting two brick and wheat. White needed the payment to follow its recorded road purchase on roll 35. The experimental policy opens at one brick for wheat in this situation. Whether White would accept is unknown.

On the other hand, 11 of 29 premium payments on incoming original offers were needed for a recorded settlement or city through the next turn. In [game 13](https://openhex.io/games/d59a0f00d5b743ed) offers 34 and 36 on roll nine secured ore and wheat for a city on ten. Declining every premium would miss opportunities to turn surplus into a point.

The trial in [goal_premium.py](../evaluations/goal_premium.py) applies only to identical pairs in ordinary four-player games before Expert reaches eight actual points. It preserves purchases, including those funded by a bank or port conversion, and hands above the discard limit. On an incoming offer it also preserves a price that moves a project within one missing card. Otherwise it declines speculative premium accepts and reduces the price of a first outgoing premium bid. Follow-up prices, mixed payments and confirmations are unchanged. In a self-play test, check wins and legal moves before treating card savings as beneficial.

## Reproduce

Use the [development environment](OPENHEX.md) with the 17 completed session summaries in `.local/ladder/ranked` and matching public replay files in `.local/openhex`. [The research log](OPENHEX_PROGRESS.md) links to the games. Replays use `https://openhex.io/api/games/{id}/replay`. The report reads the set of available game IDs, so limit it to games 4–20 for this sample.

```sh
python -m evaluations.goal_premium
python -m unittest tests.test_goal_premium tests.test_goal_liquidity tests.test_goal_swing
```
