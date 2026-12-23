# OpenHex four-player research results

December 23, 2026 · 00:47–12:46 UTC · research/openhex-ladder

**Auction is the strongest local OpenHex challenger. First place remains open.** The [public profile](https://openhex.io/bots/d56fa91c3e5d4678) started unranked at 0 wins in 3 games, rating 1387.0 with standard error 205.0. It entered the [four-player ladder](https://openhex.io/leaderboard/4p) at rank 42 with 1 win in 20. After 21 new games it had 2 wins in 24. Four were played with Auction, which scored 10, 9, 8 and 8. All completed. The 12:41 UTC refresh placed Expert at **#41 with a rating of 1350.9 and standard error 111.4**. The leader, daddy-o-0.8, had 1761.2 with standard error 25.0. Ratings can change between matches.

**Keep Auction on the research branch.** The candidate at 1cd4385 combines fastsearch with a trading policy that explores up to twelve distinct offers per turn and compares both direct acceptances and counterprices. It doesn't make its own off-turn counters. Its last four matches involved only two closely related opponent groups. Further ranked validation is needed. Sending every bid to a human would make the offline game harder to follow. The public browser release is unchanged.

## What changed

- The isolated Longest Road repair reproduced all 4,454 public road positions. The original disagreed on 151, including 41 holder errors. See the [audit and installation notes](LONGEST_ROAD_PATCH.md). The bridge also checks blocked road endpoints and preserves a legal tactical move when a simulation cannot construct a nonterminal hidden hand.
- Fastsearch tracks resources from the acting player's filtered event history and compares actions using four paired one-round simulations. In the independent trial it completed all four comparisons at all 5,847 forks. Expert completed fewer than two at 707 of 5,905. Maximum measured decision time fell from 1,569 to 385 ms. Typical latency barely changed, with median within-game p95 of 17.6 and 18.1 ms respectively.
- The robber experiment models the purchases a victim could make after each plausible theft, including port recovery and turn order. The closing policies search for winning trade confirmations, road captures, city payments and development card sequences. Tests cover two cases where Expert canceled a winning exchange. The [ending study](OPENHEX_ENDINGS.md) explains why one more city can strand a player on nine.
- For the first 17 new games, the [trade audit](OPENHEX_PRICING.md) identified 206 executed deals across 17 games. Expert recorded 157 acceptances of rival terms and 108 completed rival original offers. The other 98 completed deals were Expert's own original offers, its counters or rival counters. A trade acceptance alone does not transfer cards. Concurrent stale trade responses occurred and the client refreshed. The [port and Monopoly study](OPENHEX_CONVERSION.md) includes a reference-engine alternative that achieves the same hand without supplying a rival.

## Local results

39,424 simulated games through R19 comprise 6,144 native runs, 768 alternative futures from four replay openings and 32,512 reference-engine games. These counts include multiple policies per board. They exclude smoke tests and the abandoned partial rerun. The [log](OPENHEX_PROGRESS.md) lists the complete experiments, archived training data, research citations, seeds, timing and rejections. See also the [leader study](OPENHEX_COMPETITION.md).

| Selected trial | Boards | Control wins | Candidate wins | Difference in percentage points, 95% paired interval |
| --- | ---: | ---: | ---: | ---: |
| Post-theft block, R8 | 640 | 164 | 168 | +0.62 [−2.34, +3.75] |
| Combined finishline, R8 | 640 | 164 | 176 | +1.88 [−1.88, +5.62] |
| Revised finishline, R9 | 640 | 163 | 164 | +0.16 [−3.75, +4.22] |
| Selective, three Expert opponents, R10 | 384 | 94 | 100 | +1.56 [−3.91, +6.25] |
| Selective, varied opponents, R11 | 640 | 166 | 166 | 0.00 [−3.75, +3.75] |
| Combined price changes and threat checks, R12 | 768 | 189 | 190 | +0.13 [−3.39, +3.65] |
| Fastsearch, independent R13 | 2,048 | 504 | 514 | +0.49 [−1.51, +2.54] |
| Auction vs fastsearch, simulated ladder R15 | 256 | 80 | 106 | +10.16 [+2.34, +17.58] |
| Auction vs Expert, varied field R16 | 384 | 97 | 118 | +5.47 [−0.26, +11.46] |
| Auction vs Expert, fresh confirmation R17 | 768 | 214 | 243 | +3.78 [−0.39, +7.68] |
| Auction vs Expert, three Expert opponents R18 | 48 | 6 | 10 | +8.33 [−2.08, +20.83] |

**Combined R16 and R17** yielded 361/1,152 wins (31.3%) for Auction against 311/1,152 (27.0%) for Expert. The paired improvement was +4.34 percentage points [0.87, 7.73]. This includes selection in R16. R17 alone still includes zero. Auction gained against both Normal and mixed trading styles. The [response model](OPENHEX_RESPONSE.md) predicted direct execution better than a constant baseline on held-out games, but reranking under a six-offer cap won just 76 of 384 against 86 for the cap alone. Keep the full policy for further ladder tests.

The [sequencing audit](OPENHEX_SEQUENCING.md) found that one opponent made 70% of all rival original offers in games 4–20. Expert answered 99.3% of rival originals. The new simulated field reproduces much of this volume but closes too many deals, so it serves as a stress test. In the four new Auction games, 501 original prices led to 30 direct deals and 13 completed counterprices. Expert gained four cards net including its 12 deals on opponents' turns. Trading more has a cost in elapsed time.

The independent test held board, seat, opponent field and random streams fixed within each pair. A different choice can change when a stream is consumed. Seats rotate, with four-game blocks alternating Normal and mixed trading styles except in R10 and R18 (three Expert opponents) and R14–15 (simulated ladder). Timed search varies with machine load. Intervals resample paired board differences 2,000 times. Exploratory comparisons are subject to selection bias. R18 was a small transfer check. A larger trial is needed before drawing conclusions against three Experts.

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
| [21](https://openhex.io/games/e94fbf6db5cc42be) | auction dcc2de8 | blue | 10 | 11 | 110 | 1323 ± 133 | Nimbus-v5, daddy-o-lite, Nimbus-v6b |
| [22](https://openhex.io/games/748a56c8ec264b2e) | auction 1cd4385 | white | 9 | 17 | 81 | 1387 ± 113 | Nimbus-v5, daddy-o-lite\*, Nimbus-v6b |
| [23](https://openhex.io/games/bb3132e5be404f5f) | auction 1cd4385 | red | 8 | 11 | 99 | 1365 ± 112 | daddy-o-1.0\*, Nimbus-v5, Nimbus-v6b |
| [24](https://openhex.io/games/b2758fa9e9094621) | auction 1cd4385 | white | 8 | 16 | 73 | 1358 ± 112 | daddy-o-1.0\*, Nimbus-v6b, Nimbus-v5 |

## Reproduce and resume

Use the [local setup](OPENHEX.md#run-a-local-check), activate the virtual environment and use the pinned OpenHex engine. The three public audits require no account. The confirmation command below uses a fresh output location.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1
sh evaluations/goal_engine.sh
export PYTHONPATH="$PWD/.local/ladder/engine/catanatron:$PWD:$PWD/.upstream/catanatron:$PWD/.local/openhex/ref/firebase/functions:$PWD/.local/openhex/ref/bots"
python -m evaluations.goal_fieldreport
python -m evaluations.goal_dependencies
python -m evaluations.goal_premium
python -m evaluations.goal_arena expert auction --matched --games 768 --workers 7 --seed 2010000 --out .local/ladder/replication
```

575 tests passed on the patched runtime. Raw trial data remain local. The three audits download the fixed 17-game sample. The full run summary command in the log requires local trial files.

## Next experiment

R19 screened lower-value bids after the eighth offer on a turn. On 64 boards it cut offers by 15.6% and retained 98.2% of own-turn deals, but also reduced net resources collected. The 20–18 win count is inconclusive. Start R20 at seed 2310000 against unchanged Auction to confirm on a larger sample. Model concurrent offers and the time cost of waiting for responses. Compare Auction with a version that stops once the probability of a productive exchange falls below the value of building now. Preserve favorable premiums when they unlock real points. Test the effect on turns taken, wins, bank substitutions and cards transferred to the next player. Evaluate the ability to recognize a pre-roll Army capture followed by a funded settlement, especially in game 24. Continue with a single ranked client after checking for active games and validating the candidate. Keep the fixed sample in goal_sample.py separate from subsequent ranked games.
