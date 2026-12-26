# V3 confirmation audit

**Test the cost of accepting an extra card late in the game.** Only five of 85 late confirmations had a second executable supplier at the same price. A much larger group of 34 gave us more cards than we spent without unlocking another immediate project or saving an import. Cancellation gained nine historical wins there, but the last eight boards in that subset were flat. This exploratory result does not justify a veto.

## Availability, willingness and competition

Use the archived acting seat’s filtered history, hand, public bank and legal actions. Reproduce the V2.2 direct confirmation, original price, supplier features and turn. Another supplier is plausible when at least half of its current posterior samples contain the entire request. An executable supplier must have actually accepted and appear in the legal menu. A counterprice is a distinct alternative. As in the [reply study](V3_REPLY.md), a player with cards can decline, counter or remain silent.

| Current decision | General, 199 | Late, 85 |
| --- | ---: | ---: |
| Another plausible supplier outside the direct choices | 117 | 57 |
| Another legal seller at this price | 20 | 5 |
| Lower visible score and no higher estimated project unlock among those sellers | 1 | 2 |
| At least one counterprice | 55 | 23 |
| Counter affords a project the selected price misses | 0 | 1 |
| Selected price unlocks a project for us | 123 | 41 |
| Selected price loses a previously funded project | 15 | 6 |
| Selected price saves a bank import fee | 8 | 7 |
| Chosen supplier unlocks a project in at least half its compatible worlds | 49 | 29 |

Counts can overlap. A lower visible score can conceal more hidden points. A supplier’s potential gain is measured after conditioning on its ability to pay. Project menus include cities, reachable settlements, one-road expansions and awards, and development purchases from [the trade experiment](V3_TRADE.md). Preserve each recipe’s inputs, use the current port prices and bank stock and compare the cheapest import fee paid in extra cards. The check omits alternative future deals, multi-turn production, chained builds and voluntary development plays.

## Historical paired outcomes

Each matched future changes only the first confirmation versus cancellation. V2.2 acts on both continuations. Later negotiations may still occur. Neither switching suppliers nor taking a particular counter is an observed intervention. Positive differences favor canceling. The descriptive 95% percentile intervals resample whole decision boards 5,000 times, keeping both futures together.

| Panel and selection | Boards | Confirm wins | Cancel wins | Gains / losses | Difference, percentage points |
| --- | ---: | ---: | ---: | ---: | ---: |
| General, all | 199 | 135 / 398 | 130 / 398 | 45 / 50 | −1.26 [−6.04, +3.52] |
| Late, all | 85 | 58 / 170 | 63 / 170 | 23 / 18 | +2.94 [−4.71, +10.00] |
| General, extra cards without unlock or import saving | 49 | 33 / 98 | 27 / 98 | 8 / 14 | −6.12 [−14.29, +2.04] |
| Late, extra cards without unlock or import saving | 34 | 23 / 68 | 32 / 68 | 16 / 7 | +13.24 [0.00, +26.47] |

The late subset gained eight, one and zero net wins on 24, two and eight selected boards across the historical 120/40/40 splits. The general subset lost seven, tied and gained one. These splits were used in the [return-pick study](R_DRAFT_PAIRS.md) and the local [position-value work](R_VALUELEARN.md). They have been examined repeatedly. The [V3 value estimate](V3_VALUE.md) also rewards accumulated trades, which may reflect strong players finding good offers. Avoid treating the volume bonus as a reason to confirm. This diagnostic uses neither outcome-trained value scores nor subsequent actions as features.

The subset emerged after several comparisons. Its intervals do not correct for selection. Recheck the fixed definition on additional futures and then entirely new boards. Preserve proven winning lines. Collect explicit partner-substitution branches before inferring a causal benefit from choosing another seller.

## Provenance and reproduction

The [archived panels](AUCTION_DEAL_LOOP.md) select the first eligible direct confirmation from turn 20, with the late panel additionally requiring a partner showing at least seven points. They overlap across the 200 stress boards beginning at 96230000 and contain 281 distinct prompts. Never pool them. Each selected board has one Normal and one Mixed future per panel. A second label set on the same positions can test dependence on sampled worlds but cannot remove selection bias.

Use the [pinned environment](OPENHEX.md), the checked-in general and late JSONL files and original local V2 stress traces. The command prints label digests, coverage and paired summaries. The optional second command accepts only the completed eight-world late panel and checks the archive, prompt and board assignments. Neither command runs games.

```sh
python -m evaluations.v3_suppliers
python -m evaluations.v3_suppliers --late-labels .local/v3/late8
python -m unittest tests.test_v3_suppliers tests.test_v3trade tests.test_v3reply
```
