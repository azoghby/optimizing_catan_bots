# Does the local economy resemble ranked play?

**The four local fields understate development and knight pressure from strong opponents.** They also spend more cards to close their own trades. The direction of both development purchases and trade balance holds separately against each of the five archived leaders. A bot that excels at selling to these local rivals may encounter very different prices in ranked games. This comparison measures exposure, without estimating a win-rate correction.

## What changes after matching openings?

Rates per own turn through turn 18. The final column gives a conditional 95% interval for local minus public. Deals count completed domestic exchanges on the active player's turn, including confirmed counters. Balance is cards received minus cards paid on those deals, excluding supplier turns. Purchase spend values paid roads, settlements, cities and development cards at 2, 4, 5 and 3 cards each. Bank fees and free roads are separate.

| Metric | Five leaders | Matched local rivals | Difference interval |
|---|---:|---:|---:|
| Development cards bought | .315 | .238 | −.111 to −.046 |
| Knights played | .158 | .117 | −.064 to −.021 |
| Paid roads | .277 | .251 | −.062 to +.005 |
| Paid settlements | .134 | .134 | −.014 to +.012 |
| Cities | .083 | .099 | +.0004 to +.031 |
| Bank exchanges | .242 | .197 | −.080 to −.014 |
| Deals | .394 | .364 | −.100 to +.032 |
| Active trade balance | −.036 | −.140 | −.142 to −.068 |
| Purchase spend | 2.450 | 2.247 | −.342 to −.084 |

The development gap grows over time. In own turns 1–6, 7–12 and 13–18, public vs matched local purchases were .211 vs .184, .346 vs .265 and .442 vs .286 respectively. The respective public turn counts were 432, 428 and 251. Late numbers describe games still in progress. Through turn 12 alone the comparison is .278 vs .224. By turn six, 44 of 72 leaders added a settlement, compared with a matched 57% locally. Requiring the same first paid settlement status entering every matched turn leaves .315 vs .244 draws and −.036 vs −.145 trade balance. This secondary control conditions on prior actions. Using three or sixteen local neighbors gives .235 or .246 draws versus .238 with eight.

| Local rivals matched separately to leaders | Draws | Knights | Bank | Deals | Active balance |
|---|---:|---:|---:|---:|---:|
| Normal | .232 | .112 | .182 | .300 | −.179 |
| Mixed | .231 | .111 | .186 | .281 | −.174 |
| Novel | .282 | .148 | .198 | .495 | −.094 |
| Resistant | .261 | .130 | .210 | .401 | −.100 |

Novel comes closest on knight play while closing more trades than the leaders. Mixing these fields alone cannot reach the leaders’ average development or trade balance at these matched rates. Deal volume alone is misleading. The five leader-specific differences in deals range from −.535 to +.238, while all five local draw differences are negative, ranging from −.118 to −.041.

## What Auction V2.2 actually faced

In its 20 archived games, 60 opposing seats contributed 947 turns. They closed .230 deals per turn vs .379 in their local matches, averaged −.050 vs −.149 active balance and bought .286 vs .242 development cards. Their opening draw rate was **lower** than their local matches (.131 vs .191), reversing in turns 7–12 (.379 vs .252). Using only elite openings as a template would miss that timing.

Auction itself contributed 317 turns and bought .334 development cards per turn live vs .330 locally. It closed .502 deals live vs .699 locally (local minus public interval +.065 to +.313) and built .202 paid roads vs .261 (+.016 to +.104). Its active trade balance was +.145 vs +.115 (−.146 to +.071). More local trades did not establish higher net income. These rates also exclude off-turn supply and card quality. In light of [first purchase evidence](V3_STYLE.md), blindly increasing Auction's draw rate looks poorly motivated.

## Anonymous test for the next benchmark

Classify seats by whether they completed at least two active deals in their first six turns. Looking only at turns 7–12, frequent vs other seats closed .574 vs .250 among leaders (41 vs 31 seats), .351 vs .198 among actual opponents (23 vs 37), and .424 vs .346 among local rivals (1,054 vs 482). The same marker barely separated later active balances among actual opponents (−.053 vs −.055) or locals (−.161 vs −.164). This raw split can help stratify liquidity. It gives little reason to assume a frequent trader will pay a premium. Supply, ports and the other seats all affect these observations.

For the next independent evaluation, retain the current four fields and separately stress a low-concession economy with stronger midgame development competition. Calibrate on anonymous phase-specific completed exchanges, card balance, bank conversions and knight use, then check those rates on fresh public games before interpreting win gains. Keep early volume and willingness to overpay separate. No policy or benchmark changed in this audit.

## Reproduction and limits

Run `OPENBLAS_NUM_THREADS=1 python -m evaluations.v3_shift` in the existing OpenHex research environment. The script checks the pinned replay ID sets, validates finished comparisons and reads only Auction V2.2 controls from panel1/v3trade, panel2/v3builder and trade256 (128 + 128 + 256 distinct boards). It reconstructs initial layouts without playing games. The separate leader archive retains 40 completed four-seat games after excluding departures, with 72 [leader seats](V3_STYLE.md) in 39 games. The 20 live games are disjoint.

Each public seat-turn is matched to the same own turn on eight distinct nearest local boards, Auction to Auction and rivals to rivals. Distance sums absolute differences across five production pip counts on the two initial settlements, twice each starting resource count difference on the second site, and turn-order index difference. Each field is rematched separately. The largest absolute mean production imbalance is .136 pips among leaders and .903 among Auction seats (wheat). All 1,111 leader, 947 opposing and 317 Auction target turns have pooled matches. Game duration, dice, ports, expansion access and opponents remain imperfectly controlled.

Intervals resample whole public games 3,000 times conditional on fixed local matches. They omit uncertainty in the local pool and dependence across games of the same bots. The archives are selected, the metrics exploratory, and no causal or leaderboard conclusions follow.
