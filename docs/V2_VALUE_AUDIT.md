# What changed in the Sites wins

On the 2,048 completed R26 boards, Sites won **671 games (32.76%)** and Auction won **550 (26.86%)**. The clearest change in the complete records was the price of player trades. Sites closed 2,183 fewer deals and kept 4,353 more cards net. The additional spending was concentrated in roads and settlements. An earlier [Core experiment](V2_DISAGREEMENT.md) had suggested a large city effect. That pattern did not carry through to this larger comparison.

## Complete matched records

The inputs are the frozen [Auction](../evaluations/goal_auction.py) and [Sites](../evaluations/goal_v2sites.py) game logs at revision `a3c179af0e0bdf9683024847315c34cd544c4a43`. The [audit](../evaluations/v2valueaudit.py) checked all 4,096 rows for matching seats, boards, revisions, and requested random streams. Each game had eight opening roads and settlements, consistent action totals, zero-sum player transfers, agreeing bid counts and purchase counts, and four worlds per search comparison. This controls board, seat and random streams within each pair. A different board is used for each subsequent seat.

| Hero result | Boards | Sites minus Auction net trade cards | Paid roads | Settlements | Cities | Dev purchases |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Only Sites won | 386 | +808 | +280 | +150 | +219 | +126 |
| Only Auction won | 265 | +516 | −47 | −61 | −159 | −139 |
| Both won | 285 | +499 | −19 | +8 | +37 | −66 |
| Neither won | 1,112 | +2,530 | +161 | +89 | −81 | +237 |
| **All pairs** | **2,048** | **+4,353** | **+375** | **+186** | **+16** | **+158** |

The gain is 5.91 percentage points, with a paired normal-approximation 95% interval of +3.48 to +8.34 points and an exact two-sided paired binomial p-value of 0.0000024. The interval describes sampling across these boards. It does not include uncertainty from other opponents, time controls or selection among policies. Sites gained wins in seven of eight consecutive 256-board blocks and tied in one. The winning color differed on 1,169 boards. Of these, 518 switched between two rivals while the hero still lost.

A lower bound on trajectories with different hero actions is **2,043 of 2,048** from their action-type totals alone. Even excluding player-trade actions, 2,034 differed. This second count retains bank exchanges. Matching action counts cannot establish identical actions or order. Different later moves can be consequences of earlier differences.

### Economy per game

| Hero metric | Auction | Sites | Paired change ± 1.96 standard errors |
| --- | ---: | ---: | ---: |
| Original offers | 131.50 | 134.17 | +2.68 ± 1.55 |
| Counteroffers | 0.00 | 2.47 | +2.47 ± 0.07 |
| Deals on own turn | 13.02 | 11.51 | −1.51 ± 0.19 |
| Deals on rivals' turns | 3.70 | 4.14 | +0.44 ± 0.11 |
| Net player-trade cards | +3.87 | +5.99 | +2.13 ± 0.18 |
| Cards received in bank exchanges | 4.81 | 5.20 | +0.38 ± 0.14 |
| Cards spent on paid pieces and development | 39.30 | 40.30 | +1.00 ± 0.44 |
| Paid roads | 4.56 | 4.74 | +0.18 ± 0.11 |
| New settlements | 2.32 | 2.41 | +0.09 ± 0.04 |
| Cities | 1.20 | 1.21 | +0.01 ± 0.05 |
| Development purchases | 4.98 | 5.05 | +0.08 ± 0.11 |
| Discard decisions | 0.90 | 0.97 | +0.07 ± 0.05 |

Net return per executed player deal rose from 0.231 to 0.383 cards. The total number of proposals increased by 10,535, so the improvement still carries negotiation overhead. The additional 2,048 cards spent at standard prices comprised 750 on paid roads, 744 on settlements, 474 on development and 80 on cities. These are observed totals. They cannot tell us which individual cards funded a purchase. The other side of a deal can gain a vital resource even when paying more cards than it receives.

The gain and loss rows both show extra trade cards. They diverge on spending. Sites spent 2,633 more cards on the boards only it won and 1,550 fewer where only Auction won. This split conditions on the outcome, and the winning action itself can be a purchase. It cannot establish that buying any particular piece caused the win.

### Variation by table

| Group | Boards | Auction wins | Sites wins | Δ net trade cards per game | Δ paid spending per game |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal | 1,024 | 307 | 352 | +2.05 | +0.64 |
| Mixed | 1,024 | 243 | 319 | +2.20 | +1.36 |
| First seat | 512 | 153 | 190 | +2.02 | +1.08 |
| Second seat | 512 | 124 | 169 | +2.20 | +1.32 |
| Third seat | 512 | 152 | 168 | +1.94 | +0.73 |
| Fourth seat | 512 | 121 | 144 | +2.36 | +0.87 |

Against Normal, Sites bought 94 fewer development cards and built 265 more paid roads. Against Mixed, it bought 252 more development cards and built 110 more paid roads. Third seat against Normal tied at 86 wins each despite +1.86 net trade cards per game. Mixed assigns styles by seat, so changing the hero position changes which style is absent. Subgroup results are exploratory.

The mean of each game's hero decision p95 increased from 38.26 to 44.21 ms, while the mean of the per-game maxima rose from 176.96 to 181.20 ms. Auction completed 21,848 sampled worlds across 5,462 comparisons. Sites completed 21,584 across 5,396. The recorded difference in wins cannot be described as a larger search budget.

## Trace design

Before replay, the harness sampled two games in every field × seat × outcome cell using Python's `Random(726112)` and sorted seeds. The 64 pairs contain equal numbers of Sites-only wins, Auction-only wins, shared wins and shared losses. Selection was fixed before looking at any trace. The initial capture pilot was superseded by an instrumented run of the same selection to include same-position comparisons. Arm order alternates by pair. Neither results nor stored frames are passed to the policy.

The reference simulator filters each observer's events, including unknown development draws and uninvolved theft identities. The analysis reconstructs resources from each public prefix and the hero's own receipts. It checks hand sizes, the hero's exact cards, resource conservation, award and purchase accounting, and the winning hero's final score. Each transfer is normalized to its actual payer and recipient, irrespective of who made the proposal. The first material change skips unfilled negotiations and trade IDs. An unfilled offer still matters if later choices depend on the action-record length.

The shadow check evaluates the other policy on the same filtered view and the same public event prefix. It samples all setup prompts, one in six replies, one in six active resolutions and one in twelve other prompts using a preselected random offset per class and board. Only the primary action executes. A different saved robber target also counts as a difference. Sampling is repeated on both policies' trajectories. Decisions within one board are correlated. These are descriptive frequencies.

For each executed deal involving the hero, the analysis checks the active seat's first paid action before another player trade, theft, Monopoly, Year of Plenty, new production, discard or turn end. This includes bank payments. A deal is flagged when at least one component of that exact expense exceeds the active seat's pre-deal upper bound. Hidden thefts widen the bounds, and later public receipts, expenditures, proposals and acceptances narrow them. No opponent private hand is used. A flag establishes that the observed expense could not have been made directly out of the previous hand. Other lines, other prices and delayed purchases can still exist.

### Four contrasting boards

These are the first board in the shuffled replay order for each hero outcome. The examples describe decisions and subsequent events, with no claim that changing a single action would have reversed the result.

- **Only Sites won, 2911898.** On turn two White held three ore, two sheep, a wheat and a brick. Sites countered Blue's offer and Auction declined. That counter never executed. On turn three the first changed transfer was more interesting. Auction paid a sheep for wood and built a road. Sites paid both a brick and a sheep for wheat and immediately built a city. The more expensive trade completed a better immediate project. Sites collected 92 production cards and finished with four upgrades. Auction collected 72 and built three.
- **Only Auction won, 2911202.** On turn 15 White held a sheep and two wheat, with four points against a public rival high of two. Both policies exchanged wheat for ore and drew the same Knight. Auction chose Red as supplier and Sites chose Orange. Auction finished with Largest Army. Red won in the Sites branch. A card-margin score cannot distinguish those two suppliers.
- **Both won, 2911566.** White chose a different second settlement. Auction finished with two hidden points and Largest Army. Sites finished with no hidden points and Longest Road. Each reached ten with three city upgrades.
- **Neither won, 2910360.** On turn five Red held sheep and wheat at three points. Auction canceled its offer. Sites paid wheat for two sheep and ended its turn. Sites accumulated 14 net cards in player deals to Auction's eight, discarded five cards to Auction's zero, and never built a city. Orange won both games.

Board 2910114 illustrates the limits of counting differences in replies. At eight total points, White could give Blue an ore for wood and wheat. Auction accepted, but Blue canceled. Sites declined and that original closed automatically. The resulting transfers, pieces, development purchases, robber outcomes and winner were identical.

### What the 64 paired replays showed

All 128 games reproduced their original winner, action counts, hero moves, market and search statistics exactly across **128,608 engine actions**. Every one of the 3,749 common dice positions matched. The hero drew the same card in both games at all 153 global development draw positions where both identities were visible to that seat. A changed purchase order can still send a particular card to another seat. The average of game-level hero p95s in the rerun was 43.7 ms for Auction and 51.9 ms for Sites. The highest observed primary times were 539.7 and 459.8 ms respectively. These exclude the additional shadow decision.

Every pair had an observable decision change at an identical position. The first different prompt was an off-turn reply in 34 pairs, own-turn resolution in 21, second settlement in seven and other own-turn action in two. Median turn was 4.5 counting setup as zero. At that first change the median hero score and highest public rival score were both two, and the hero held an average of 3.55 resources. Sites made a counteroffer at 27 of those forks. Twelve of the 27 were executed. The first material change involved an executed hero trade on 56 boards and a settlement choice on seven. One pair had only differences in negotiation messages.

| Same-position check across both trajectories | Probes | Different decisions | Rate |
| --- | ---: | ---: | ---: |
| Setup | 512 | 14 | 2.7% |
| Reply to another player | 559 | 73 | 13.1% |
| Resolve own trades | 1,906 | 147 | 7.7% |
| Other prompts | 2,108 | 32 | 1.5% |

The setup differences are the same seven return picks seen from both trajectories. At the 147 differing resolutions, Sites declined 118 deals Auction would have confirmed, confirmed 24 Auction would have declined and switched the chosen terms or partner on five. The 123 Auction confirmations would have cost 36 net cards. The 29 Sites confirmations would have earned 22 net cards. On the 73 differing replies, Sites made 47 counters. Direct acceptances changed to rejection 13 times, and the reverse happened 13 times. These are conditional prices on sampled prompts. Summing them as if all had executed in one game would be misleading.

| Total over 64 games per arm | Auction | Sites |
| --- | ---: | ---: |
| Net cards from own original prices | +141 | +191 |
| Net cards from accepting rival counters | −40 | −5 |
| Net cards from accepting rivals' originals | +150 | +180 |
| Net cards from own off-turn counters | 0 | +31 |
| **All net player-trade cards** | **+251** | **+397** |
| Production cards | 3,404 | 3,413 |
| Net cards spent at the bank | 720 | 774 |
| Discarded cards | 336 | 262 |
| Stolen by hero / stolen from hero | 342 / 311 | 326 / 352 |
| Net Monopoly receipts | +137 | +134 |
| Development purchases / hidden points drawn | 359 / 65 | 343 / 66 |

Only 31 of the additional 146 net trade cards came directly from Sites' own counteroffers. The rest came from the other three channels. At 32 completed turns on every board, Auction and Sites had earned 119 and 173 net player-trade cards, spent 237 and 289 net cards in bank exchanges and drawn 31 and 30 hidden victory cards. Better card margins can be consumed by bank conversions. These figures do not separate the conversion cost from the benefit of the purchase.

When the active seat was the hero, the next direct expense exceeded pre-deal supply on 210 of 798 Auction deals and 190 of 710 Sites deals. When the active seat was the partner, the corresponding counts were 58 of 242 and 75 of 299. The partner's pre-deal hand was fully determined by the public prefix in 161 and 186 cases respectively. Of the 75 flagged Sites transfers, **64 still gave Sites more cards than it paid**. The partner immediately bought a development card 24 times, upgraded a city 20 times, built a settlement 17 times, built a road 12 times and made a bank exchange twice. A favorable card count and a strategically dangerous sale can coincide.

The 64-board sample intentionally gives 16 slots to each outcome. The raw totals describe these boards. A separate estimate in `stratified.json` weights each of the 32 cells by its R26 frequency and uses a finite-population variance estimate for the paired differences. With only two boards per cell the reweighted full-game spending change is +4.52 cards, well above the directly measured +1.00. Prefer the complete logs wherever possible. The trace sample explains plausible mechanisms and cannot reliably measure the population size of small effects.

### Opening trade-offs

Reconstructing the public layout for the seven opening differences showed an identical first pick on every board. Over those seven pairs Sites collected 20 starting cards versus Auction's 17. It occupied the same productive hex with both settlements once versus three times. The total number of resource types covered across boards was 29 for each policy. Sites gave up two production pips in aggregate, 137 versus 139, counting a shared hex once per building. Seven changes in an outcome-balanced sample are too few to measure the strength of this component on its own.

## Late-game sales under a stricter test

I selected every Sites transfer in these 64 games where the active customer already showed at least seven points and could not afford the next expense directly before the deal. Three transactions qualified. The sensitivity test changes exactly one decision in each replay from acceptance to rejection. It checks that the entire filtered history up to that response is identical and continues using the same policy and matched random streams. This is retrospective selection by a downstream expense. It can help diagnose specific positions, but it cannot validate a blanket rejection rule.

The most revealing position is **2911868, turn 48, offer 222**. Red held Longest Road, showed five points and had three hidden victory points. Orange showed eight, held Largest Army and had one face-down development card. Orange rolled a seven and stole wood from Red. Red held two wheat, one brick and one ore before agreeing to give a brick and wheat for one sheep. The sheep completed a development-card recipe for Red. In the actual game Orange used the brick immediately to reach a new settlement site. Red bought a Monopoly card on the next turn. Orange later converted four ore to brick at the bank, settled that exact endpoint and won on turn 52.

The counterfactual branches reproduced every event through the affected offer and every common dice pair afterward. All three original acceptances received a zero estimate of incremental immediate-win risk. The metric concerns a finish on the current turn. It does not price all the turns that follow.

| Board and offer | Observed game | Refusal branch |
| --- | --- | --- |
| 2911868, 222 | Orange won on 52. Red finished with eight. | Red later bought the sheep for wheat alone and built a settlement for nine. Orange exchanged four ore and four wood for two brick on turn 52, built the road and settled the same endpoint to win. |
| 2910580, 227 | Red sold one ore for two brick. Orange bought a development card. Blue won on 58. | Orange exchanged four brick for ore and still bought the development card. Blue won on 58. Red finished on eight instead of seven. |
| 2910226, 255 | At nine points White sold an ore for brick and sheep. Orange converted two ore into wheat and settled. Orange won on 72. | White kept the third ore. Three additional sheep came from rolls, and White converted six sheep to two wheat and upgraded for the win on 67. |

In the first case the sheep raised Red's short-term valuation by 0.6895 and the estimated benefit to Orange was only 0.0847. The scored utility was +0.0754 against a +0.01 acceptance threshold even though Red's road award tightened the risk veto to 0.04. In the third case the valuation credited +0.6266 to White, +1.1066 to Orange and still returned +0.1902 for White's trade. The extra card was worth a bonus even though it depleted a key stock. White held three ore, three sheep and a brick before that sale. Its subsequent income was uncertain. A follow-up should compare the probability of a funded next-turn finish before and after paying the third ore, with explicit port conversions for both parties. Test that rule against cases like 2911868 where the buyer already has an alternate route.

## Fresh opponent tables

The additional queue uses disjoint seeds from 98,530,000 onward, alternating complete rotations through two local opponent tables. Transfer includes one Auction, one countering dealer and one wheat-premium trader. Rival uses the position-dependent `goal_opposition.Rival` policy for every other seat. The arena calls this latter table `ladder`. These are simulations on the local reference engine, with no public games. The run uses a time limit and an upper bound of 96 additional pairs. Separate estimates use complete eight-pair blocks so every seat and both fields receive equal representation. There is no selection by outcome.

All 96 planned additional pairs finished, covering 271,530 engine actions, 5,636 identical common dice positions and 167 matching shared hero draw positions. There was no partial block. The first material difference involved a hero deal in 75 pairs, another player deal in one, an opening choice in 19 and another event in one.

| Local field | Matched boards | Auction wins | Sites wins | Sites-only / Auction-only | Change in net trade cards per game | Change in paid spending per game |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Transfer | 48 | 13 | 20 | 15 / 8 | +3.54 | +0.83 |
| Rival | 48 | 15 | 26 | 17 / 6 | +4.23 | +5.58 |
| Combined | 96 | 28 | 46 | 32 / 14 | +3.89 | +3.21 |

The combined difference was +18.75 percentage points with a descriptive paired 95% interval of +5.35 to +32.15 points. Exact paired p-values were 0.0114 overall, 0.210 for Transfer and 0.0347 for Rival, without multiplicity adjustment. These fields are useful adversarial checks. Their small sizes and scripted trading preferences make them poor predictors of public rank. In Transfer, Sites bought 0.92 fewer development cards per game. In Rival it bought 0.83 more. The difference in conversion of trade income to actual spending is at least as informative as the pooled win estimate.

### Evidence limits

The original selection was saved before play. The extra games did **not** record a source fingerprint or Git revision when they ran. Their schedule, seat identity, accounting and shared dice are checkable retrospectively. Those checks cannot prove which exact working-tree files generated each row. The 96 extra pairs are exploratory diagnostics. They should be repeated under the source manifest before any release decision depends on them.

As a limited reproducibility check, I reran both arms on the first selected R26 seed (2911202) and the first Transfer seed (98530000) in temporary source-addressed directories. Both matched the archived identity, winner, game length, action counts, trade ledger and search counts. The Transfer pair contained 1,039 Auction actions and 1,596 Sites actions across all seats. Resuming the R26 pair skipped both completed arms. These two checks leave 95 other Transfer and Rival pairs without an independent rerun.

The original local archive was sealed **after** completion with SHA-256 `cabdfd65892efca1cd07c5c07b6e6df256b2e15b397f149623f98533dc689216`. It covers both R26 logs, the saved selection, 320 compressed traces and the three refusal traces. It detects later changes to those exact bytes. Recompression or fresh timings will change the digest.

## Reproduction

Use the pinned OpenHex reference and patched engine on the project Python path. The harness reads the two R26 source logs for board selection. New runs use `.local/ladder/valueaudit/runs/<manifest SHA-256>/`. The manifest includes the full plan, R26 input hashes, hashes of policy sources, model files, simulator and adapter code, Python and NumPy versions, and the Python hash seed setting. It does not capture the whole host environment or eliminate wall-clock variability. Use a single writer per run directory.

The first command resumes by completed arm. It checks that sources still match before saving each new trace. The second creates the three diagnostic refusal branches. The report verifies trace prefixes and accounting, then writes full-population summaries, per-pair results, group totals, reweighted estimates and balanced extra-table estimates. Saved rows must match their manifest, candidate, field, seed, seat, expected player color, expert mode and matched-stream flag. The harness also checks the terminal winner and number of hero observations.

```sh
export PYTHONHASHSEED=0
python -m evaluations.v2valueaudit --pairs 160
python -m evaluations.v2valueaudit --refuse
python -m evaluations.v2valueaudit --report
python -m unittest tests.test_v2valueaudit
```

With the original local inputs present, use `python -m evaluations.v2valueaudit --archive --report` to recheck the historical tables or `--archive --refuse` to inspect the three historical interventions. Archive mode verifies all sealed bytes before analysis and cannot start a new queue. Only the derived summaries can be regenerated.

No ranked games were entered and no policy was modified. The evidence supports testing a better assessment of next-turn purchases, preserving useful resources and pricing counterparties' alternative funding. It does not establish that avoiding every deal involving a leading seat improves play.
