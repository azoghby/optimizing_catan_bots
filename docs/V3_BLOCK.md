# V3 robber placement and Knight timing

**Keep the challenger experimental.** The earlier [early blockade experiment](V2_BLOCK.md) changed victims and tiles together. On [448 matched boards](AUCTION_V2_PROGRESS.md) it gained 44 wins and lost 44. Its voluntary hold logic affected none of 167 historical Knight prompts. The earlier [resource-aware benchmark](OPENHEX.md#resource-aware-robber-benchmark) also showed considerable timing variation. The new question is narrower. Can better resource denial help while leaving the theft target under V2.2’s control?

## Intervention

`evaluations.goal_v3block.Candidate` starts with the V2.2 decision. It retains V2.2 when any rival shows at least seven points or we have at least eight, preserving late threat handling. It also keeps the original move with missing or stale hand samples, a victimless move, an existing self-block choice or no alternative tile touching the same victim.

For the remaining decisions, each legal alternative steals from the same person. The distribution of our immediate theft is therefore identical. In each public hand sample subtract one of the victim’s physical cards, weighting by multiplicity. Compare a roll of the target number with and without blocking that hex. Keep simultaneous income from other hexes on the same number. Recompute shared bank shortages, lone-claimant allocations and the remaining stock available to pay for port imports. Skip any tile producing for us.

Score the best project still available to each affected rival, using [the V3 trade projects](V3_TRADE.md), including one-road awards and near-Army draws. Discount value by the square of one plus missing cards after imports, and add 0.08 per remaining card. Credit incidental denial against other seats at half weight. Weight the difference by the chance of rolling the number and require an improvement above 0.015. These coefficients are hypotheses. The horizon is one roll. The calculation omits bank changes for players whose payouts are identical, future Knight movement, discards, deals and spending between rolls.

One regression fixture puts the victim on a six wheat and a nine ore. With three wheat and two ore the nine is preferable. With one wheat and four ore, wheat becomes more valuable despite the possibility of stealing some ore now. The same theft victim is retained in both cases.

Before rolling, a player holding exactly seven cards can steal an eighth with a Knight, then lose four to a seven. The challenger rolls first in that situation only when there is a potential theft, the current robber is not on our production, and we cannot claim or defend Army immediately. The original bot decides again after the roll. This does not alter development card eligibility.

## Cached diagnostic

Use the first 30 local V2 stress boards, 96230000 through 96230029. At every archived Sites robber or Knight prompt, replay the filtered observation with V2.2 and record the intervention on that decision only. Later observations follow the archive, regardless of the intervention.

- Of 165 placements, 18 on 14 boards changed tiles. Ten followed a Knight. All retained the same victim. Nine of the 18 selected a less frequent number.
- On these 18 decisions, victim production exposed to the block rose from 127 to 137 pips, counting cities twice. Exposure across all rivals fell from 208 to 178. The challenger sometimes releases a productive shared tile to concentrate on one person. This is an important possible cost.
- Of 88 Knights, 48 came before the roll. Two of those had a seven-card hand. Both were outside the safe timing window and no Knight was delayed. Timing therefore has no demonstrated effect here.
- Incremental time across the 253 adjustment calls measured 0.010 ms median, 1.323 ms p95, 1.834 ms p99 and 3.035 ms maximum on one run. The underlying V2.2 decision is excluded.

These are frozen position comparisons. Higher denial of the selected rival cannot establish a win gain. In fresh paired continuations, measure our wins, the target’s next scoring purchase and incidental opportunities handed to the other seats. Track the timing rule separately if it begins to activate.

## Reproduce

Use the [pinned environment](OPENHEX.md) and the local V2 stress cache for the audit.

```sh
python -m evaluations.goal_v3block_audit
python -m unittest tests.test_v3block tests.test_v2block tests.test_v3trade tests.test_v2threat tests.test_v2win tests.test_rfinish
```
