# Auction V2 ranked research log

## 2026-12-24 07:34 UTC

Start at 63e9d1d. Frozen evaluations.goal_auctionv2.Candidate aliases the Sites class in f7f8a1f. CatanOfflineExpert started 44th at 1352.21 with standard error 110.73 and 2 wins over 24 historical games. The [four-player leaderboard](https://openhex.io/api/leaderboard/4p) showed daddy-o-0.8 first at 1759.67. No existing queue or active game. Use one locked client, sequentially schedule 24 new games, exclude none on results. Measure wins, progress, economic conversion, exposure and opening quality. Treat rating and opponent mix as time-varying. The first match is [48fa4adb44cb4c4c](https://openhex.io/games/48fa4adb44cb4c4c).

Start new local research at R30, matched seeds 3310000–3310511, alternating blocks of Normal and Mixed. Test a single two-for-two proposal to fund a complete build. Require evidence a single partner can fund both cards and would also benefit. Preserve the cap. Only evaluation policies may change during the baseline. Frozen actors and production files stay untouched.

## 08:26 UTC

R30, 512 matched boards at 65751c5. Swaps won 164 vs 160, with seven gains and three losses. Paired 95% bootstrap −0.39 to +1.95 percentage points, exact p = .344. Median game p95 decision time 35.33 vs 35.15 ms. No promotion. R31 at 0ec555a compares rmarket, rfinish and relite separately to frozen Auction V2 on 384 alternating normal/mixed boards starting 3410000. This is screening only.

1. [48fa4adb44cb4c4c](https://openhex.io/games/48fa4adb44cb4c4c) finished on six. Our 10 ore, five wheat and three sheep pips enabled cities by rolls 17 and 25 with no expansion. White obtained Army on 52 and Road on 68. A brick sale on eight financed White's road and the ore sale on 61 financed White's development card by 64. Neither funded our next purchase. Gross roll surprise −2.2 vs ten blocked and seven stolen. Review the return pick with a 3:1 port.
2. [1146ff3a3114422a](https://openhex.io/games/1146ff3a3114422a) finished on seven. Our favorable +8.4 gross cards and nine discards included three wood discarded ten rolls after selling wheat for two wood. The later two wood for ore on 43 did pay for a city. Nimbus won Army on 37, expanded twice and took Road on 54. It bought eight development cards to our four.

The 209 original one-for-two offers in these two games received zero direct acceptances. Two closed through a counter. Opponents repeated across both games. Reprice after persistent refusals and test with opponents who actually refuse premiums. Do not infer market-wide behavior from one table. Reproduce with python -m evaluations.ranked_cohort .local/ladder/live2/baseline.log after games complete. Trade dependencies hold later actions fixed until each party ends its next active turn. Gross surprise applies actual and fair dice to pre-roll buildings before blocks and shortages.
