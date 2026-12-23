# Auction V2 laboratory

## December 23 · 18:29 UTC

Started from 1c273f8 on research/openhex-ladder. Research stays outside the browser build. No queue entries or hosted games. Baseline is evaluations.goal_auction.Candidate, including its original trading and search logic. Use the [prior runtime](OPENHEX_RESULTS.md) and the corrected road engine for every arm. R20 follows the frozen [confirmation protocol](OPENHEX_PROGRESS.md) with seven workers. Keep outcomes sealed until complete.

```sh
python -m evaluations.goal_arena auction adaptive --games 768 --workers 7 --seed 2310000 --out .local/ladder/r20 --matched
```

Later screens are exploratory. Freeze a finalist before testing on fresh seeds. Use a paired difference in wins on identical board, seat, field and chance streams as the primary measure. Record gains and losses, paired uncertainty, offer count, execution count, latency, and any failures. Report opponent groups separately. The local engine serializes offers and cannot predict network latency or leaderboard rank.
