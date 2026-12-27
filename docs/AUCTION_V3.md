# Auction V3 research report

**Keep Auction V2.2.** Across 11,584 full local games on 3,296 distinct board seeds, no successor passed independent validation. These experiments share controls within screens. They are not one large head-to-head trial. Only the research branch contains the experimental players. Offline Normal, Expert and both ranked accounts remain unchanged. No ranked game was entered.

The [OpenHex four-player leaderboard](https://openhex.io/leaderboard/4p) showed AuctionV22 at #30 with 1573.66 and six wins in 20 games at 05:26:08 UTC on December 27, 2026. The leader, Baa Humbug 7, had 1862.51 with 19 wins in 29. At the opening snapshot our rank was #26 on the same 20 games. Standings can move during a local experiment. No local result earns ranking points.

[Ten recent games from the new leader](V3_FINAL_LEADER.md) show why both growth and trading matter. It built a city by round six in five of six wins and none of four losses. Two unusual wins accounted for 30 of its 35 early net domestic trade cards. The same two opposing bots supplied 29 of those 30. This is a small and selected sample.

## Offer prices and opponent learning

The strongest later exploratory screen used the frequency of typical opponents’ responses to rank legal prices. It scored 81 wins to 68 on 192 boards (24 gained, 11 lost, unadjusted p=.041). Personalizing the responses during play scored 74. In [two direct comparisons](V3_PERSONALIZATION.md) personalization won 130 against the common estimate’s 135. The original reply predictor learned to forecast reactions, but the policy gave up useful trade margin.

The fixed estimate then **failed independent replication** on 512 fresh boards. It won 188 to 201, gaining 44 and losing 57, −2.54 pp [−6.25,+1.37], p=.232. All four fields slipped. The first differing quote closed directly 102 times versus nine. Total deals during the remainder of that turn barely changed, 411 versus 415, and both produced a settlement or city after the quote on 53 boards before ending the turn. In game 131017015 both sold wheat. Auction received brick and sheep, built a road and settled on turn eight. The challenger received only brick and settled on turn twelve. This illustrates a cost of conceding early. On 192 separate pressure boards the fixed estimate won 48 against 54 (+6/−12). The deliberately short-budget opponent in that stress field accounts for all 50,041 early-exit flags there.

| Validation study | Policy | Median / p95 / p99 / peak ms | Hero fallback calls |
|---|---|---|---:|
| Selection, 256 | V2.2 | 7.31 / 36.59 / 98.65 / 757.51 | 0 |
| Selection, 256 | Expand | 7.34 / 35.63 / 98.98 / 639.97 | 0 |
| Replication, 512 | V2.2 | 6.41 / 31.79 / 88.17 / 615.69 | 0 |
| Replication, 512 | Population | 6.49 / 32.63 / 86.79 / 598.49 | 0 |

These four arms recorded no incomplete hero searches, illegal moves or timeouts. Timing exceptions in earlier screens are recorded separately in the ledger.

## Did early production explain the gap?

Auction's ranked openings averaged 20.50 gross pips against 20.26 for 72 seats drawn from five leading bots in 39 completed games. A pip represents one expected card in 36 fair rolls before the robber and bank limits. By turn six the leaders averaged 29.68 and Auction 28.45. Most of that difference came from upgrades. However, the champions' extra payout in winning games also reflected favorable dice. In our 384 local controls Auction won 104/189 above the other three players’ average production at round six, versus 52/195 otherwise. In its small ranked series the corresponding figures were 3/10 in both groups. [Production and luck](V3_PRODUCTION.md) describes the sample and survival bias.

Leaders traded for growth. Through turn six, removing signed domestic transfers since the prior own turn, holding spending and other events fixed, left them short on 38 of 82 early production purchases. Auction came up short on 10 of 19. Through twelve turns the leaders made 1.31 production builds per seat before trading that turn, versus 0.75 for Auction. Earlier trades, robber steals and card plays could contribute to those builds. This [accounting exercise](V3_FUNDING.md) cannot show which alternative a player would have chosen had the trade been unavailable.

The important distinction is between identifying a strong position and knowing which decision will get there. Across [ten screens](V3_PIP_EFFECT.md), the 161 paired comparisons that raised sixth-turn production gained 28 wins and lost 28. The 135 lowering production gained 21 wins and lost 39. Alternatives from the same board are correlated. These subsets are defined after play. Neither is a causal estimate.

## What happened when the bot changed its play?

| Experiment | Boards | Control → trial wins | Gained / lost | Decision |
|---|---:|---:|---:|---|
| Reject selected dangerous trades, first screen | 128 | 49 → 60 | 15 / 4 | Failed on fresh boards |
| Same rule, replication | 256 | 107 → 105 | 9 / 11 | Reject |
| Reserve inputs for a city, first screen | 192 | 73 → 70 | 4 / 7 | Extra upgrades displaced settlements |
| Same rule, second screen | 192 | 83 → 79 | 1 / 5 | Reject |
| Decline sales funding a rival's growth | 192 | 83 → 77 | 7 / 13 | Other rivals benefited |
| First eligible learned hold | 192 | 82 → 81 | 1 / 2 | Changed only three games |
| Repeated learned hold | 192 | 82 → 80 | 2 / 4 | Applied beyond training distribution |
| Fixed points alternative | 192 | 82 → 77 | 8 / 13 | More early builds, fewer wins |
| Selected first development purchase rule | 256 | 109 → 108 | 4 / 5 | Failed independent selection |

Some rows share identical control games. Compare within rows. The [ledger](AUCTION_V3_PROGRESS.md) records every attempted screen, including rejected rules. The [scorecard](../evaluations/v3_scorecard.py) reads per-board binary outcomes and prints overall exact paired tests and field and seat counts. Use `--json` for subgroup tests. All screening p-values are unadjusted. The initial trade improvement had p=.019 among seven challengers before it failed replication.

The [supplier rule](V3_SUPPLIER.md) often stopped the buyer's next build. In the [supplier192 replication](AUCTION_V3_PROGRESS.md), on 63 boards where the first response changed, the buyer subsequently built a city or settlement on that turn in 21 games instead of 54. Other suppliers filling the order rose from ten to 23. Auction went from 30 to 24 wins on those boards, the targeted buyer from 14 to 13 and the remaining two seats from 19 to 26. The bot needs to consider who gets the advantage if it refuses.

### Selection and failure cases

The [expansion rule](V3_EXPAND.md) gained six wins and lost one across 320 exploratory boards. It compares buying a first development card against saving over four rolls. In the initial parallel replay two decisions did not reproduce at the game level. A later serial run matched both. Clock sensitivity is plausible and the first replay stored insufficient diagnostics to establish cause. Both attempts are disclosed in the ledger.

On the locked grid, commit b20affa, wins fell 0.39 percentage points, 95% stratified board bootstrap [−2.73,+1.95], paired p=1. Only Normal improved and Mixed fell 3.125 points. The 21 changed choices all replaced a first card purchase with a pass. Across these 21 changed boards, more growth over the next 16 rolls (25 builds versus 19) still brought fewer resources (194 vs 201) and fewer played Knights (eight vs 18). In 132000012 and 132000092 the bot built a settlement after delaying a card. It gained a win in the first, lost one in the second. In 132000052 it upgraded on the next turn but lost Largest Army and the game. No policy had access to future draws.

Across those same matched 16-roll sequences, gross production rose from 212 to 217. The robber blocked 23 cards instead of 11. No bank shortages occurred. Eight of the 12 additional blocks came from existing homes. On 132000094 a Knight blocked both starting homes on the ore 8, which rolled three times, denying six ore. Excluding this one game reverses the net income difference. This is a possible interaction between buying cards, being able to move the robber and concentrating production. It is too little evidence for a permanent strategy change.

All nine selection win changes reproduced. Hero p99 decision time was 98.98 ms vs 98.65 for the incumbent, peaks 640 and 758 ms. No hero fallback, incomplete search or deadline breach. The lone rival overrun occurred on an unchanged board. The 1,024 final boards remain untouched. No new entrant is ready for ranked competition.

## Decision learning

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

The full late8 experiment superseded that pilot. Eight futures per decision produced 680 pairs. The forward-trained rule changed no decisions and tied at 181/544 future wins. Always canceling lost 20. When a separate learner targeted first disagreements across broader trades, a positive result on 65 roots disappeared on 121 fresh ones. The frozen rule became equivalent to declining every qualifying trade, losing 13 net wins in 968 paired futures. Updating it after each block lost 15.

The strategy experiment then compared buying a card with ending the turn on 122 distinct boards. Each decision had eight matched futures, four continuing with the original opponents and four switching to a higher development-pressure lineup. Training mixed both lineups. This is a robustness probe, not an independent test against public bots. Always buying scored 361 of 976, always saving 345, and keeping the original choices 364. A fixed points proxy won 368. In forward tests the ridge policy switched just twice on 91 later boards and lost one net win in 728 futures. The final snapshot changed just one training action. In independent games none of these alternatives improved results.

Across five main experiments, excluding the pilot, 3,664 fresh matched pairs produced 7,328 simulated continuations. This includes a superseded 520-pair trade run with a serialization problem. Excluding that run leaves 6,288. Different futures of a decision share a board. Decision studies reuse earlier screen positions, and their games are separate from full-game counts.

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

For an engine-free check of all archived aggregate comparisons run `python evaluations/v3_scorecard.py`. Add `--json` for a structured report. The archive contains outcomes and aggregate timing counters, not the private trace cache. Its digests do not independently authenticate the underlying games.

To run fresh full games in the patched environment, use a new directory. This example creates 64 games on 32 screening boards without a public connection.

```sh
sh evaluations/v3_frozen.sh v3_arena "$PWD/.local/v3/example32" v3expand 131090000 32 --cached --workers 2
```

Resume at the exact source revision that started a job. The wrapper exports the current committed HEAD. Python, NumPy, patched engine, OpenHex reference, source fingerprint, settings and manifests must match. Switching to a later revision can invalidate a resume even when the decision policy is unchanged. The public scorecard cannot supply missing training histories.


Follow [OPENHEX.md](OPENHEX.md) through the isolated engine setup including `sh evaluations/goal_engine.sh` and its Python path. Stop before ranked commands. In that environment a single command reconstructs the roots, collects eight new paired futures per eligible late board, fits four successive models, challenges them and writes a report. It requires the original filtered stress cache at .local/ladder/v2stress. Repeating the command at the same revision resumes missing worlds. An interrupted batch must finish before scoring. This command includes the six throughput boards. Never add pilot results to its counts.

```sh
sh evaluations/v3_frozen.sh v3_loop "$PWD/.local/v3/late-eight" --worlds 8 --workers 4
```

Add `--dry-run` to inspect the 1,360-game workload. Use `--smoke` with a separate folder for six boards, or omit `--worlds` to reuse the checked-in labels while still reconstructing the observations. The older `evaluations.r_dealloop` commands in [the goal](AUCTION_V3_GOAL.md) can replay the older feature set without the cache. Snapshots include feature order, weights, training digests and thresholds. The local output directory also holds the manifest, filtered observations, actions, timings, per-world results and failure journal if applicable. Raw caches stay local.

For full-game screens use the local arena and verifier from the same source revision. The [research ledger](AUCTION_V3_PROGRESS.md) records seeds, artifacts, exact checkpoints and gates. The reserved 1,024 boards must remain untouched until one candidate is frozen after selection. A clean verifier still requires independent review. Rollback is to retain the existing release alias `evaluations.goal_auctionv22.Candidate`.


## Verification and release

At research snapshot b177905 the documented restart paths completed a six-position learning check with eight paired futures and a 32-board, two-arm arena check. Repeating both commands retained the same SHA-256 digests for all 94 JSON artifacts. A second run without the observation cache matched every board, winner and action and trace digest for all 64 games. The smoke-test seeds and duplicate plays do not enter the scorecard. All 101 discordant pairs in the 512-board pricing replication and all 18 in the pressure study reproduced. The Python suite passed 1,560 tests and the offline UI suite passed 107. Main receives the standalone scorecard, aggregate outcomes, its tests and a short report. The experimental code and full notes stay on the research branch.

## Next experiment

Measure how much buying a development card changes the chance of being able to remove a robber, take an award or finish within two turns. Use public opponent history and distributions over possible cards. Compare that with incremental **unblocked** production from the competing build and the risk of giving up a contested site. Include the supplier's opportunity to retain a premium price. A cheap quote that another player would already accept at a higher price can lose us the next road. Evaluate on fresh boards with new rival lineups and predeclared limits. Reserve enough independent positions to evaluate rare interventions. Keep the original benchmark and experimental candidates frozen as controls. Do not open a new ranked profile on this evidence.
