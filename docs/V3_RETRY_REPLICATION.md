# Selective retries on two production baselines

**Retire the current combination from further strength screens.** It reliably reduced negotiation workload. The first screen's small win gain did not repeat, and both comparisons hint at fewer favorable opening trades. If shorter negotiations justify one more experiment, isolate the refusal filter and preserve V2.2's ordering of the surviving offers.

## Matched comparisons

Both comparisons use 128 complete four-seat boards with eight boards per seat and field. Panel1 changes V2.2 to [Market](V3_MARKET.md). Panel2 changes Builder to Select, which inherits Builder's placement and city decisions plus the same Market hook. Panel2 compares these two arms directly on each board. The shared V2.2 games serve only to check lineage. The panels use different seeds and revisions, so their difference cannot identify an interaction with the production policy.

| Change | Wins | Gains / losses | Difference in points [95% interval] | Exact p | Changed choices | Changed economic traces |
|---|---:|---:|---:|---:|---:|---:|
| Market minus V2.2 | 49 → 53 | 6 / 2 | +3.13 [−0.78, +7.03] | .289 | 120 | 33 |
| Select minus Builder | 44 → 43 | 4 / 5 | −0.78 [−4.69, +3.13] | 1.000 | 113 | 28 |

Field-level wins moved by +1, +2, 0, +1 in Normal, Mixed, Resistant and Novel on panel1. Panel2 moved −1, −2, +3, −1. No field showed a positive gain on both samples. The few winner changes and multiple comparisons rule out a strong conclusion about particular rivals.

## Where the first decision changed

Every original first disagreement was a hero one-for-two proposal. The first change arrived by table turn 24 on 102 boards in panel1 and 86 in panel2. An economic difference is the first differing recorded action after removing unexecuted negotiation messages and reducing completed confirmations to parties and transferred resources. Equal traces cannot rule out different observations or beliefs.

| First-change measure | Panel1 | Panel2 |
|---|---:|---:|
| Economic difference in the same turn | 2 | 3 |
| First economic difference later | 31 | 25 |
| Messages changed, economic sequence identical | 87 | 85 |
| No change at all | 8 | 15 |
| First changed order filled, including linked counters | 1 → 16 | 3 → 18 |
| Total hero deals from the prompt through turn end | 39 → 36 | 45 → 43 |
| Favorable deals in that interval | 13 → 11 | 15 → 14 |
| Purchases in that interval | 19 → 19 | 21 → 21 |

The two-for-one replacement, where we pay two for one, explains much of the discrepancy between faster fills and final deal count. In panel1 this happened on 18 boards, with first-order fills rising from zero to four while remaining-turn deals fell from ten to nine. In panel2 it happened on 26 boards, with fills rising from two to seven and remaining-turn deals falling from 16 to 14. Replacements at parity accelerated the first deal without changing the remaining-turn total in either sample. These categories are chosen by the policy and cannot establish which replacement caused a win. All eight first-panel win changes and eight of nine second-panel changes had their first economic divergence later than the changed offer's turn.

## Opening liquidity

Opening covers the first six turns per seat. All games reached turn 24. Favorable means we received more cards than we paid on our own turn, including counters and excluding bank trades. This omits timing, scarcity and project value. Bank cost is maritime exports minus imports. Growth counts paid settlements and cities.

| Aggregate over all 128 boards | V2.2 → Market | Builder → Select |
|---|---:|---:|
| Opening original offers | 5,501 → 5,220 | 5,527 → 5,314 |
| Opening own-turn deals | 499 → 498 | 547 → 544 |
| Favorable own-turn deals | 132 → 124 | 143 → 137 |
| Own-turn net resource cards | +37 → +25 | +42 → +37 |
| Net resource cards including off-turn deals | +157 → +148 | +166 → +163 |
| Bank cost | 278 → 275 | 272 → 266 |
| Turns with a paid purchase | 447 → 447 | 447 → 447 |
| Growth | 146 → 145 | 147 → 149 |

Favorable opening deals changed by −0.063 per board [−0.133, −0.008] and −0.047 [−0.125, +0.016]. Own-turn opening net cards changed by −0.094 [−0.188, −0.016] and −0.039 [−0.141, +0.039]. The direction repeated, but the second sample remains compatible with a small gain. No clear purchase delay is apparent at this resolution. A turn with one purchase can still be less productive than a turn with several.

Across entire games, worse retries after unanimous refusals fell from 1,507 to 332 and from 1,358 to 340. None executed directly in any arm. Linked counters supplied 11 → 2 and 10 → 4 fills. Total offers per own turn fell by 0.377 [0.285, 0.478] and 0.336 [0.262, 0.416]. Whole-game own-turn net cards rose from +186 to +189 and +199 to +203. The small opening loss did not persist as a whole-game deficit. Timing and changing game lengths limit any attribution.

## A smaller alternative

Keep the existing hard evidence requirement for a strictly worse one-for-two price after unanimous rejection with no intervening stock or willingness signal. Keep Market's supplier exception, which protects plausible unusually willing suppliers seen in the [historical audit](V3_MARKET.md). When that specific proposal fails the check, remove only other premium proposals failing the same check from the original capped shortlist. Leave the remaining scores and order untouched, then use V2.2's city guard and normal fallback. Do not move parity or two-for-one prices up because they are easier to close. Preserve current proof precedence and the offer budget. This differs from the earlier strict filter by retaining the supplier exception and limiting removal to premiums.

If tested, prioritize negotiation workload with predeclared safeguards on favorable opening trades, purchases and wins, using the same underlying policy in every arm. The evidence here supports fewer wasted messages. A claim of stronger play needs independent data.

## Reproduce

Run in the pinned ladder environment. The reader verifies completed shared panels, raw game ledgers, action digests, timing and identical controls before joining arms. Outcome intervals use the arena's paired bootstrap. Flow intervals use 5,000 paired board resamples within seat and field. Whole-game rates are averaged per board, with each board's own number of hero turns as denominator. These are unadjusted exploratory comparisons.

```sh
PYTHONHASHSEED=0 python -m evaluations.v3_retry_replication
python -m unittest tests.test_v3_retry_replication
```
