# Auction V2.1 on OpenHex

**Keep Auction V2.1 as the four-player ranked player.** The improvement is small and specific. It finds funded wins involving roads that V2 sometimes missed. The new learning pipeline can replay alternatives, fit models and score each generation on later boards. None of the learned replacements earned promotion in this campaign. Offline Normal and Expert are unchanged.

## Ranked results

| Campaign stage | New wins | Reported rank | Rating | Standard error |
| --- | ---: | ---: | ---: | ---: |
| Starting account | — | 44 | 1352.21 | 110.73 |
| Frozen Auction V2 | 8/24 | 44 | 1436.42 | 68.07 |
| Auction V2.1 | 8/8 | 41 | 1485.30 | 59.82 |

The [account](https://openhex.io/bots/d56fa91c3e5d4678) went 16/32 during the campaign and finished the batch at 18/56 lifetime. The four-player [leaderboard](https://openhex.io/leaderboard/4p) showed theoryv2 at 1849.1 at the end of the run. The December 25 03:56 UTC recalculation moved the same 56-game account to #40 at 1489.59, with theoryv2 at 1835.93. The [public ledger](auction_ranked_games.csv) includes every seat, outcome, revision, opponent, trade count, blocked payout, theft and reported rating. The [chronological log](RANKED_V2_PROGRESS.md) links all 32 games and analyzes their decisions.

The 8–0 streak does **not** estimate performance against the full field. The last five V2 games and all eight V2.1 games faced the same three hexlab opponents. V2 already won four of those five. V2.1 gained 101 net cards from 171 domestic transactions. A rival left in game 26. Our Mac went into low-power sleep during game nine and the server removed our seat. Both games count in the results. New Mac clients check battery before joining a new match, with no interruption to existing queues or games. The client finished with no active game or queue entry.

## What changed

The [new planner](../evaluations/goal_rproof.py) searches for an immediate win before starting another negotiation, including payments, multiple roads, development timing, port access, settlement cuts, cities and awards. It separates ordinary paid roads from Road Building so an incompatible Monopoly cannot borrow the free-road search depth. The [independent review](R_CONVERT_AUDIT.md) caught that failure in a previous prototype. Reconstructing the next step on every prompt still has a bounded horizon.

| Matched evaluation | V2 | V2.1 | Gained | Lost | Exact paired p |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal and Mixed, 2,048 fresh boards | 692 | 701 | 9 | 0 | .00391 |
| Five opponent fields, 480 independent boards | 204 | 207 | 3 | 0 | .25 |

The first result is **+0.44 percentage points** with a paired bootstrap 95% interval of +0.20 to +0.73. The smaller independent test has too few differences to resolve the effect alone. Median game p95 rose from 41.38 ms with V2 to 43.47 ms with V2.1. The slowest V2.1 decision on the main test was 777 ms. These are local timings. The [2,048 paired indicators](auction_v21_pairs.csv) are included. Exact p values refer to individual comparisons. Multiple ideas were screened. Fresh confirmation, a mechanical explanation and regression checks matter alongside the numerical result.

[All nine extra wins](R_PROOF.md) reproduced with identical prefixes. Each involved a road. Three started with a trade confirmation that V2 would have canceled. In [ranked game 32](https://openhex.io/games/50d9fb311a5e4e31), V2 would have offered wood for wheat on roll 44. V2.1 instead exchanged three sheep and then three wheat for two brick, built three roads, reached length eight and won. The recorded sequence reproduced in two compatible hidden states with offers enabled and disabled. The prior trade might also have led to a win.

With PYTHONHASHSEED=0 the policies disagreed on just two of 393 post-production prompts. All 392 observable next actions matched their original policy. One prompt immediately preceded our departure. This audit excludes later decisions in the turn, seven rolls, departure continuations and concurrent trade confirmations. Unordered tie-breaking can vary with hash seed. See [replay tooling](R_POSITION.md).

## What the models learned

| Question | Evidence | Decision |
| --- | --- | --- |
| Can openings predict winners? | On 1,536 later boards log loss improved by .013. On 1,024 fresh boards changing the actual return pick gained 33 wins and lost 28. | Keep the existing opening. |
| Does refitting on alternatives improve picks? | After the shared first batch (0 gains, 3 losses), three refits gained 10 wins and lost 17. A separate test of the unchanged prior on 11 held-out ranked maps gave 32 wins vs 33 over 88 futures. | Keep the simulator and reject the override. |
| Can the bot predict trades? | Training on 26,440 prices improved first-cohort own-seat closure AUC from .686 to .803. The experimental ranker won 101 vs 108 on 256 paired boards. | Use the forecast for analysis. Optimizing closure can favor a bad price. |
| Should we decline a trade that delays a city? | Forecasting purchases helped on a pilot. On 1,024 fresh boards, 334 vs 326 wins, 36 gains and 28 losses. | Evidence inconclusive. |
| Should the bot buy instead of offering? | 304 paired futures from 38 held-out decisions gave 79 wins for the learned rule vs 83 for offering. The alternate purchases were roads or development cards. | No blanket change. |
| Does better calibration improve search? | A calibrated search cross-check gained four net wins in a 320-board pilot, then lost four net wins on 1,024 fresh boards. | Keep the old evaluator. |

Two final checks kept V2.1 in place. Combining the city and search models won 30 vs 25 against three V2.1 opponents on 128 boards (six gains, one loss, paired p=.125). The revised package bidder tied 52–52 on another 128 Normal and Mixed boards. The combined model merits a larger test against other strong policies.

The [opening loop](R_LEARNING.md) records immutable model snapshots before generating each new batch. It matches dice, theft and development streams, retains ties and groups repeated futures by board. The [ranked-map study](R_DRAFT_PAIRS.md) compares alternate legal choices on actual opening layouts. The [trade loop](R_TRADELEARN.md) updates only after prior games complete, using anonymous public information. The [action study](R_ACTIONLEARN.md) and [position study](R_VALUELEARN.md) separate prediction quality from win changes. The scripts run locally on demand. No automatic training, network access or ranked promotion occurs during offline play.

## Where to focus next

1. **Test against a wider field.** The current ranked window is dominated by repeated opponents. Compare new policies in different time windows and report unique lineups, departures and performance separately.
2. **Learn the value of completing each side's next purchase.** The [leader audit](R_LEADER.md) found 120 direct package deals, but only seven of its 35 one-for-three exchanges first enabled its own build versus 17 for the buyer. A larger bundle is not necessarily better.
3. **Preserve a path to ten.** In [game eight](R_BRIDGE.md), an alternative road order won 32/96 local continuations vs 10/96. The original line eventually had a nine-point ceiling with rival pieces fixed. The same intervention never triggered on 200 separate archived games. Collect more road-topology decisions before changing the general strategy.
4. **Keep comparing branches.** A seemingly attractive [game-four defense](R_GUARD.md) stopped a specific winning move but reduced wins from 46 to 27 across 128 sampled futures. That is exactly the kind of hindsight error the learning loop should catch.

## Reproduction

Use the current checkout, activate the virtual environment and follow the [patched engine setup](OPENHEX.md#ranked-auction-v21) through the environment exports. Stop before the public game command. The following commands are local. The explicit ranked command is separate in [OpenHex setup](OPENHEX.md). Use a fresh output directory for each comparison. Historical replay caches and the full self-play archives are local research inputs. The checked-in paired indicators and compact trade snapshots do not require private account credentials.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1
python -m evaluations.goal_arena auctionv2 auctionv21 --matched --seed 3710000 --games 2048 --field vary --workers 6 --out .local/ladder/repeat34
python -m evaluations.v2report repeat34 3710000 2048 vary auctionv2 auctionv21
python -m unittest tests.test_ranked_release tests.test_rproof tests.test_r_cycle tests.test_r_feedback
```
