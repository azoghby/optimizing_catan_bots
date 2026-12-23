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
