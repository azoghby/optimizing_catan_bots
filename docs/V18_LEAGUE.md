# Experimental strategy league

The practice bot stays on v17. The league tests one change at a time. The main comparison measures v18 against v17. Each specialist comparison measures the additional effect of that one change on top of the same v18 model. The reports also include direct results against v17.

## Experiments

- **Opening** keeps the five highest-ranked return settlements, then compares the chances of funding a point on each of the first three turns. Each site faces the same 512 dice sequences. Future blockades, discards, robber moves, shortages and player trades are omitted.
- **Planning** considers waiting instead of buying development when close to a city. It evaluates 512 two-round paths with ports and discard risk. It leaves immediate point builds, army threats and close finishes alone. Production and the robber position stay fixed.
- **Offers** uses the [opponent response model](V18_TRADES.md). Before a development purchase it looks for a one-for-one offer that funds a city or a connected settlement while keeping the purchase affordable. It selects the terms with the highest predicted acceptance by any one responder, requiring at least 15%. This cutoff is experimental. It avoids repeat offers and visible eight-point threats. A predicted acceptance does not guarantee confirmation.
- **Endgame** compares city sites at eight points. After the upgrade it estimates the chance of funding the last point over four rolls, including bank and port trades. It assumes sites and bank supplies stay available.

## How comparisons work

A 16-board block crosses four focal seats with four lineups. The lineups use three v17 opponents, varied trade policies, a weighted random opponent with two other bots, and a historical table of v7, v15 and v16. Historical source comes from the pinned local Git revisions. Every 48 boards rotate all opposing seats. All policies face the same initial board and the same dice stream per roll index. Steals, draws and game length can diverge after actions change.

Each report records the model digest, opponents, winners, first changed action families, latency and paired outcomes. A change of location can keep the same action family. An incomplete pair invalidates the overall difference. The 95% Hoeffding intervals are conservative and apply to individual comparisons. These exploratory screens have no automatic promotion authority.

## Initial screening

Using the original 251-position model, the 48-board screen starting at 18510100 produced 14 wins for v17 and 13 for v18. Opening changed five games and gained one win. Planning changed one game without changing the focal outcome. Endgame never triggered. A separate 32-board screen starting at 18510300 produced seven v17 wins and nine v18 wins. Offers changed one game with no net win change. A 16-board integration check starting at 18510000 also consumed those seeds. Treat the screens as coverage checks.

To investigate rare cases, the recheck command selects the first changed decisions on distinct validation seeds without consulting outcomes. It samples new hidden worlds, plays both first moves with the same future per world and uses v17 continuations for every seat. Opening cases use the second placement round from archived boards. Other specialist cases use the archived index. These results describe changed actions only. Futures from one game are correlated, and a gain here cannot establish a whole-game win rate.

The initial targeted recheck used eight fresh worlds per source position. Totals count changes in the acting seat’s win outcome. A tied outcome can mean that the actor won both branches or lost both.

| Rule | Distinct positions | Gained | Lost | Positions with net gains | Positions with net losses |
| --- | ---: | ---: | ---: | ---: | ---: |
| v18 midgame | 8 | 7 | 4 | 3 | 1 |
| Opening | 8 | 11 | 8 | 4 | 4 |
| Planning | 8 | 6 | 11 | 2 | 4 |
| Offers | 8 | 6 | 7 | 3 | 3 |
| Endgame | 6 | 6 | 3 | 3 | 0 |

The opening gain is sensitive to a single position with four extra wins. Saving for a city sometimes gave up a more valuable development card. The endgame rule deserves more cases, but only six of the eligible validation games produced a change. Keep these rules separate from the default bot.

## Frozen checkpoint

The first 512 newly labeled decisions combined with legacy examples yielded 713 unique training decisions on 607 seeds and 11,832 full-game branches. On seeds 18511000 through 18511095 this model changed play on 73 boards and won 27 to v17’s 21. Nine games became wins, three became losses. The wide 95% interval for the difference spans −21.5 to +34.0 percentage points. This is an exploratory screen. The separate 384-board comparison starting at 18512000 used the identical model digest. It won 116 games to v17’s 104, gaining 37 and losing 25. The observed gain was 3.125 percentage points with a conservative 95% interval from −10.7 to +17.0 points. The v18 and v17 95th percentile decision times were at most 11.5 and 11.3 ms under concurrent load.

| Opponents | v17 wins | v18 wins | Paired boards |
| --- | ---: | ---: | ---: |
| Three v17 players | 18 | 24 | 96 |
| Varied trade styles | 25 | 27 | 96 |
| Weighted random mix | 33 | 33 | 96 |
| Older versions | 28 | 32 | 96 |

The first seat dropped from 31 to 29 wins. The fourth seat accounted for seven of the twelve net wins. These slices are exploratory. No policy was promoted.

To compare two checkpoints on the same boards, supply `--model` and `--reference` together. The report compares the primary model to v17, then the reference to the primary model and to v17. The control run starting at 18513000 used identical files and yielded identical choices and outcomes for both checkpoints across all 16 boards.

## Scaling and opponent mix

On 192 new boards starting at 18514000, v17 won 48 games, the 512-position checkpoint won 56 and the 1,024-position checkpoint won 54. The latter used 1,225 training decisions from 927 seeds and 18,376 branches. The larger model changed play relative to the smaller model in 113 games, gaining ten wins and losing twelve. More labels alone did not guarantee a stronger policy.

We kept the 512-position model frozen for a separate 768-board comparison starting at 18515000. It won 212 games (27.60%) versus 183 (23.83%) for v17. The board pairs included 77 gains and 48 losses. The conservative 95% interval ranged from −6.03 to +13.58 percentage points. The p95 decision time was at most 10.2 ms compared with 10.1 ms for v17 during concurrent simulation.

| Opponents | v17 wins | 512-position wins | Paired boards |
| --- | ---: | ---: | ---: |
| Three v17 players | 40 | 42 | 192 |
| Varied trade styles | 44 | 45 | 192 |
| Weighted random mix | 54 | 67 | 192 |
| Older versions | 45 | 58 | 192 |

The mixed and historical lineups accounted for 26 of the 29 net wins. The most relevant practice matchup with three v17 opponents gained just two wins. All four seat totals improved in this run. The conservative lower bound is still below zero, and we have no corresponding human benchmark. Keep v17 as the default.

## Full replay batch and self-play

The 2,048 new training positions came from 1,285 seeds. All matched the intended training prefix and had four sampled worlds. Their 26,420 branches combined with older examples after deduplication to give 2,248 decisions, 1,365 training seeds and 31,664 branches. On 12 distinct changed validation positions with 12 new worlds each, the model gained 13 wins and lost seven. This targeted result did not predict the size of the effect in complete games.

| Fresh boards | v17 | 512-position parent | Challenger |
| --- | ---: | ---: | ---: |
| 192 starting at 18516000 | 43 | 51 | 44 with 2,048 new positions |
| 192 starting at 18517000 | 37 | 51 | 50 with 64 self-play games added to the parent |

The [self-play cycle](V18.md#train-the-next-generation-from-self-play) used a separate training block starting at 19000000. Across 64 completed four-seat parent games there were 3,542 eligible decisions. One sampled decision per game yielded 908 matched branches. The parent chose a different action from v17 in 17 sampled positions. The child used 777 total training decisions from 671 seeds and 12,740 branches. It changed play relative to its parent on 90 of 192 fresh boards, gaining seven wins and losing eight. The pipeline now learns from its own play. This small batch did not establish an improvement over its parent.

## Overall evidence

Across the five disjoint follow-up blocks starting at 18512000, 18514000, 18515000, 18516000 and 18517000, the identical 512-position checkpoint won 486 of 1,728 games (28.13%) versus 415 (24.02%) for v17. It converted 178 losses into wins and lost 107 former wins. This descriptive total excludes the initial screen and the identical-model control. The blocks were chosen sequentially, so the pooled result is exploratory. The conservative difference interval spans −2.43 to +10.64 percentage points.

Each lineup contributed 432 boards. With three current v17 opponents, wins increased from 89 to 98. With historical opponents, wins increased from 103 to 136. We have stronger evidence for gains against older bots than for improvements against current opponents. Keep the 512-position checkpoint as the research reference. No experimental policy is enabled in practice play.

## Repeat

Prepare the [training data and v18 model](V18.md) and install the local training dependencies. From the repository root run

```sh
export PYTHONHASHSEED=0
export PYTHONPATH="$PWD/.upstream/catanatron:$PWD/.local/v18/deps"
.venv/bin/python -m evaluations.v18_trades
.venv/bin/python -m evaluations.v18_league --start 18600000 --boards 48 --workers 4
.venv/bin/python -m evaluations.v18_recheck --variant endgame --limit 8 --worlds 8
```

To isolate a checkpoint once enough new labels exist, run `.venv/bin/python -m evaluations.v18_fit --fresh-limit 512 --output-dir .local/v18/prefix-512` and pass `--model .local/v18/prefix-512/model.json` to the league. Every worker verifies and loads that file. The recheck command uses the default model.

Use a fresh nonoverlapping seed range each time. Append `--variants` alone to run only v17 and v18, or follow it with a subset of `planning opening offers endgame`. The recheck accepts one variant or `v18`. Reports and model files stay in `.local/v18/`. Human exports are optional and scored separately.

## More self-play before volunteer testing

We extended the original 64 games to 256 and played 96 additional games focused on disagreements with v17. The 352 games were unique and all used the frozen 512-position parent. They supplied 19,616 eligible decisions, of which we sampled 352 and evaluated 4,824 action branches across matched worlds. The original 64-game child can still be reproduced byte for byte by requesting the first 64 rows.

Each new model trained on 969 positions from 863 seeds. The [uniform and mixed sampling experiment](V18.md#compare-self-play-sampling-strategies) kept the training position count fixed. The uniform child saw 44 parent overrides among its 256 selected moves. The mixed child saw 126. The number of branches differed because the legal options varied. The uniform child used 15,148 branches overall and the mixed child used 15,416.

All 1,536 games on seeds 18518000 through 18518383 finished. Each lineup contributed 96 boards, with the four focal policies playing separately on the same board.

| Opponents | v17 | Parent | Uniform | Mixed |
| --- | ---: | ---: | ---: | ---: |
| Three v17 bots | 22 | 22 | 19 | 24 |
| Varied trade styles | 29 | 36 | 29 | 29 |
| Weighted random mix | 34 | 25 | 29 | 32 |
| Older versions | 29 | 35 | 34 | 33 |
| **Total wins** | **114** | **118** | **111** | **118** |

The mixed child gained 15 wins and lost eight relative to the uniform child. Against its parent it gained 28 and lost 28. The observed difference from the parent is zero, with a conservative 95% interval of −13.86 to +13.86 percentage points. Focusing on disagreements substantially changed which games the bot won. It did not establish a stronger policy.

### Practice-only follow-up

On fresh seeds 18519000 through 18519383 we used `--practice-only` and rotated the focal policy through all four seats, with 96 boards per seat and three v17 opponents throughout. The parent won 107 games, the mixed child won 94 and v17 won 90. All 1,152 games finished. Against the parent the mixed child gained 23 wins and lost 36. Its small lead in the 96-board practice slice above did not carry over. The parent’s 4.43 percentage point gain over v17 has a conservative 95% interval from −9.43 to +18.29 points. Keep the original 512-position parent for further research and v17 for practice. No volunteer games were used.
