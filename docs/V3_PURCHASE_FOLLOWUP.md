# What happened after an early deal?

**Receiving extra cards did not typically precede a same-turn development draw.** Paying extra did. These are associations among deals the bot chose to close. A player one ingredient short can be especially willing to overpay. Neither the price nor the observed purchase identifies what would have happened without the deal.

## Completed learning128 comparison

The completed 128-board arena compares the fixed response prior `v3adaptpop` to the within-game updater `v3adapt`. Revision `62e083fedbd60f3cb36803e6f8678a49d7c085af`, seeds 131004000–131004127, four fields and all four seats. Both policies had 128 first growth measurements. The learner won 56 versus 54 with 12 gains and 10 losses. This is exploratory evidence.

| Build report | Fixed | Adaptive | Adaptive minus fixed, 95% board bootstrap |
| --- | ---: | ---: | ---: |
| Settlement or city by own turn six | 103/128 | 106/128 | +2.34 pp [0, +4.69] |
| First settlement or city, own turn | 4.523 | 4.430 | −0.094 [−0.211, +0.008] |
| Dev draws before either build | 178 total | 173 total | −0.039 per board [−0.078, −0.008] |
| First draw, own turn | 3.461 | 3.523 | +0.063 [−0.117, +0.266] |
| All development draws per game | 5.352 | 5.344 | −0.008 [−0.258, +0.234] |

Only **four boards** changed the number of draws preceding growth. This metric also changes if a settlement happens earlier while draw timing stays similar. The five-draw difference is too concentrated for a general claim. Intervals are descriptive without adjustment for multiple comparisons.

## Last confirmed deal before first growth

Use the first 24 table turns. On each hero turn with a confirmed domestic trade, keep only the last close, and require no earlier paid city or settlement. Count a draw or a growth build after that close and before the same turn ends. Multiple purchases can qualify, so columns overlap. A premium is defined by card count from the active seat's perspective, including confirmed counters with reversed orientation.

| Policy | Active seat's price | Same-turn draw | Same-turn growth | Draw rate minus parity, 95% interval |
| --- | --- | ---: | ---: | ---: |
| Fixed | Equal count | 30/135 (22.2%) | 17/135 | Reference |
| Fixed | Received extra | 4/43 (9.3%) | 6/43 | −12.9 pp [−22.9, −1.7] |
| Fixed | Paid extra | 38/66 (57.6%) | 19/66 | +35.4 pp [+22.9, +47.4] |
| Adaptive | Equal count | 30/135 (22.2%) | 17/135 | Reference |
| Adaptive | Received extra | 5/42 (11.9%) | 6/42 | −10.3 pp [−21.4, +1.6] |
| Adaptive | Paid extra | 37/69 (53.6%) | 22/69 | +31.4 pp [+19.1, +43.5] |

Resample whole boards within each field and seat, then pool eligible turns within each resample. Percentile intervals use 4,000 draws, seed 702 for prices and the existing build report's seed 842 for paired metrics. The same boards occur across price categories and arms. Closing multiple deals can change the classification. The script also reports every close and every last close without the pre-growth condition. Those counts cannot be pooled as independent evidence.

## Was a funded purchase delayed?

The stored actions omit roll results, hand snapshots, hidden purchases and theft contents. The [follow-up script](../evaluations/v3_purchase_followup.py) obtains only the original public board layout from the seed and checks its recorded hash. It does not generate the dice or recover the deck. It prices the acting seat's direct city, settlement and draw before and after each of its own early confirmations. Settlement checks require a connected, distance-legal site and available pieces, city checks require an existing settlement and remaining city, and draws require deck stock. The comparison assumes open offers can be closed or withdrawn. It excludes bank conversions, linked builds and future player deals.

The second setup site supplies the starting cards. Legal hero offers, acceptances and payments reveal lower bounds. Public transactions and spending update both bounds. An unknown roll adds no guaranteed income and at most each resource's best simultaneous payout on the current board. A theft can reduce any positive lower bound by one, or raise each possible resource count by one for the recipient. Monopoly and our own discarded cards update the bounds. Individual resource maxima need not be jointly feasible. This intentionally leaves many positions unresolved. Opponent hand identities, future purchases and private outcomes do not enter these estimates.

A direct option is proven available when its whole recipe fits the lower bounds and the board supports it. A confirmed loss requires the post-trade upper bounds to exclude that recipe. Later spending is attached only as an outcome.

- Across **528 fixed and 531 adaptive** own-turn closes, the lower bound proved a purchase possible before 15 fixed and 14 adaptive deals. All were development cards. In 13 cases per policy a city or settlement followed and no development card was bought later that turn. The bounds did not prove any direct purchase became impossible because of a deal. This is a weak test with low coverage.
- Seed 131004107, table turn 4. Both arms exchanged wood for sheep. Each could still draw afterward, ended the turn without another purchase and bought a card on turn 8. The exchange did not remove the direct draw.
- Seed 131004031, table turn 4. The fixed policy offered sheep before exchanging wheat for sheep. That earlier offer establishes that a development card was affordable before the exchange. The history leaves its remaining wheat uncertain. Both arms bought development on turn 8. There is no proof the trade forced a wait.

Three examples illustrate the difference between a price and the entire turn. On seed 131004026 the fixed policy exchanged brick for ore, then the ore for brick and sheep, netting one sheep. The learner exchanged brick for sheep. Neither purchased after those deals on that turn. On 131004062, table turn 15, the fixed policy drew and laid a road while the learner paid wheat for wood and then three wheat for brick and sheep before settling. On 131004065, table turn 14, the learner exchanged sheep and wood for two ore before upgrading. Growth occurred on own turn four versus nine. None of these action sequences isolates the effect of changing one price.

**Next measurement.** In future paired games, record the acting seat's pre-confirmation hand, legal build menu, public stock and port rates. Label the direct and bank-funded alternatives that survive each quote before comparing decline and accept under matched continuations. The current trace cannot identify those bank-funded alternatives exactly.

## Reproduce

This is an ordinary paired arena, without the shared-panel changes file. The script uses the completed-arena validator, verifies the report, action hashes, counts, board pairing and early turn order, then calls the same geometry, metrics and aggregation functions as the [build report](../evaluations/v3_build_report.py). No decisions, games or continuations run.

```sh
python -m unittest tests.test_v3_purchase_followup tests.test_v3_build_report
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m evaluations.v3_purchase_followup
```
