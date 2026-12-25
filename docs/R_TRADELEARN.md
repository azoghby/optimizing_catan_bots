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

## Matched wins and ordering

**Keep the reranker experimental.** It won 101 of 256 games against 108 for frozen Auction V2. There were 24 gains and 31 losses, a difference of −2.73 percentage points with a 5,000-resample paired bootstrap interval of −8.20 to +2.73 points. The two-sided exact McNemar p-value was .419. The increase in own-turn deals from 11.16 to 11.43 per game also had an interval spanning zero.

| 64 matched boards each | Frozen | Learned order | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| Normal | 25 | 20 | 6 | 11 |
| Mixed | 20 | 24 | 8 | 4 |
| Transfer | 28 | 28 | 8 | 8 |
| Resistant | 35 | 29 | 2 | 8 |

The trial used matched dice, deck and theft streams on seeds 2911704–2911831, 3010400–3010463 and 3510064–3510127. Seats rotated every game. The first board from each field reproduced the archived control’s winner, hero, turns, action counts, market totals, hero moves and search statistics. The learned policy’s mean per-game p95 was 44.77 ms and its slowest observed decision took 430.05 ms.

For a separate diagnostic I replayed the first ordinary bid menu of 2,403 uninterrupted sequences ending in an exchange, using only observed prefixes to choose a price. The learned ordering changed 432 first choices. Among 879 direct one-for-two deals, it advanced the eventual successful price to first place 56 times and displaced it 34 times. For other direct deals this balance was 18 versus 26. For deals through a counter the counts were 22 versus 81. An offer can elicit a useful counter even when its literal terms are unattractive. These conditional labels cannot predict reactions to an alternate sequence.

## Can a more useful label help?

A separate exploratory fit used completed sales that demonstrably supplied a card for a purchase. For each acquired resource, I tracked the public inventory upper bound through the active player’s turn. Spending that drove the upper bound below the acquired quantity implied that omitting the sale would break the recorded payment sequence. The first such dependency had to be a road, settlement, city or development purchase. This conservative rule identified 849 of the 2,719 historical deals. It misses uses obscured by unknown inventory or indirect port conversions.

On the first 20 ranked games, this target gave ROC AUC .828 versus .825 for the original closure estimate scaled by the historical purchase share. Excluding deals that also provably funded a rival’s purchase yielded .829 versus .832. Neither change provides strong support for a more complex outcome model.

## Delayed public calibration

[Calibration audit](../evaluations/r_tradecal.py) and [frozen public inputs](../evaluations/r_tradecal_32.jsonl) reproduce the forecast review without an account, replay download or training libraries.

```sh
python -m evaluations.r_tradecal evaluations/r_tradecal_32.jsonl --limit 28 --skip 24 --premium
python -m unittest tests.test_r_tradecal tests.test_r_tradelearn
```

The artifact contains chronological game IDs, completion times, anonymous seat indices, offer size, a frozen closure score in units of 1e−8 and four possible outcomes. It contains no hand contents, player names or credentials. The header identifies the frozen model by SHA-256. To create a new cohort, give a fresh output path and the local replay folder. Keep the original 32 games at the start when evaluating subsequent outcomes.

```sh
python -m evaluations.r_tradecal .local/ladder/later-public-scores.jsonl \
  --collect .local/ladder/live2/replays --skip 32 --premium
```

The evaluator scores each original before learning from the response. When a turn ends, it updates that seller’s observed and expected closures. Only after a game ends does it update the separate pools for the designated seat and other seats. Each game contributes at most 100 effective offers to each pool. Existing totals decay by 15% per game. The odds correction is the ratio of observed plus prior to expected plus prior, with prior 5 for the current seller and 20 for the earlier games. Both multipliers and their product are bounded to 0.5–2.0. Skipped games still warm up the pooled estimates. The calculation runs separately from the playing policy.

| Games 19–23 | Observed | Frozen prediction | Combined prediction | Log loss, frozen → combined | Brier, frozen → combined |
| --- | ---: | ---: | ---: | ---: | ---: |
| All seats | 182/2,042, 8.91% | 4.03% | 5.52% | .3071 → .2859 | .08046 → .07868 |
| Our seat | 87/559, 15.56% | 5.50% | 8.56% | .5222 → .4719 | .14121 → .13653 |

Earlier games alone reduced our log loss to .4889, and earlier turns alone to .4853. The combined adjustment still substantially underestimated closure. The paired descriptive 95% interval for our Brier change was −.01142 to +.00010 across just five games. It resamples complete games with their original predictions held fixed. The history-dependent prediction errors are correlated. These games informed the calibration design, so the prospective check begins at game 24.

## Prospective checks and chronology

I checked the actual earliest and latest UTC completion timestamps among distinct, completed, four-player records. These bounds refer to game completion. They make no claim about simultaneous game starts.

| Cohort | Earliest completion | Latest completion |
| --- | --- | --- |
| 102 historical games | Dec 6 00:27:07 | Dec 23 00:25:59 |
| 60 later opponent games | Dec 23 14:05:20 | Dec 24 07:28:30 |
| Ranked 1–18 | Dec 24 07:57:04 | Dec 24 20:30:48 |
| Ranked 19–23 | Dec 24 21:15:01 | Dec 24 23:13:20 |
| Ranked 24 | Dec 24 23:38:05 | Dec 24 23:38:05 |
| Ranked 25–28 | Dec 24 23:56:21 | Dec 25 00:37:23 |

In game 24, 31 of our 101 offers closed. The combined correction reduced log loss from .890 to .739 but predicted only 11.16% closure. Games 20–24 had repeated the same three opponents, who frequently paid two resources for one. I specified a second correction before game 25 completed. The implementation was frozen at 23:49:46 UTC on December 24.

For one-for-two offers only, this second correction mixes the combined estimate with a high-willingness estimate at eight times the original frozen odds. A new game starts with a 5% prior blended with one quarter of the previous game’s final high-willingness probability. Each completed turn updates the relative likelihoods for the designated seat and rivals separately. It uses no opponent names. A turn cannot influence its own prediction.

| Games 25–28, our seat | Mean forecast | Brier | Log loss | ROC AUC |
| --- | ---: | ---: | ---: | ---: |
| Frozen | 4.13% | .17286 | .69576 | .546 |
| Earlier games and turns | 7.50% | .16619 | .60518 | .546 |
| Plus high-willingness mode | 11.75% | .16019 | .53440 | .544 |

Actual closure was 81 of 431, or 18.79%. High-willingness mode reduced log loss in each of the four games. Omitting game 26 from both scoring and subsequent adaptation because one rival departed leaves 57 closures among 287 bids, with log loss falling from .60490 to .55015. Across all seats in games 25–28 the corresponding change was .39474 to .36114. The same opponents returned in every game. These results support a correction to the predicted level of activity on this table. Our seat’s AUC remained near chance and the forecast still understated closure. There is no evidence here for promoting a trading policy.

I also ran the unchanged corrections on 25,407 earlier seller quotes in 200 local stress games. In the original rotating field order, frozen, combined and premium log losses were .2908, .2746 and .2744. In blocks of forty Normal, Auction, Dealer, Mixed and Transfer games they were .2908, .2744 and .2741. The premium mode slightly reduced discrimination in both orderings. These are reused simulations and the ordering change is descriptive.

## Pruning low-probability asks

The first scratch filter considered one-for-two asks after at least four ordinary bids, below six actual points, with predicted closure under 2% and no feasible buyer with a prior counter at that ratio. It advanced the next available price within the remaining ordinary menu. In 192 matched boards it won 65 versus 64 for frozen Auction V2, five gains and four losses. Exact two-sided paired p = 1.00. The paired bootstrap interval was −2.60 to +3.65 percentage points. Original proposals declined from 124.01 to 122.14 per game. Own-turn deals held near 11.43. Seeds were 2911840–2911967, 3010368–3010399 and 3010464–3010495.

A retrospective public approximation using visible points and the turn’s proposal slot selected 247 prices without a deal through game 20. In games 25–28 the same screen selected 35 prices with eight completed deals. A second filter retained a price whenever a feasible rival had previously accepted this ratio. It selected only seven prices but still missed two direct deals in game 26. Both occurred on roll three, before the departure on roll nine. A fixed low probability is an unreliable reason to close negotiations on an unfamiliar table.

### Guarded pruning outcome

The second scratch filter required no prior acceptance or counter at the proposed price ratio among feasible suppliers. On 192 disjoint matched boards, it won 67 to the frozen control’s 69, with three gains, five losses, a −1.04 percentage-point change and a 95% paired bootstrap interval of −4.17 to +1.56 points. The two-sided exact paired p-value was .727. Original offers fell by only 0.19 per game, with an approximate 95% interval of −1.88 to +1.50. The pilot used seeds 2911200–2911327 and 3010064–3010127 and reproduced the first archived control of each field. Neither pruning experiment earned promotion.

## Refit after each completed ranked game

The [walk-forward evaluator](../evaluations/r_tradefit.py) uses [anonymous public feature vectors](../evaluations/r_tradefit_32.json.gz) paired with the score ledger. A hash binds the two inputs. The loader verifies the frozen prediction, turn and price size for every one of 9,201 rows. The feature file contains no account handles, hidden cards or recorded hand contents. For games 1–18 it retains the original forecast history. Starting at game 19, it refits the logistic model on the earlier completed ranked games alone before scoring the next game. It preserves the delayed game and turn corrections. Reproduce the review with the following command.

```sh
python -m evaluations.r_tradefit evaluations/r_tradecal_32.jsonl evaluations/r_tradefit_32.json.gz --limit 28 --skip 24
python -m unittest tests.test_r_tradefit tests.test_r_tradecal tests.test_r_tradelearn
```

| Games 25–28 with delayed calibration | Original weights | Expanding ranked fit |
| --- | ---: | ---: |
| Our forecast vs 18.79% observed | 7.50% | 17.03% |
| Our Brier score | .16619 | .15022 |
| Our log loss | .60518 | .48130 |
| Our ROC AUC | .546 | .614 |
| All-seat ROC AUC | .658 | .741 |

The comparison was designed after reviewing these games. Each individual prediction uses only previous games and public prefixes, but selecting this method after observing the batch can still overfit. The three repeated opponents supplied much of the recent experience. A second experimental fit that retained all historical games and gave the most recent five ranked matches five extra copies yielded similar log loss of .4824 on our offers. A plain expanding fit that retained every historical game at equal weight gave .5447. The ranked-only score check was frozen before seeing any game after 28.


### Later ranked games

The evaluator was specified on December 25 around 01:14 UTC using only the 28 games available locally. Game 29 had already completed at 01:05:52 UTC, so I excluded it from strict prospective scoring. It remains in the training history for game 30. Games 30–32 completed at 01:20:07, 01:53:24 and 02:10:06 UTC.

Of 308 original offers by our seat, 51 closed (16.56%). The calibrated historical model estimated 9.22%, while the calibrated expanding fit estimated 18.60%. Log loss declined from .47606 to .43574, Brier from .14094 to .13470 and ROC AUC rose from .647 to .650. For all seats, 110 of 971 offers closed. Log loss declined from .33479 to .31309. All three games were against the same opponents. This small check supports adaptation to their closure rate. Its value for choosing between prices is still uncertain.

The consolidated inputs retain all 28 original games unchanged and include four later games. Use `--limit 28` to reproduce the earlier evaluation or run these commands to score games 30–32.

```sh
python -m evaluations.r_tradecal evaluations/r_tradecal_32.jsonl --skip 29
python -m evaluations.r_tradefit evaluations/r_tradecal_32.jsonl evaluations/r_tradefit_32.json.gz --skip 29
```

### Does the refit win more games?

I froze the ranked-only fit through game 28 using 7,795 offers and 706 completed trades. I substituted its weights in the experimental price ranking without adding adaptive corrections during play. This exploratory ablation reused the first 128 matched boards of the original pricing pilot, with 32 per field. Frozen Sites won 51, the original pricing model won 49 and the ranked refit won 50. Against Sites, the refit gained 10 wins and lost 11, a change of −0.78 percentage points with a 95% paired bootstrap interval of −7.81 to +6.25 points and exact paired p = 1.00. Against the original model, it gained eight and lost seven.

The refit increased original offers from 126.59 to 130.69 and own-turn deals from 10.95 to 11.45 per game versus Sites. Net cards rose from 5.63 to 5.78. The extra trades did not establish a winning advantage. Keep the refit in research only.
