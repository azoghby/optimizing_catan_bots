# Learn which public trade offers close

The [learner](../evaluations/r_tradelearn.py) predicts whether an original offer leads to an executed exchange, including an accepted counter. The [candidate](../evaluations/goal_rtradelearn.py) uses this probability to order similarly priced ordinary offers. It keeps Auction V2’s own valuation, late-game restrictions, confirmations, threat checks, Monopoly tactics and offer cap. The [snapshot](../evaluations/r_tradelearn_weights.json) is frozen. The offline player and ranked client never refit the model.

## How to run a learning cycle

Use the Python environment in [Auction V2](AUCTION_V2.md). Training requires NumPy. Policy inference uses the standard library and the existing game engine. Supply time-ordered directories of local, completed four-player OpenHex replay files named by 16-character game ID. Keep an untouched last cohort.

```sh
OPENBLAS_NUM_THREADS=1 python -m evaluations.r_tradelearn \
  .local/openhex/competition .local/ladder/live2/opponents .local/ladder/live2/replays \
  --out .local/ladder/trade-candidate.json
python -m unittest tests.test_r_tradelearn
```

Each block is scored using earlier games only. Then its completed games become eligible for the next fit. The exported model is the one tested on the final block, which remains excluded from training. The command rejects overlapping completion times and duplicate game IDs. It writes a new file exclusively and refuses to overwrite an existing snapshot. Append another chronological directory to score a new version after incorporating the previous holdout. Keep cohort membership fixed between runs. A mutable directory can otherwise change the historical split.

The artifact records the feature schema, population, proposal count, positive count, training cutoff and a hash of ordered training inputs and labels. Verify calibration and matched wins before promoting any new version. Replay folders, player identities and account data are unnecessary at inference time.

## Labels and public information

* Each original proposal creates one example. Its inputs are captured before processing the proposal. A linked counter updates the original’s label if that counter executes. A direct acceptance that the proposer never confirms remains a failed closure.
* Explicit all-rejected offers and canceled offers with at least one public response supply negatives. A canceled proposal without an observed response is censored. A counter counts as a response. Replays with aborted status are excluded even when a completion timestamp exists.
* A public ledger tracks hand sizes and conservative per-resource lower bounds from production, spending, known exchanges, discards and public card effects. An unknown theft lowers each positive bound of the victim by one and increments only the thief’s hand size. Neither the stolen type nor a hidden development card’s identity is used, even if visible to the acting player.
* Features include price ratio, resource identities, repeated terms, visible points, prior deal volume, reciprocal interest, past replies at a similar price, feasible suppliers and whether the offer might complete a buyer’s project. The project features approximate material affordability. They ignore ports and legal build locations. Account names, identifiers, hidden holdings, game winners and future actions do not enter the model.

## Chronological evaluation

The comparison predicts closure from the historical give-count and ask-count alone with ten pseudo-observations at the training base rate. The learned model uses regularized logistic regression with an unpenalized intercept and ridge penalty 8. Both methods train on the same earlier proposals. Lower Brier scores and log loss are better.

| Earlier games → next games | Offers | Executed | ROC AUC, ratio → model | Log loss, ratio → model | Brier, ratio → model |
| --- | ---: | ---: | ---: | ---: | ---: |
| 102 → 60 opponent games | 12,580 | 1,090 | .692 → .828 | .283 → .235 | .07691 → .06713 |
| 162 → first 18 ranked games, all seats | 4,411 | 370 | .729 → .812 | .259 → .236 | .07182 → .06705 |
| Same 18 games, our seat only | 2,516 | 148 | .686 → .803 | .207 → .189 | .05312 → .05056 |

The fitted snapshot used 26,440 proposals and 2,719 executions. One aborted historical replay was excluded. In the 18-game ranked cohort, 3,050 offers were refused, 991 received responses but did not close, 279 closed directly and 91 closed via counter. Two unanswered original offers were censored. The interrupted ninth game contributes only actions that actually occurred. This diagnostic does not attribute a game outcome to the departure.

Resampling held-out games as whole units with replacement 2,000 times, the 95% intervals for model minus ratio Brier score were −.01161 to −.00822, −.00666 to −.00302 and −.00396 to −.00119 respectively. Games can still share opponents. We do not have an independent new-player test. The model predicted 4.90% closure on our offers versus 5.88% observed. Within our 1,860 one-for-two asks, 61 executed and ROC AUC was .759, so discrimination persists even with the price ratio held fixed.

## Ranking experiment

Before seven actual points, consider only prices from the remaining ordinary menu with the same numbers of cards given and received as the baseline’s first choice. The maximum score adjustment is 0.06, reached at 25% predicted closure. This preserves the existing price class. New offers are never generated by the model. Proposals outside this near-tie window keep their original priority.

A high closure probability can favor prices that help rivals. Opponent responses to unposted prices are unknown. A matched game trial is required to evaluate winning strength. The frozen policy hash starts with `b25d0c1ffe4b`, the learner with `597ce759a89d` and the weights with `a92d244f96bb`.

## Public traces from simulated games

A separate audit applied the frozen model to our seat in 200 earlier local stress traces. Across 25,407 labeled originals there were 2,418 deals. The learned ranking achieved ROC AUC .762 and log loss .291 versus .579 and .334 for the historical ratio baseline. Log loss improved across all five opponent fields. The forecast was underconfident about conversion. Predicted closure averaged 5.11% and observed closure was 9.52%. The largest difference occurred against Dealer-heavy tables, where 5.18% was predicted and 12.86% executed.

An exploratory calibration test rescaled each seller’s odds by its observed divided by expected closures, adding five to both counts and updating only after each turn. On the 60-game cohort it changed log loss from .2350 to .2339. On the first 18 ranked games it changed .2356 to .2342. On simulated traces log loss improved from .2908 to .2822 but ROC AUC fell from .762 to .757. This adjustment was explored after examining the cohorts. It remains outside the ranked experiment.

A local simulation exposed an empty Monopoly collection omitted by the event serializer. The ledger now treats omitted empty resource collections as zero. Retraining reproduced the exact snapshot bytes. The initial three completed simulation boards were set aside and the trial restarted from board one with the corrected ledger.
