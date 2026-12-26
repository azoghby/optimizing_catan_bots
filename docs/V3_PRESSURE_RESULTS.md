# Pressure field calibration and purchase timing

**Keep Pressure as an additional stress field. Keep Auction V2.2 as the comparison policy.** Both policies won 32 of 96 matched games (33.3%). Sequence gained one win and lost one. The reported paired interval for the difference was −3.125 to +3.125 percentage points, exact paired p = 1. Only two outcomes switched, so the experiment resolves little about the true effect. The first divergence in the gain was a final-point bank conversion. The loss began with an opening pass.

## What the field reproduces

The [pressure field](V3_PRESSURE.md) has 288 opposing seats in the 96 V2.2 controls. The [historical pool](V3_SHIFT.md) has 1,536 opposing seats across four fields. Match each public seat-turn separately into each pool using eight distinct boards, own turn, opening resource pips, second-site receipts and seat order. The table shows rates per own turn through turn 18. Leader comparisons cover 1,111 turns from 72 seats across 39 games. The separate V2.2 opponent comparison covers 947 turns from 60 seats in 20 games. Neither comparison duplicates challenger seats.

| Metric | Public leaders | Historical | Pressure | V2.2's public opponents | Historical | Pressure |
|---|---:|---:|---:|---:|---:|---:|
| Development purchases | .315 | .238 | .284 | .286 | .242 | .290 |
| Knights played | .158 | .117 | .143 | .144 | .124 | .142 |
| Active domestic deals | .394 | .364 | .269 | .230 | .379 | .258 |
| Net active domestic cards | −.036 | −.140 | −.007 | −.050 | −.148 | −.007 |
| Bank exchanges | .242 | .197 | .215 | .223 | .203 | .219 |
| Paid settlements and cities | .217 | .233 | .203 | .200 | .231 | .192 |
| Paid roads | .277 | .251 | .240 | .284 | .248 | .217 |
| Purchase spend in cards | 2.450 | 2.247 | 2.216 | 2.295 | 2.241 | 2.143 |

Pressure closes much of the development and knight gap. Against the leaders, its draw difference was −.031 per turn (conditional 95% interval −.068 to +.005) and knight difference −.015 (−.040 to +.008). But leaders completed substantially more trades. The Pressure deal difference was −.126 (−.197 to −.058), paid roads −.037 (−.070 to −.006) and spend −.234 (−.381 to −.095). Active card balance counts cards received minus paid on the active seat's domestic trades, excluding off-turn supply. The nearly even local balance hides a shortage of unequal transactions in both directions. Pressure received more cards than it paid .023 times per turn against leaders' .065, and paid more .030 times against .097. Test opponents that sometimes concede quantity to fund a useful project and sometimes charge for scarce inputs.

Timing also matters. Against the leaders, Pressure draws were close in turns 1–6 (.209 vs .211) and 7–12 (.338 vs .346). By turns 13–18 they lagged (.319 vs .442), along with Knights (.175 vs .275) and purchase spend (2.545 vs 3.068). Against V2.2's actual public opponents Pressure bought too early (.229 vs .131), then too little (.336 vs .379 and .314 vs .385). Matching prior paid settlement status still gave .286 vs .315 draws and .270 vs .395 deals against leaders on 1,108 common turns. The leader sample and V2.2's opponents call for different negotiating environments.

## Where Sequence changed play

Compare the two recorded action streams from the start of each board. In 76 pairs all actions matched. In the other 20 the first change always belonged to the hero. First differences identify the first intervention only. Later decisions and the allocation of draws can diverge.

- **18 opening holds.** Twelve deferred the first purchase and six deferred the second. All substituted end turn for a draw. The first subsequent city or settlement came earlier in five pairs, at the same time in six and later in seven. By the next own turn Sequence had built one in 6/18 vs 3/18 for V2.2. By four further own turns the comparison reversed to 11/18 vs 14/18. Both branches survived that window in every case. Sequence won three of these boards and V2.2 four. Rewarding just next-turn growth in a teacher would miss this reversal.
- **Two late bank conversions.** Both replaced a pass at nine actual points, paid for two bank imports and bought a card. Sequence won both and V2.2 won one. On 131010071 the early draw was a knight and both won with a city on table turn 64. The other conversion hit a VP. Two observations cannot establish that selling so much stock is generally profitable.

### 131010043 — Orange lost after saving

At global action index 58 on table turn 4 Orange held exactly one ore, wheat and sheep. The opening heuristic scored saving at 2.83 vs drawing at .35 in expected target-quality units. Sequence passed and bought Monopoly on turn 8. V2.2 bought Monopoly on turn 4 and a hidden point on turn 12. **Both built the same first additional settlement on turn 16.** V2.2 used Monopoly for four wood that turn, while Sequence took five brick on turn 20 and discarded three brick and one sheep on turn 21. V2.2 built a second additional settlement and took Longest Road on turn 28. Sequence took the road on turn 36 and added its next settlement on turn 52. Blue took the road in both games on turn 46. Red won with Largest Army on turn 57 against Sequence. V2.2 recaptured the road on turn 64 to win with 11 points. The forecast's hoped-for acceleration failed here. The later draw identities and seven are retrospective observations, unavailable at the decision.

### 131010061 — Blue converted a last chance

At index 1220 on turn 54 Blue held four wood, two brick and one wheat, with eight public points and a hidden point. The observer could account for four VP cards among 14 unseen development cards, including cards held by rivals. That is a 28.6% exchangeable prior, above the rule's 25% floor. The deck had nine cards left. Its true composition was unavailable. V2.2 passed and Orange won with a seven-edge Longest Road on turn 56. Sequence exchanged two brick for sheep, four wood for ore and spent the recipe. Its VP draw won immediately. This demonstrates the intended legal route to victory while also illustrating its cost. A miss would leave no resources.

## Timing and reproduction

| Hero | Calls | Median ms | p95 ms | p99 ms | Peak ms | Calls ≥1,250 ms |
|---|---:|---:|---:|---:|---:|---:|
| Auction V2.2 | 37,801 | 7.88 | 39.23 | 105.91 | 1,260.98 | 1 |
| Sequence | 37,770 | 7.91 | 39.72 | 103.99 | 670.02 | 0 |

The V2.2 slow call was on 131010008. These are local arena call timings from the hero microsecond series. Both hero monitors recorded zero missing worlds, partial moves and fallbacks. Their 295 and 299 search requests respectively all reached forks. Checking each monitor against `field_for(seed, seat)` assigned every fallback to Dealer, whose search budget is deliberately zero. Its 12,130 and 12,174 early signals occurred across 11,489 and 11,511 calls. These counts do not measure hero timeouts.

Run `python -m evaluations.v3_pressure_eval --pressure .local/v3/pressure96` with the research paths, adding `--json` for intervals. The completed manifest starts at 131010000 on revision `c20e4eee9a9ef3861fb563dd8f637fdc6ce6fc44`. Validate both arms before using only controls for matching. For the coverage counts, find the first unequal trace entry per pair and compare the next hero `buildCity` or `buildSettlement` against its table turn plus four and sixteen. For the two flips and the second late conversion, replay the archived actions with `goal_v3territory_audit.observed`, using the filtered prefix before the first change for hand and unseen-card calculations. No new game or counterfactual was generated.

The 3,000 bootstrap samples resample public games with local matches held fixed. They omit uncertainty in the local pool and repeated opponents. Late rates describe surviving games. These selected archives do not establish leaderboard transfer or justify promoting a policy.
