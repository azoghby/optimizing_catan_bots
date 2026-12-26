# Saving export cards on a planned bank purchase

**Keep the bank-relative bidder experimental.** Public evidence of supplier stock predicts direct execution better than price alone. Per-supplier updates improve the ranked sample but weaken both local checks. The stronger lead is a valuation issue. V2.2 already counts a purchase as funded when it can pay the bank, obscuring the benefit of keeping two export cards through a player trade.

## Where did two or more net cards go?

Count every transaction from the hero's perspective on the [completed comparison](V3_TEMPER.md) and 20 separate V2.2 ranked games. The two local arms share boards. A net loss of at least two cards included only three-for-one domestic trades and three- or four-for-one bank trades.

| Sample | Our original | Rival counter | Rival original | Bank 3 for 1 | Bank 4 for 1 | Bank with no later purchase this turn |
|---|---:|---:|---:|---:|---:|---:|
| Population, 128 boards | 3 | 4 | 0 | 187 | 268 | 47 |
| Adaptive, same boards | 4 | 3 | 0 | 199 | 265 | 51 |
| Ranked, 20 boards | 0 | 1 | 1 | 45 | 49 | 15 |

Every expensive local domestic transaction preceded a purchase on the same turn. One of the two ranked trades did. This does not identify waste, since an exchange can support an award, later build or hand-size reduction. No blanket veto is justified. Bank payments are a much larger opportunity.

## Public price sensitivity

Track a conservative per-seat resource floor before each original. A legal proposal or acceptance proves possession of its payment. Apply public exchanges, builds, discards and Year of Plenty. Lower every positive victim floor by one for a theft, and clear the monopolized resource for all other seats. Ignore production, setup grants and unknown receipts so the same evidence is available in both archives. Unknown supply includes many affordable offers. Count a single explicit first reply per original and supplier. Silence supplies no label. The outcome is execution of that exact original with that supplier. Closure reflects our confirmation, competing sellers and rival willingness.

Fit on the first 64 Population boards by scheduled order and evaluate on the other 64 paired boards and the separate ranked games. These cohorts are disjoint in game, with repeated opponents possible. Ranked games predate the local exercise. This checks domain transfer, with no claim of a prospective ranked test. Add one success and one failure per price. Shrink the price-plus-stock estimate toward the price rate with 16 examples. The personal version adds the anonymous supplier's prior completed turns in that game only. Lower binary Brier is better, pooling replies across the four standard prices.

| Evaluation | Replies | Price only | With stock floor | With personal updates |
|---|---:|---:|---:|---:|
| Population | 24,717 | .019638 | .019311 | .019407 |
| Adaptive | 24,732 | .019896 | .019585 | .019697 |
| Ranked V2.2 | 8,631 | .014699 | .014661 | .014485 |

When we offered two for one and the supplier had proven stock, the seller accepted 57/151, 54/143 and 12/37 times respectively. Direct execution was 27/151, 23/143 and 4/37. Without proof of stock, executions were 16/461, 19/469 and 3/170. For parity with proven stock, executions were 126/1,257, 125/1,248 and 20/338. Nearly all proven two-for-one cases sweetened an earlier offer for the same bundle with no intervening transfer. These sweetened prices closed 27/146, 21/133 and 4/37. Paying one extra unit therefore correlates with more direct fills in selected situations. These are different requests and choices, and the data contain no unplayed cheaper alternative. For premium asks requesting two cards, proof was much less compelling on ranked games (4/550 versus 59/6,020 without proof).

## Intervention and exposure

`evaluations.goal_v3price.Candidate` inherits V2.2. Immediately before a 3-for-1 or 4-for-1 bank exchange, consider one original for the same card using two fewer copies of the same payment. Require a publicly proven supplier below six visible points, with visible points plus held development cards below eight. The costlier bank route must already add enough material to directly fund a new city, reachable settlement or development draw. Keep the city-funding guard, offer limit and duplicate check. Abstain at six actual hero points or more, and whenever Monopoly is playable.

A fresh bot at confirmation cannot know which branch proposed a price. Only when V2.2 cancels, recheck the matching bank alternative, purchase and city guard. Only a direct acceptance on the exact qualifying terms with an eligible supplier and modeled added risk below .04 may replace cancellation. This can also change an ordinary original meeting the same criteria. No counter, off-turn decision or selected V2.2 confirmation is overridden. Opponents still benefit from receiving the exports. Saving two cards is conditional on that particular trade replacing the planned bank payment.

| Opportunity screen | Population | Adaptive | Ranked |
|---|---:|---:|---:|
| Expensive bank imports | 455 | 464 | 94 |
| At least one publicly proven supplier | 208 | 201 | 39 |
| Already at least 12 own offers this turn | 223 | 244 | 48 |
| Proven supplier, untried terms, below cap, both sides below six building points | 43 | 39 | 13 |
| Above screen plus a later same-turn purchase | 38 | 37 | 13 |

Counts are opportunities within historical plays. The traces omit legal menus, exact hands and hidden points. The last two rows use buildings alone to screen scores, so they overstate eligibility when awards or development cards intervene. Later purchases are descriptive labels only. Reconstructing the ranked seat's filtered prefix before each of its 13 screened payments shows six directly funded a qualifying purchase (four draws, two settlements). A purchase later that turn often required another intervening step.

On the **200 older V2 stress boards**, 811 expensive bank moves included 242 with spare proposal capacity and hero below six. In 83 of these, a public supplier below six could pay. V2.2 reproduced all 83 archived actions. If every proven low-score supplier were to accept, V2.2's existing margin check alone would confirm only one of 70 untried parity prices and zero of 79 two-for-one prices. The new bidder changed 51 of 83 prompts, nine parity and 42 two-for-one. These are cached decision checks. The hypothetical confirmations neither imply supplier acceptance nor measure a win improvement.

Before promotion, run matched unseen boards and record actual extra offers, accepted prices, saved bank spend, rival purchases and wins. A lower bank bill could still be a poor bargain if it finances a rival.

## Reproduce

Use the pinned local environment and archives. The default command validates the completed report and action hashes. The second command reads historical stress prompts only.

```sh
python -m evaluations.goal_v3price_audit
python -m evaluations.goal_v3price_audit --prompts
python -m unittest tests.test_v3price
```
