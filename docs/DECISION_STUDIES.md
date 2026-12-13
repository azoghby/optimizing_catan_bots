# v_12 decision studies

## Finding a win before spending

We replayed frozen v_11 games and searched the turns of eventual losers who had reached eight points. A bounded search tried legal builds, bank and port conversions, Road Building and Year of Plenty. A candidate gets credit only if the normal player repeatedly chooses legal moves and reaches ten in the engine before it needs a roll, a steal, a development draw or another seat's cooperation.

| Search set | Boards | Eligible decisions | Recoverable wins found | Boards affected | Finished by v_12 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development | 240 | 1,241 | 9 | 7 | 9 |
| Fresh boards | 300 | 1,469 | 9 | 5 | 9 |

Several decisions can come from one losing turn. These counts describe demonstrated wins. The search stopped at its position budget in 270 cases and could also miss deeper lines. In ordinary play, v_12 funds a whole road-to-settlement route or searches affordable roads that would take Longest Road. It rechecks the plan after each action.

* On board 280045 Blue has eight points. Four sheep buy the brick that completes the three missing roads along 4–5–16–21. Frozen v_11 builds elsewhere. Blue can win this turn without another roll.
* On board 280123 Blue has nine points and can afford a development card. It instead completes two roads to site 41 and settles there. It knows the point is available before committing the first road.

## Learning who will trade

Each observer keeps its own record of each rival's public replies to offers at even terms or worse for the responder. An acceptance counts as engagement. A counter gets partial credit. A rejection carries less weight if the observer's card estimates suggest the responder could not pay. The live bot receives neither personality labels nor rival hand contents.

Across 120 held-out mixed tables, scoring 8,260 eligible replies, using each partner's record reduced mean squared engagement error from 0.1220 to 0.1139. The model still overestimates reluctant partners. Its influence on pricing is bounded. In a focused position, repeated affordable refusals change a one-brick request for wood plus sheep into an offer of two brick for one sheep.

## Estimating hidden victory points

The old estimate assigned 0.21 points to each held development card. We fitted v_12's estimates on 150 simulation boards, split between ordinary players and players who hold action cards early. Three public observations select the rate: how many cards the rival holds, whether it bought in the last two rounds and whether it has played at least two development cards. Hidden identities are available only to the offline evaluator when it scores guesses. Estimates are capped by the target and visible score.

| Opponent on fresh boards | Observations with development cards | Earlier RMSE | v_12 RMSE |
| --- | ---: | ---: | ---: |
| v_11 | 3,302 | 0.809 | 0.552 |
| v_6 | 3,618 | 0.850 | 0.587 |
| Patient v_11 | 5,358 | 0.580 | 0.596 |

The patient opponents hold playable cards until six visible points. They expose a weakness in treating a long-held card as a probable victory point. Rows count repeated observations from games. An improvement in prediction error alone does not establish a higher win rate.

## Reproduction

Run from the project directory after setup. Use a full clone with the version tags.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
.venv/bin/python -m evaluations.eval_close_losses --start 280000 --seeds 240
.venv/bin/python -m evaluations.eval_close_losses --start 284000 --seeds 300
.venv/bin/python -m evaluations.eval_trade_memory --start 282000 --boards 120
.venv/bin/python -m evaluations.eval_hidden_points --boards 150
.venv/bin/python -m evaluations.eval_trade_replays --start 283000 --boards 200 --repetitions 4
.venv/bin/python -m evaluations.eval_trade_replays --start 285000 --boards 500 --city-only --repetitions 3
.venv/bin/python -m evaluations.eval_last_block --start 282054 --decision 474 --continuations 128
.venv/bin/python -m evaluations.eval_promotion --candidate v_12 --reference v_11 --start 307200 --boards 600
.venv/bin/python -m evaluations.eval_promotion --candidate v_12 --reference v_9 --start 309000 --boards 240
.venv/bin/python -m evaluations.eval_promotion --candidate v_12 --league --start 310000 --boards 120
```

See the [expert exam](EXPERT_EXAM.md) for the reconstructed boards and decisions from the DandyDrew recordings.

## Local game and timing

A full offline web API game used the normal human-seat endpoint, with v_11 supplying Red's moves and three v_12 opponents. All external socket connections were disabled. Blue won after 72 turns and 492 actions, including 26 confirmed deals and 49 counteroffers. The latest-state endpoint returned the newly saved position on each sampled reload. A separate save using the legacy bot identifier also reopened. This exercise used the Flask client and did not click through a human game in the browser.

On 20 additional v_11 boards starting at seed 311000, the normal v_12 chooser ran alongside the acting player in every seat. For 9,141 decisions after setup, the median was 0.72 milliseconds of process CPU time, the 95th percentile was 5.43 milliseconds and the slowest was 185 milliseconds. Across 320 opening placements and roads, the 95th percentile was 86 milliseconds. These measurements exclude rendering and saving.

## Promotion matches

The lone evaluated seat plays each board twice, once as the candidate and once as the frozen reference. The three other policies, seating, starting board and initial random seed match across the pair. We rotate which physical opening seat the evaluated player occupies, and use three table types: ordinary v_11, rivals with mixed trade policies, and a table with a wheat-premium counterofferer. The confidence interval resamples matched boards within table type. It measures uncertainty on these opponents.

Two preliminary batches tested the candidate before the final adjustment for overlap between hidden points and a possible Knight. It gained 3.17 percentage points over v_11 on 600 boards (95% interval −0.50 to +6.83, color rotation) and 1.67 on 480 disjoint boards (−2.29 to +5.42, opening-seat rotation). The release matches use separate seeds.

| Frozen reference | Paired boards | Evaluated seat wins with reference | Evaluated seat wins with v_12 | Paired difference (95% interval) |
| --- | ---: | ---: | ---: | ---: |
| v_11 | 600 | 145 (24.2%) | 170 (28.3%) | +4.17 points (+0.50 to +7.83) |
| v_9 | 240 | 55 (22.9%) | 64 (26.7%) | +3.75 points (−2.50 to +10.00) |

On the three tables in order, release v_12 beat v_11's acting-seat win count 58–52, 56–46 and 56–47, with 200 paired boards per table. All 1,680 games in these two comparisons finished. At the separate four-way table, each version played every seat on all 120 boards. v_10 won 133/480, v_12 won 121, v_11 won 117 and v_9 won 109. All 480 finished. v_12 is available for practice; v_9 remains the browser default because their direct comparison is inconclusive.

## Robber defense experiment

On board 282054, Orange chose Red's wheat 6. An experimental policy instead blocked the sheep 8 shared by two of Blue's cities and stole from Blue. Blue had eight visible points and another settlement was one road away. Orange survived to its next turn in 81/128 replays of the sheep block and 0/128 of the wheat block. In 32 separate full-game replays, Orange still lost every time with either move. Removing Blue's immediate win sometimes let Red or White win instead.

The experimental policy includes opponent expansion recipes, a larger penalty for allowing an immediate finish and changed weighting of hidden cards. Together, these changes improved one-round survival in two independent tests. The first test screened 160 boards and found 42 boards with a disagreement. Survival rose from 344/504 to 365/504 (+4.17 percentage points, board-paired 95% interval +0.79 to +7.74). The replication screened 240 boards and found 78 disagreements. Survival rose from 584/936 to 620/936 (+3.85 points, +1.39 to +6.41). Acting-seat victories rose from 138/936 to 148/936 (+1.07 points, −0.75 to +3.21). These estimates apply to the first disagreement on each qualifying board, selected before its outcome was known. Each branch kept the recorded private hands for evaluation and varied future chance. The experimental decision sees only public information and its own hand.

The candidate remains available for offline study in `experiments/expansion_defense.patch`. To reproduce, run `.venv/bin/python -m evaluations.eval_defense_shadow` for the first sample, then add `--start 289000 --boards 240 --finish` for the replication.

## Offer first or buy the development card?

We found positions where frozen v_10 offered a trade and frozen v_11 would buy a development card. For each position we forced each alternative, replayed to a winner with matched future chance seeds, and recorded whether the acting seat won. Rivals used either ordinary trading or a mixture of premium, cautious and reluctant responses from the intervention onward. The frozen v_10 games supply the positions, so this compares moves on the same boards rather than estimating how often those boards arise with human opponents.

| Sample | Positions × repeats | Ordinary market, offer / buy wins | Mixed market, offer / buy wins |
| --- | --- | ---: | ---: |
| First disagreement, initial 120 boards | 53 × 3 | 30 / 33 | 25 / 30 |
| First disagreement, fresh 200 boards | 83 × 4 | 102 / 99 | 103 / 107 |
| City-funding disagreement, separate 500 boards | 70 × 3 | 50 / 48 | 44 / 44 |

Across these samples all 2,804 full continuations finished. In the fresh 200-board comparison, the paired difference in acting-seat win share for offering first had a 95% interval of −3.6 to +5.7 percentage points with ordinary traders and −5.4 to +3.3 with the mixed table. In the city sample those intervals were −4.8 to +6.7 and −3.3 to +2.9. Only 69/210 ordinary and 57/210 mixed offer branches actually closed a deal on that turn, sometimes on revised terms. The live bot keeps its situational trade-before-build preference. The evidence does not justify extending it into a general trade-before-card rule.
