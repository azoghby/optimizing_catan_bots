# OpenHex four-player research results

December 23, 2026 · 00:47–10:05 UTC · research/openhex-ladder

**Expert reached rank 42. First place remains open.** The [public profile](https://openhex.io/bots/d56fa91c3e5d4678) started unranked at 0 wins in 3 games, rating 1387.0 with standard error 205.0. After 17 more games it had 1 win in 20. At the [09:56 UTC ladder refresh](https://openhex.io/leaderboard/4p) Expert had 1322.2 with standard error 133.4. Leader daddy-o-0.8 had 1758.6 with standard error 25.0. Different policies, repeated opponents and a small sample make the ranked record unsuitable for comparing revisions. All new matches completed. No departure or timeout event appeared in those replays.

**Keep the current release.** Expert at b90b0bc is the reference policy. Fastsearch at 60b172c is the best-supported efficiency improvement. It makes the time spent on difficult moves more predictable. No challenger established an overall win-rate gain. The research code, patched simulator and experimental policies remain separate from the public browser game.

## What changed

- The isolated Longest Road repair reproduced all 4,454 public road positions. The original disagreed on 151, including 41 holder errors. See the [audit and installation notes](LONGEST_ROAD_PATCH.md). The bridge also checks blocked road endpoints and preserves a legal tactical move when a simulation cannot construct a nonterminal hidden hand.
- Fastsearch tracks resources from the acting player's filtered event history and compares actions using four paired one-round simulations. In the independent trial it completed all four comparisons at all 5,847 forks. Expert completed fewer than two at 707 of 5,905. Maximum measured decision time fell from 1,569 to 385 ms. Typical latency barely changed, with median within-game p95 of 17.6 and 18.1 ms respectively.
- The robber experiment models the purchases a victim could make after each plausible theft, including port recovery and turn order. The closing policies search for winning trade confirmations, road captures, city payments and development card sequences. Tests cover two cases where Expert canceled a winning exchange. The [ending study](OPENHEX_ENDINGS.md) explains why one more city can strand a player on nine.
- The [trade audit](OPENHEX_PRICING.md) identified 206 executed deals across 17 games. Expert recorded 157 acceptances of rival terms and 108 completed rival original offers. The remaining 98 completed deals were Expert's own original offers, its counters or rival counters. A trade acceptance alone does not transfer cards. Concurrent stale trade responses occurred and the client refreshed. The [port and Monopoly study](OPENHEX_CONVERSION.md) includes a reference-engine alternative that achieves the same hand without supplying a rival.

## Local results

33,952 simulated games comprise 6,144 native runs, 768 alternative futures from four replay openings and 27,040 reference-engine games. These counts include multiple policies per board. They exclude smoke tests and the abandoned partial rerun. The [log](OPENHEX_PROGRESS.md) lists the complete experiments, archived training data, research citations, seeds, timing and rejections. See also the [leader study](OPENHEX_COMPETITION.md).

| Selected trial | Boards | Expert wins | Candidate wins | Difference in percentage points, 95% paired interval |
| --- | ---: | ---: | ---: | ---: |
| Post-theft block, R8 | 640 | 164 | 168 | +0.62 [−2.34, +3.75] |
| Combined finishline, R8 | 640 | 164 | 176 | +1.88 [−1.88, +5.62] |
| Revised finishline, R9 | 640 | 163 | 164 | +0.16 [−3.75, +4.22] |
| Selective, three Expert opponents, R10 | 384 | 94 | 100 | +1.56 [−3.91, +6.25] |
| Selective, varied opponents, R11 | 640 | 166 | 166 | 0.00 [−3.75, +3.75] |
| Combined price changes and threat checks, R12 | 768 | 189 | 190 | +0.13 [−3.39, +3.65] |
| Fastsearch, independent R13 | 2,048 | 504 | 514 | +0.49 [−1.51, +2.54] |

The independent test held board, seat, opponent field and random streams fixed within each pair. A different choice can change when a stream is consumed. Seats rotate, with four-game blocks alternating Normal and mixed trading styles except in R10. Timed search varies with machine load. Intervals resample paired board differences 2,000 times. Exploratory comparisons are subject to selection bias. Gains in the last trial were four games against Normal and six against mixed opponents.

## Ranked ledger

A star marks the winning rival. Rating and standard error are immediate postgame snapshots and can lag the ladder. Revision identifies the client checkout at game entry. The practice row uses the control. Maximum milliseconds come from the public replay. The [progress log](OPENHEX_PROGRESS.md) reviews every new loss. The [original handoff](OPENHEX.md) covers the first three.

| Game | Policy and commit | Seat | Points | Deals | Max ms | Rating ± SE | Opponents |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| [4](https://openhex.io/games/8b326fc091684644) | tactics e98cd52 | red | 6 | 6 | 1256 | 1388 ± 205 | Nimbus-v6, puffer-4p-v12s\*, The-Longest-Roadman-v0 |
| [5](https://openhex.io/games/c1b2d9ccbd9c4f0a) | inference a080649 | red | 7 | 7 | 1312 | 1357 ± 199 | daddy-o-lite, The-Longest-Roadman-v0, Nimbus-v6\* |
| [6](https://openhex.io/games/9660a6cbf218496a) | defense 88b6d73 | white | 5 | 16 | 1294 | 1327 ± 194 | puffer-4p-v12s\*, 2s-Damara-Jax, theoryv1 |
| [7](https://openhex.io/games/5453c2fea56e41d7) | practice 70595d7 | white | 4 | 14 | 1266 | 1312 ± 192 | The-Longest-Roadman-v0, daddy-o-1.0\*, Nimbus-v6 |
| [8](https://openhex.io/games/5d11e0d29c1b4ecd) | secure 70595d7 | orange | 10 | 8 | 1253 | 1312 ± 192 | Nimbus-v5, daddy-o-1.0, The-Longest-Roadman-v0 |
| [9](https://openhex.io/games/6017857e1dda475e) | secure 70595d7 | red | 9 | 19 | 1264 | 1434 ± 144 | The-Longest-Roadman-v0\*, theoryv1, daddy-o-1.0 |
| [10](https://openhex.io/games/b8bc2dbd0f064cc2) | fastsearch afc06d0 | orange | 4 | 6 | 144 | 1434 ± 144 | The-Longest-Roadman-v0, daddy-o-1.0\*, theoryv1 |
| [11](https://openhex.io/games/449bc8e38fdd4d5a) | fastsearch 165ce6d | white | 9 | 13 | 180 | 1410 ± 141 | theoryv1, daddy-o-1.0\*, The-Longest-Roadman-v0 |
| [12](https://openhex.io/games/47648e42196a4056) | secure 165ce6d | blue | 7 | 11 | 1256 | 1399 ± 140 | theoryv1\*, daddy-o-1.0, The-Longest-Roadman-v0 |
| [13](https://openhex.io/games/d59a0f00d5b743ed) | secure 165ce6d | white | 5 | 10 | 585 | 1391 ± 139 | theoryv1\*, Nimbus-v6, The-Longest-Roadman-v0 |
| [14](https://openhex.io/games/e254e1de9dfb44bd) | secure 165ce6d | red | 8 | 16 | 1275 | 1380 ± 138 | The-Longest-Roadman-v0\*, theoryv1, Nimbus-v5 |
| [15](https://openhex.io/games/de95b456750f4062) | finals a1fb14f | blue | 5 | 13 | 130 | 1367 ± 137 | The-Longest-Roadman-v0, theoryv1\*, Nimbus-v5 |
| [16](https://openhex.io/games/d1798422754d4cd3) | finals bee99c5 | white | 5 | 12 | 191 | 1359 ± 136 | The-Longest-Roadman-v0, Nimbus-v6, theoryv1\* |
| [17](https://openhex.io/games/8d93e0a0ad9147ac) | finals bee99c5 | blue | 6 | 12 | 205 | 1352 ± 136 | theoryv1, The-Longest-Roadman-v0\*, daddy-o-1.0 |
| [18](https://openhex.io/games/b8c01bdde14444ae) | finishline 0e72a85 | red | 4 | 18 | 326 | 1343 ± 135 | The-Longest-Roadman-v0, Nimbus-v5, theoryv1\* |
| [19](https://openhex.io/games/469116af2d8c4108) | finishline 7a5184d | white | 6 | 13 | 107 | 1338 ± 135 | theoryv1\*, Nimbus-v6b, The-Longest-Roadman-v0 |
| [20](https://openhex.io/games/e295316234b045aa) | finishline 7a5184d | orange | 8 | 12 | 241 | 1334 ± 134 | CatanBot-V14\*, The-Longest-Roadman-v0, Nimbus-v5 |

## Reproduce and resume

Use the [local setup](OPENHEX.md#run-a-local-check), activate the virtual environment and use the pinned OpenHex engine. The three public audits require no account. The confirmation command below uses a fresh output location.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1
sh evaluations/goal_engine.sh
export PYTHONPATH="$PWD/.local/ladder/engine/catanatron:$PWD:$PWD/.upstream/catanatron:$PWD/.local/openhex/ref/firebase/functions:$PWD/.local/openhex/ref/bots"
python -m evaluations.goal_fieldreport
python -m evaluations.goal_dependencies
python -m evaluations.goal_premium
python -m evaluations.goal_arena expert fastsearch --matched --games 2048 --workers 8 --seed 1610000 --out .local/ladder/replication
```

545 tests passed on the patched runtime. Raw trial data remain local. The three audits download the fixed 17-game sample. The full run summary command in the log requires local trial files.

**Next experiment** — reproduce the ladder's trading behavior before tuning more policies. In the same 17 games Expert earned 28.80 cards per 36 rolls against 28.84 for the other seats, yet completed 3.59 deals on its own turn against their 5.94. It completed 8.53 on other turns against 4.29. Focus on how much each trade advances a purchase before the partner can spend. Fit a response model from separate public matches, split by opponent and whole game, and validate on held-out opponents. Check that the simulated field reproduces the timing of deals and development purchases. Start matched trials at seed 1710000 in a fresh r14 directory. Compare Expert, fastsearch and one new candidate. Before more ranked play, require independent evidence of improved decisions or wins, recheck the client queue and use a single client. Do not promote a policy on a single close replay.
