# Auction V3 research checkpoint

**Keep Auction V2.2 as the incumbent.** All challengers are local experiments on the research branch. No new public game, account, browser release or ranked policy switch is part of this run. The [public leaderboard](https://openhex.io/leaderboard/4p) snapshot computed December 26, 2026 at 17:41:09 UTC placed AuctionV22 #26 with 1583.43 after 20 games. The leader had 1865.49. No simulator result updates a live standing.

## What is being learned

The decision learner estimates how often *our seat* wins if it cancels an accepted offer, relative to confirming. It does not combine this with a second penalty for the rival’s forecast gain. Each label is the difference between two terminal win indicators, averaged across matched futures from one filtered observation. Normal and Mixed continuations alternate. Both arms use the incumbent after the forced action. A canceled offer can lead to another negotiation. Dice, theft and deck streams are separately seeded and simulator-only. The actor sees its hand and the public prefix.

The training examples are selected from 200 historical stress boards, one root per board in each panel. They cover direct confirmations from turn 20 onward. The late panel requires a partner with at least seven visible points. No counter acceptance has a label. The two panels share 85 boards and three exact prompts. Never pool their estimates.

The seven features capture an intercept, relative score, net cards, exposure to a rival road, own project progress, the rival purchase margin, and the rival's public hand size. Compare a ridge regression with a penalty of 16 against always keeping V2.2, always canceling and canceling on a positive purchase margin. Switch above a predicted 2.5 percentage point gain. Separate training runs use the first 40 board indices, freeze, challenge the next 40 and repeat through 200. The model trained on all 85 late boards is a candidate for **future** games. Its protected runtime keeps proven wins and Monopoly lines. It may act on multiple qualifying offers on a board, whereas the archived comparison intervenes only once.

| Walk-forward panel | Boards | Paired futures | V2.2 wins | Learned wins | Always cancel wins | Margin wins | Learned change, 95% board bootstrap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Late | 68 | 136 | 50 | 54 | 53 | 50 | +2.94 pp [−5.15, +11.03] |
| General | 159 | 318 | 110 | 111 | 102 | 112 | +0.31 pp [−3.77, +4.72] |

The late model’s four successive net gains were +1, +3, +1 and −1. It barely beat indiscriminate cancellation on these boards. General cancellation was costly. These intervals describe historical board variation for the fitted sequence and omit uncertainty from model selection.

## Does the intervention survive other futures?

A single-worker pilot on six late decisions ran 48 fresh pairs, 96 continuations, in 413 seconds. The first two boards favored confirming 6–2 and 3–0. On the four remaining boards, confirming won one of 32 futures. Always canceling won six. The small model fitted to the first two boards kept every trade, even after the next update. The positive-margin rule switched on boards 6 and 15, gaining two and three wins respectively. These were the same two boards where cancellation helped. Board 5 tied at zero and board 12 at one win per arm. This is a throughput check with four challenge boards. Do not promote from it.

## Independent experiments

- [Four-seat evaluation](V3_VALUE.md) improves forecast loss on one archive and regresses on another. Market activity correlated with winners. Directly optimizing that score could encourage pointless exchanges.
- [Purchase exposure](V3_TRADE.md) protects against funding the opponent’s next reachable project. In ranked game 6 it flagged the sheep sale. In game 3 it retained the wood sale because our own expansion also benefited.
- [Response learning](V3_ADAPT.md) uses earlier replies within a game to adjust anonymous priors. It improved held-out reply forecasts on 21 of 21 games. Improvement on direct acceptance was much smaller.
- [Timing](V3_TIMING.md) separates explicit refusals and stale requests. Most premium offers ended in unanimous rejection.
- [Opening concentration](V3_OPEN.md) changed individual picks in three ranked replays but reached only 2.5% of older local boards.
- [Robber choice](V3_BLOCK.md) tests which resource to block after accounting for the likely theft. It holds the victim fixed. Targeting one rival more effectively can unblock another.
- [Next-turn reserve](V3_PLAN.md) evaluates the risk of discarding before a building purchase. In game 18 a four-wheat bank trade improved forecast discard-free construction chances from 25.7% to 32.3%.
- [Repeated proposals](V3_RETRY.md) found 401 instances where we asked for strictly more after everyone refused. Eight still closed. A rigid filter can forgo valuable deals.
- [Independent audit](V3_REVIEW.md) describes data overlap, hidden-information boundaries and remaining limitations.

## Restart locally

Use the patched environment in [OPENHEX.md](OPENHEX.md) through the local setup only. In that environment a single command reconstructs the roots, collects eight new paired futures per eligible late board, fits four successive models, challenges them and writes a report. It requires the original filtered stress cache at .local/ladder/v2stress. Repeating the command at the same revision resumes missing worlds. An interrupted batch must finish before scoring. This command includes the six throughput boards. Never add pilot results to its counts.

```sh
python -m evaluations.v3_loop .local/v3/late-eight --worlds 8 --workers 4
```

Add `--dry-run` to inspect the 1,360-game workload. Use `--smoke` with a separate folder for six boards, or omit `--worlds` to reuse the checked-in labels while still reconstructing the observations. The older `evaluations.r_dealloop` commands in [the goal](AUCTION_V3_GOAL.md) can replay the older feature set without the cache. Snapshots include feature order, weights, training digests and thresholds. The local output directory also holds the manifest, filtered observations, actions, timings, per-world results and failure journal if applicable. Raw caches stay local.

For full-game screens use the local arena and verifier from the same source revision. The [research ledger](AUCTION_V3_PROGRESS.md) records seeds, artifacts, exact checkpoints and gates. The reserved 1,024 boards must remain untouched until one candidate is frozen after selection. A clean verifier still requires independent review. Rollback is to retain the existing release alias `evaluations.goal_auctionv22.Candidate`.
