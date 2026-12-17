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
