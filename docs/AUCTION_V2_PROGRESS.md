# Auction V2 laboratory

## December 23 · 18:29 UTC

Started from 1c273f8 on research/openhex-ladder. Research stays outside the browser build. No queue entries or hosted games. Baseline is evaluations.goal_auction.Candidate, including its original trading and search logic. Use the [prior runtime](OPENHEX_RESULTS.md) and the corrected road engine for every arm. R20 follows the frozen [confirmation protocol](OPENHEX_PROGRESS.md) with seven workers. Keep outcomes sealed until complete.

```sh
python -m evaluations.goal_arena auction adaptive --games 768 --workers 7 --seed 2310000 --out .local/ladder/r20 --matched
```

Later screens are exploratory. Freeze a finalist before testing on fresh seeds. Use a paired difference in wins on identical board, seat, field and chance streams as the primary measure. Record gains and losses, paired uncertainty, offer count, execution count, latency, and any failures. Report opponent groups separately. The local engine serializes offers and cannot predict network latency or leaderboard rank.

## 19:19 UTC · R20 and R21

The public [leaderboard](https://openhex.io/api/leaderboard/4p) snapshot at 18:26 UTC places CatanOfflineExpert 42nd, 1356.59 ±111.03 standard error, still 2/24. Daddy-o-0.8 leads at 1759.66 ±25.07. The prior session reported 41st. No additional ranked games.

R20 completed all 768 pairs. Auction won 204 to Adaptive's 196. Adaptive gained 88 and lost 96 (−1.04 percentage points, paired 95% bootstrap −4.43 to +2.47). Auction → Adaptive per game, originals 130.32 → 112.80, own deals 13.13 → 12.31, other deals 3.72 → 3.84, net cards +3.91 → +3.44, draws 5.05 → 5.18, bank cards 4.77 → 4.74. Median game p95 was 25.99 → 24.81 ms and worst hero decision 521 → 516 ms. Neither had incomplete searches. Preserve Auction.

R21 at ea04732 isolates six changes. See [openings](V2_OPENING.md), [threats](V2_THREAT.md), [Monopoly](V2_DEV.md), [paths](V2_PLAN.md), [search](V2_VALUE.md). Bargain adds a small number of counters on refused prices. It models the other side's likely project gain conditional on their public hand distribution, asks only for feasible payment and reduces the per-turn limit for opponents who repeatedly leave counters unfilled. This tests the bilateral reasoning motivated by [the analysis of trading dialogues](https://homepages.inf.ed.ac.uk/alex/papers/cogsci2012.pdf). The cap does not infer why a proposal failed.

```sh
python -m evaluations.goal_arena auction v2opening v2threat v2dev v2plan v2bargain v2stratified --games 320 --workers 9 --seed 2410000 --out .local/ladder/r21 --matched
```

## 20:41 UTC · R21 screen and R22 design

All 2,240 requested games completed. A shell wrapper reported an error after the arena finished because zsh reserves the variable status. Checked every row count and the final arena report. Corrected the wrapper. On 320 boards Auction won 84. Opening won 79 (14 gains/19 losses), threat 87 (4/1), Monopoly 85 (3/2), plan 83 (31/32), bargaining 90 (32/26), stratified 87 (9/6). All paired intervals cross zero. Bargaining averaged 2.17 counters, off-turn deals rose from 3.68 to 4.26 and net cards rose only from 4.09 to 4.13. The [audit](V2_AUDIT.md) identified a winning cancellation and search choices overridden by downstream bid selection.

R22 (9de18e6) combines threat, Monopoly and bargaining. Independent arms test [growth](V2_GROWTH.md), [Army development](V2_ENGINE.md) and charging for supplier benefit when selecting a counterparty. The transfer field introduced afterward draws exactly one Auction, one wheat-premium trader and one moderate countering dealer, shuffled independently of the hero seat. It is a new stress test.

```sh
python -m evaluations.goal_arena auction v2growth v2engine v2margin v2package --games 384 --workers 9 --seed 2510000 --out .local/ladder/r22 --matched
```

## 21:42 UTC · R22 outcomes and R23

On 384 boards Auction won 103, growth 99 (9 gains and 13 losses), Army engine 109 (67/61), margin 110 (58/51) and tactical package 108 (40/35). All two-sided exact p values exceed .5. Engine raised draws 5.28 → 6.47 but cut net cards +4.11 → +3.05. Margin raised net cards to +6.08 while executing 12.15 own deals versus 13.56. Neither statistic establishes improved winning strength.

R23 at b0c9e96 tests [win verification](V2_WIN.md), [project disruption](V2_BLOCK.md), [routed search](V2_ROUTE.md), and a combination with the margin test, Monopoly, threat, counters and protected wins. Test the individual arms against Auction with the original cap. A turnover in search selection has value only when it changes what actually gets sent.

```sh
python -m evaluations.goal_arena auction v2win v2block v2route v2mix --games 448 --workers 9 --seed 2610000 --out .local/ladder/r23 --matched
python -m evaluations.v2report r23 2610000 448 vary auction v2win v2block v2route v2mix
```
