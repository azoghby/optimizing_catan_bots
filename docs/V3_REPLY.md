# Forecasting negotiations from earlier turns

**Keep V2.2’s counter policy.** The anonymous model predicts replies better than a fixed price table. Its counter execution estimates improved only slightly. A conservative attempt to suppress low-yield counters would have removed two successful trades from 22 flagged counters and changed none of V2.2’s observed first replies. This experiment exports a forecaster and a diagnostic filter only.

## Data and information boundaries

The fit uses 100 completed four-player games from the public competition archive ending December 23, 2026 at 00:25 UTC. Evaluation uses 153 later games from December 23 at 14:05 through December 26 at 17:20 UTC. Deduplicate by game ID, exclude departures and separate the 20 V2.2 ranked games as diagnostics. The later archive contains 27 bot IDs absent from fitting. IDs only label evaluation subsets. Earlier work studied parts of these archives, so these are chronological model checks, separate from unseen policy confirmation.

For each original offer, record the first explicit response per other seat. Several counterprices from one player count as one reply. Silence has its own count and contributes no inferred rejection. For acceptances, the second label asks whether the original executed with this respondent. For counters, it asks whether the exact first counter executed. A counter can remain live after cancellation of its parent. A cancellation of the counter counts as no execution, even when another supplier prevailed. A pending quote without a terminal event supplies no execution label. No-execution need not mean the price was refused. Only 3,645 of 9,616 first counters drew an explicit rejection.

Estimate the three reply probabilities by original price, measured in cards offered and requested. Group accept-to-close outcomes by original price and counter-to-close outcomes by counter price and whether the supplier met the exact original request. Apply one pseudocount per outcome. The within-game model starts each seat with 16 observations distributed according to the fitted rates. Update the replying seat’s response tendency and the original proposer’s execution tendency only after their turn’s events are complete. The current turn never enters a prediction. Reset history at game boundaries.

## Later-game forecasts

| Forecast | Observations | Population log loss | Updated log loss | Population Brier | Updated Brier |
| --- | ---: | ---: | ---: | ---: | ---: |
| First explicit reply | 162,265 | 0.37300 | 0.30011 | 0.17366 | 0.14797 |
| Reply from unseen supplier | 106,994 | 0.39520 | 0.31118 | 0.18817 | 0.15802 |
| Close after acceptance | 5,121 | 0.70087 | 0.68036 | 0.50723 | 0.48712 |
| Close after acceptance, unseen proposer | 4,033 | 0.70884 | 0.69137 | 0.51516 | 0.49787 |
| Close after counter | 9,616 | 0.19920 | 0.19486 | 0.09713 | 0.09615 |
| Close after counter, unseen proposer | 7,106 | 0.20994 | 0.20570 | 0.10300 | 0.10206 |

Brier sums all outcome classes, including both classes of a binary prediction. Another 7,640 response opportunities were silent. To check concentration, weight games equally instead of weighting every reply equally. Mean reply log loss fell from 0.44577 to 0.37992, improving on 151 of 153 boards. Counter closing log loss went from 0.26735 to 0.26390, improving on 90 of 148 boards with counters. These descriptive checks share correlated decisions within boards.

## When the proposer improves the price

After a counter, inspect that proposer’s next original before any non-negotiation event. A sweeter price gives the supplier at least as much of each resource and takes no more, with one strict improvement. Exclude ingredient substitutions from the comparison. Track whether the original or the supplier’s first new counter actually closes with that supplier.

| Next original | Cases | Silent | Direct closes | Including first counter closes |
| --- | ---: | ---: | ---: | ---: |
| Sweeter | 476 | 7 | 25 | 30 |
| Equal or worse | 828 | 39 | 8 | 19 |

Adding payment without changing the request accounted for 22 closes in 255 sweeter offers. The raw rates suggest a benefit but are strongly selected. Only 23 strata contained both types of follow-up with the same game, proposer, supplier and original price bucket. Those strata produced one close among 29 sweeter offers and zero among 65 others. The archive cannot identify the counterfactual value of giving up an additional card. A future paired test should compare sweetening with waiting and banking at the same live prompt.

## Counter suppression probe

Preserve every premium counter and original proposal. Flag only one-for-one counters when the proposer has at least eight previously resolved counters in the same bucket and the model predicts below 4% execution. Only 22 of 9,616 first counters qualified. Two of the 22 closed and seven drew explicit refusals. Dropping these prices does not look promising.

V2.2’s separate games had 93 first counter replies, of which 14 closed. Nine of 75 premium counters and five of 18 others closed. No counter qualified for suppression. There was one further counter outside the first-reply sample. Observed acceptance and counter rates cannot be directly compared as strategies because players choose different responses for different offers. Improving opponent prediction alone does not demonstrate a better action.

## Reproduce

The command reads existing public replay caches, prints sorted-ID digests and split dates, fits the tables and scores each game without playing any games.

```sh
python -m evaluations.goal_v3reply_audit
python -m unittest tests.test_v3reply tests.test_v3market tests.test_v3retry tests.test_v3adapt tests.test_v2bargain
```
