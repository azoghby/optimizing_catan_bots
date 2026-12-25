# Offer now or spend immediately?

This local experiment tests whether the first trade offer in a turn creates more wins than an immediate purchase. A few disagreements in [the value study](R_VALUELEARN.md) suggested a trade could delay spending. A comparison of games in which the bot happened to spend or offer would conflate its choice with what it could afford. Here the reference simulator plays both actions from the same decision, with the same hands and random streams.

## Study design

The 200 four-player v2stress archives use board seeds 96230000 through 96230199. Keep the first eligible decision per board. Reserve offsets 0–119 for fitting, 120–159 for regularization selection and 160–199 for final evaluation. Every hidden assignment, action and outcome of a given board stays on the same side of these boundaries. These archives have been used in earlier research. The new action outcomes are held out within this study only.

Use the first eligible Rproof offer at the original Sites price. The bot must have rolled, hold four through eight actual points, have no earlier active proposal this turn, and be able to buy a project immediately. The highest of its own points and visible rival scores must be at least five. Exclude offers that the existing finish search recognizes as funding an immediate win. The alternate action is the first available project in order of city, settlement, development card, road. Within each class, use the current midgame policy's representative.

[The collector](../evaluations/r_actionlearn.py) checks that the reference adapter reproduces the archived price. It reconstructs each hand assignment from the hero's filtered prefix with [the reconstruction tool](R_CONVERT_AUDIT.md). Unknown thefts and development cards are sampled under compatibility assumptions. Their posterior probabilities are approximate. Before the first action, the simulator must reproduce the original hero state and filtered history. Rival policies receive their own filtered prefixes. The original game outcome never trains the model.

Each paired seed is 91000000 + 100 times the board offset + the assignment index. The two actions share compatible hands, dice, deck and theft streams. The hero follows Rproof for the rest of that turn and Normal thereafter. Rivals play Normal on even assignments and Mixed on odd assignments. This inexpensive continuation estimates a local effect against two fields. It cannot measure how Rproof would play a whole game against strong ranked opponents. The first balanced collection uses two assignments per board. A second balanced block can be added before scoring if compute permits. Incomplete blocks are excluded before evaluation.

## Decision rule and controls

[The policy](../evaluations/goal_ractionlearn.py) uses V22 log odds as a shared baseline and 15 public or own-hand features to estimate how the action changes win probability. These cover score pressure, own cards, terms, aggregate market supply, project readiness after a trade, the purchase category, road distance and ports. It never reads the sampled rival hands. A symmetric logistic model fits the two arms with opposite signs on the action term and interactions. Each board receives equal weight. Constant inputs receive no fitted interaction. Validation minimizes squared error on the difference in observed win frequency between the paired arms, choosing ridge strength from 8, 32, 128, 512 or 2048. Refit once on training and validation boards.

Switch only when the estimated win probability of spending exceeds the offer by at least two percentage points. Compare the adaptive policy with always offering, always spending and a calibrated model with one global action coefficient. The primary measure is held-out paired win change relative to always offering, with a 95% percentile interval from 10,000 whole-board bootstrap samples. Secondary diagnostics include contrast error relative to predicting zero difference, Brier score, log loss and ten-bin expected calibration error over both arms. Positive results would justify a separate full-game trial. No model is enabled by default, registered for ranked play or added to the offline product.

## Collection allocation

The first balanced block covered 176 eligible decisions on 200 boards. Before scoring, freeze the training and validation counts at two paired assignments per decision. Spend the remaining budget on three additional balanced blocks for the final 38 decisions. Exclude the two additional pilot assignments collected on the first four eligible training decisions. The larger test count reduces uncertainty about each test decision without giving it more influence in the fit.

| Partition | Decisions | Road | Development | Settlement | City |
| --- | ---: | ---: | ---: | ---: | ---: |
| Train | 106 | 77 | 22 | 4 | 3 |
| Validation | 32 | 19 | 8 | 4 | 1 |
| Test | 38 | 29 | 9 | 0 | 0 |

This test only addresses roads and development purchases. City and settlement contrasts need additional independent examples. The held-out root colors were ten red, ten blue, nine orange and nine white.

## Reproduction

Use the [local research environment](AUCTION_V2.md) and the original v2stress archive. Keep BLAS threads at one. The collector appends complete pairs to a local file, skipping completed pairs on resume. Its per-board markers distinguish ineligible roots from missing data. Run one writer at a time. A stored model is created only when explicitly requested with a fresh filename.

```sh
export OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
python -m unittest tests.test_r_actionlearn
python -m evaluations.r_actionlearn --run --worlds 2
python -m evaluations.r_actionlearn --run --start 160 --worlds 8
python -m evaluations.r_actionlearn --worlds 2 --test-worlds 8 --final --output .local/ladder/ractionlearn-v1.json
python -m evaluations.r_actionlearn --worlds 2 --test-worlds 8 --audit .local/ladder/ractionlearn-v1.json
```

The fit exports a SHA-256 digest of the training pairs in sorted order, including validation pairs for the final refit. Held-out outcomes and unselected pilot assignments have no effect on this digest. The audit applies the explicit model through the filtered reference adapter at each eligible decision and checks both features and returned action against the recorded choices. It measures feature cost separately from the full decision and a standalone model score.

## Result

**Keep Rproof unchanged.** The fit learned a spending preference in the training data that did not hold up. With two worlds per decision, spending won 70/212 versus 57/212 for offering in training. Validation reversed this to 18/64 versus 20/64. The strongest shrinkage, 2048, minimized validation contrast error at .06980. After the refit, the model estimated 32.35% for spending and 28.46% for offering on held-out decisions. The observed advantage went the other direction.

| Held-out strategy | Switches out of 38 | Wins out of 304 | Win rate |
| --- | ---: | ---: | ---: |
| Rproof offer | 0 | 83 | 27.30% |
| Immediate purchase | 38 | 79 | 25.99% |
| Global treatment model | 33 | 79 | 25.99% |
| Adaptive treatment model | 32 | 79 | 25.99% |

The adaptive rule gained 27 and lost 31 compared with offering, a net −1.32 percentage points with a board-bootstrap interval of [−7.24, +4.28]. Against Normal the model won 37 versus 40, and against Mixed it won 42 versus 43. On road alternatives the model won 43 versus 47. Development alternatives split 36 wins apiece. All 58 outcomes that changed between the offer and purchase arms occurred on positions where the adaptive model selected spending.

| Model | Contrast MSE | Brier | Log loss | Ten-bin calibration error |
| --- | ---: | ---: | ---: | ---: |
| Predict zero contrast | .03207 | — | — | — |
| Global treatment | .03508 | .15747 | .47980 | .06074 |
| Adaptive treatment | .03506 | .15746 | .47979 | .06074 |

The learned interaction gains were negligible. Predicting the same win probability for both actions produced a smaller contrast error than either fitted estimate. With only 38 independent decisions and a narrow range of available purchases, the interval still permits meaningful gains or losses. Future work should collect more distinct contested decisions and vary the continuation policy. In particular, an offer that is rejected and immediately followed by the same purchase can leave the policy nearly unchanged. Measure whether a proposal actually altered the next purchase before interpreting a failure to improve as a strategic conclusion.

The fit used 276 paired outcomes across 138 boards, with training digest `864e976bbaeeccb6e9b789e3d86b057778659ba26ba0d318688c49bf9bdbfb43`. The final comparison used a fixed holdout of 304 pairs across 38 boards. The 580 included pairs represent 1,160 completed local reference continuations. No hidden assignment changed the recorded features or alternative action. All 176 distinct boards passed filtered adapter replay and action parity. Of these, 150 would switch under the refitted model. Median and p95 feature costs were 0.50 and 3.74 ms, with a 43.96 ms maximum. Scoring alone took 0.0066 and 0.0092 ms. The complete actor took 114 and 207 ms, with a 359 ms maximum. These timings describe a shared local machine.
