# Learning an opponent’s willingness to negotiate

**Experimental.** On the 21 later elite games, updating each seat’s response distribution beat a fixed population prior in log loss on all 21 boards. Direct acceptance improved by much less. The result justifies testing bid order in self-play. It gives no estimate of win-rate change.

## Public evidence

Use the 42 distinct completed elite games cached in `.local/v3/elite`. Sort by completion time and game ID. Estimate the prior on the first 21 games, ending December 25, 2026 at 23:58 UTC. The next 21 ran from December 26 at 01:16 to 17:20 UTC by completion timestamp. SHA-256 digests of ordered game IDs joined by newlines, without a trailing newline, are below.

- Training `90ad7c2a179a60397b8f0963eee2ddd58448942c729660882e581def88cba3a3`
- Evaluation `f6cee200107d2b9e2b4c0b4d41d0ef02254d64a19cf35dfb8e31123f45f80218`

Use each seat’s first explicit response to an original proposal. Count one counter even if the player submits several. Exclude silence, responses to counteroffers and terms outside the bidding policy. A refusal can reflect a missing resource or lack of interest. We cannot distinguish those from a response alone.

| Cards offered for cards requested | Accepted first | Countered first | Rejected first |
| --- | ---: | ---: | ---: |
| 1 for 1 | 307 | 487 | 4,406 |
| 1 for 2 | 23 | 150 | 3,619 |
| 2 for 1 | 143 | 109 | 1,022 |
| 3 for 2 | 6 | 43 | 597 |

The adaptive forecast starts with 16 responses distributed according to that price’s prior. Update after scoring each new reply, using only earlier public responses by that seat at the same price in the current game. Reset every game. There are no persistent names or IDs. A new opponent receives the population prior. The holdout included 20,287 replies, of which 302 were a seat’s first response at a given price.

| Score, lower is better | Population | Adaptive | Games improved |
| --- | ---: | ---: | ---: |
| Three-way log loss | 0.404305 | 0.343589 | 21 / 21 |
| Three-way Brier, summed classes | 0.201766 | 0.178012 | 21 / 21 |
| Binary acceptance Brier | 0.033131 | 0.032451 | 19 / 21 |

Repeated offers are correlated. These scores weight replies equally and frequent traders contribute more. The split tests later games with possible repeat participants. It does not establish performance on entirely new opponents.

## Bid experiment

`v3adapt` reranks only V2.2’s existing remaining shortlist. Multiply each potential supplier’s response score (acceptance plus one quarter of counter probability) by the fraction of public hand samples that can supply the whole request. Use the best supplier’s result. Vary the original bid score multiplier from one half to one using the square root of the score relative to the best supported offer. This is an ordering heuristic. The response data already reflect some scarcity, so the multiplier could penalize rare cards twice. Preserve the city funding check, offer cap and winning proofs. Revert to V2.2 when history is missing or stale, the supplier samples are incompatible or the agent holds eight or more points. `v3adaptpop` uses the same adjustment with only the population distribution.

On each of 200 local V2 stress boards, identify the first original one-for-two proposal from Sites on or after turn 20. Replay only V2.2’s bidding routine on the filtered observation. This deliberately selects expensive asks.

| Bid routine | One for two | One for one | Two for one | Three for two | Changed from V2.2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| V2.2 | 200 | 0 | 0 | 0 | 0 |
| Population | 146 | 48 | 6 | 0 | 58 |
| Adaptive | 156 | 39 | 4 | 1 | 65 |

Within-game history changed 32 choices versus the population ablation. A different action may request a different resource at the same price. Proposal counts alone cannot establish whether a deal closed, how many more bids followed or which side benefited. Compare paired full-game wins, number of attempts per executed deal, concessions and discarded strategic projects before promoting either policy.

## Reproduction

Use the [pinned environment](OPENHEX.md). The first audit requires the elite cache and the second requires the original 200 local V2 stress traces. Both are read-only.

```sh
python -m evaluations.goal_v3adapt_audit
python -m evaluations.goal_v3adapt_audit --prompts
python -m unittest tests.test_v3adapt tests.test_v3trade tests.test_v2bargain tests.test_v2win tests.test_v2threat tests.test_rfinish
```
