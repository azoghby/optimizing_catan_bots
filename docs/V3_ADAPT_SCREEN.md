# Adaptive price screen on 64 boards

**The bidder made fewer offers and completed more deals per offer. A win advantage remains uncertain.** The [adaptive policy](V3_ADAPT.md) won 21 games and V2.2 won 19 on the same boards. Nine pairs flipped to a win and seven to a loss. The win-rate difference was +3.13 percentage points, with a paired 95% interval of −7.81 to +14.06 and exact paired p = .804.

## Market behavior

Compute each rate within each game, then average the 64 paired differences. An own turn includes the terminal turn even if a Knight won before rolling. Own-turn deals include accepted counterprices. Net resources include all domestic transactions. Intervals resample whole paired boards 10,000 times within the 16 lineup-by-seat cells, preserving four observations per cell. These exploratory intervals have no multiple-testing correction.

| Board mean | V2.2 | Adaptive | Difference [95% interval] |
| --- | ---: | ---: | ---: |
| Original offers per own turn | 8.169 | 7.887 | −0.282 [−0.529, −0.048] |
| Own-turn deals per own turn | .653 | .693 | +.040 [−.002, +.081] |
| Own-turn deals per 100 original offers | 8.10 | 8.89 | +.79 [+.19, +1.41] |
| All hero deals per table turn | .232 | .240 | +.008 [−.004, +.021] |
| Net cards per hero deal | .282 | .251 | −.032 [−.064, +.002] |

The adaptive arm made more offers per turn on 22 boards and more own-turn deals per turn on 27. On 16 boards, deals per offer rose while net cards per transaction fell. This pattern is consistent with trading away some margin to attract suppliers. It cannot identify changes in one-for-one pricing. The archive contains deal counts, net cards and action hashes, with no individual price, identity of each trading partner, rejection sequence or cost of a rejected alternative. A net-zero balance can come from all equal exchanges or offsetting profitable and unprofitable trades.

## Lineup and seat census

Each lineup has 16 boards. The four seat columns show gains/losses on four boards apiece. The final columns show adaptive minus V2.2 per hero turn.

| Lineup | V2.2 → adaptive wins | Red | Blue | White | Orange | Offers [95% interval] | Deals [95% interval] |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal | 5 → 7 | 1/1 | 1/0 | 2/0 | 0/1 | −.391 [−1.046, +.183] | +.119 [−.019, +.254] |
| Mixed | 2 → 0 | 0/0 | 0/1 | 0/0 | 0/1 | −.113 [−.619, +.352] | +.016 [−.038, +.060] |
| Resistant | 6 → 7 | 0/1 | 1/0 | 1/1 | 1/0 | −.276 [−.736, +.197] | +.027 [−.023, +.076] |
| Novel | 6 → 7 | 1/1 | 0/0 | 1/0 | 0/0 | −.347 [−.617, −.076] | −.003 [−.063, +.054] |

Mixed opponents use seat-specific reply rules. Red may decline equal or worse terms when paying a scarce resource, Blue protects against a late leader, White requires a favorable card count and Orange uses Normal. The hero displaces one style. Both lost wins went to Red, once when we occupied Blue and once when we occupied Orange. Red and White were present in both. This is weak evidence for a pricing explanation because the same two styles were present on eight boards and only two changed our win outcome.

- On 131001005 our net remained +8 and total deals remained 13. Development buys fell from four to three and played Knights from three to two. The match ended one turn earlier.
- On 131001007 net fell from +5 to +4. Purchases fell from twelve development cards to six and Knights played from six to four. The match ended eleven turns earlier, leaving less time for those purchases.

Compared with the other 48 boards, the change in Mixed was +.225 offers per own turn [−.341, +.761] and −.031 deals per own turn [−.105, +.041]. The direction of the two Mixed flips versus nine gains and five losses elsewhere gives a two-sided Fisher exact p = .175 conditional on the discordance counts. That test addresses flip direction only. A percentile bootstrap cannot create an unobserved Mixed gain and overstates confidence for this sparse win contrast. Neither the aggregate market differences nor the two losses identify a cause.

## Trade density

Within each lineup, rank boards by the average number of deals **between rivals** per table turn across both arms. Split each lineup in half with seed as the tie breaker. This avoids sorting by the hero’s own transactions or one arm alone. Density is still measured after the intervention. Changes in resources, rival strategies and game duration can all move a pair between halves. These groups cannot serve as pregame routing rules.

| Descriptive group | V2.2 → adaptive wins | Gains/losses | Change in offers per own turn | Change in deals per own turn |
| --- | ---: | ---: | ---: | ---: |
| Lower density, 32 boards | 15 → 13 | 3/5 | −.145 | +.040 |
| Higher density, 32 boards | 4 → 8 | 6/2 | −.419 | +.040 |

The high-minus-low difference in rate changes is −.274 offers [−.775, +.199] and effectively zero deals [−.091, +.089]. These intervals condition on the observed split and resample whole pairs within each half and lineup. The larger offer reduction on busy boards did not coincide with a larger increase in own-turn deals.

## Next controlled comparison

On fresh matched boards, keep the shortlist, city guard, cap and score transformation fixed. Cross two switches, one for supplier feasibility and one for within-game reply updates. Use the same population price prior in all four cells. With feasibility off, give every seat that can support the whole request in at least one sampled world equal weight. With feasibility on, use its supported fraction. With updating off, use only the price prior. With updating on, condition on earlier replies by that seat. Include frozen V2.2 as an external control. The existing `v3adaptpop` versus `v3adapt` contrast isolates updates only when feasibility is on.

Log the first differing bid, cards offered and requested, seller support, reply estimates, direct acceptance, linked counter, actual execution and subsequent purchase. Report equal-count and specifically one-for-one bids separately. Compare wins on all assigned boards including agreements. Restricting to accepted offers or realized high-density games would select on outcomes.

## Reproduce without playing games

The diagnostic requires the completed `.local/v3/adapt64` report, manifest and 64 paired records at revision `fa2932fd2d02edc8264cbedb7cada451b4aadc3c`, seeds 131001000–131001063. It reproduces the saved arena summary and validates market balances. It reads no unfinished panels or per-move replays. The printed market columns are control, challenger, difference and the two interval boundaries.

```sh
python -m evaluations.v3_adapt_analysis
python -m unittest tests.test_v3_adapt_analysis tests.test_v3_market_report tests.test_v3_arena
```
