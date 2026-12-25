# Can the bot learn a better midgame position value?

**The more complex fit lost its validation advantage on both evaluation sets.** Recalibrating the existing V22 estimator improved probability calibration on the 100 competition boards. The new fit and the experimental search policy remain separate from the offline game and ranked client.

## Which information did the model see?

[The training program](../evaluations/r_valuelearn.py) estimates the winner among four seats immediately after the observer's turn, when the highest visible score is four through eight. The simulator’s one-round search evaluates a corresponding position. A finished game contributes its winner as a label. The model never sees a winner flag, total turns, future actions, a player's name, a seed, clock information or an opponent's hidden cards.

The ledger updates legal placements, production, the robber, bank, trades and awards in chronological order. Public resource and development hand sizes are preserved as counts. A rival's purchase or a theft between two other seats never supplies a card identity. The observer sees their own holdings and cards involved in their own thefts. The 100 archived competition replays are first filtered for each seat independently. An observer's row uses only the prefix ending with that seat's turn.

Two independent checks covered reconstruction. Every captured local turn end was compared to the archived hero inventory, public hand counts, development counts, road lengths, Knight counts and awards. Bank totals were checked where the archive included them. For all 2,199 selected positions across 200 v2stress games, the 82 V22 features also matched a fresh projection of the archived filtered state. The [tests](../tests/test_r_valuelearn.py) check privacy, seat permutation, unique folds, equal group weight and trace parity.

## Board splits

| Use | Distinct boards | Game histories | Positions |
| --- | ---: | ---: | ---: |
| Training | 184 | 248 | 2,738 |
| Validation | 56 | 72 | 753 |
| Local test | 56 | 72 | 767 |
| Competition transfer | 100 | 100 | 4,122 |

The local sample combines 200 v2stress games from 96230000 and the two arms of 96 valueaudit boards from 98530000. The older 64 valueaudit boards were selected using outcomes and are excluded. The first 120, next 40 and final 40 stress boards define the local folds. For paired boards the corresponding counts are 64, 16 and 16. Both arms of each seed stay together. Each board has total weight one, divided equally between arms and then across positions. A check of the tile and port payloads found 396 distinct boards. Competition games use four successive observer perspectives. They were excluded from fitting and selection. Many appeared in [earlier research](V2_VALUE.md), so they are a transfer check, not a new randomized tournament.

## Model selection

The points baseline fits a single multiplier on visible score. V20 uses public features and V22 adds the observer's private information. The calibrated baseline fits a single multiplier on V22's four logits by conditional likelihood. The richer candidates add a regularized correction to those calibrated logits. The 23 economic features cover production, resource balance, ports, award exposure, scoring readiness, hand counts and game phase. The optional two market features summarize completed player trades and net cards received. All features are centered across seats and scaled on training boards. Only the training fold sets those scales and the initial coefficients.

Validation chose multiclass log loss from ridge penalties 16, 64, 256, 1024 and 4096. The economic correction at 16 scored 0.99956 versus 1.00148 with the market terms, 1.01979 for V22 and 1.02734 for the calibrated baseline. After selection, the fits used training and validation together before scoring either holdout. The V22 multiplier was 0.8596187322308594. It softens the predicted probabilities while preserving their order.

| Local test | Log loss | Brier | Top seat correct | Calibration error | Slope |
| --- | ---: | ---: | ---: | ---: | ---: |
| Visible points | 1.26968 | .69788 | 38.36% | .02175 | 1.062 |
| Public V20 | 1.02125 | .56702 | 55.00% | .02531 | .927 |
| V22 | .99065 | .54989 | 55.48% | .02407 | .979 |
| Calibrated V22 | .99447 | .54886 | 55.48% | .02694 | 1.139 |
| Selected economics | 1.00355 | .55545 | 53.70% | .02935 | 1.046 |
| Economics and trades | 1.01778 | .56249 | 54.34% | .02663 | .996 |

| Competition transfer | Log loss | Brier | Top seat correct | Calibration error | Slope |
| --- | ---: | ---: | ---: | ---: | ---: |
| Visible points | 1.28408 | .69368 | 41.30% | .01871 | 1.055 |
| Public V20 | 1.09007 | .59783 | 53.18% | .01844 | .867 |
| V22 | 1.08697 | .59546 | 52.12% | .02018 | .863 |
| Calibrated V22 | 1.08207 | .59246 | 52.12% | .00964 | 1.003 |
| Selected economics | 1.09573 | .60171 | 51.24% | .01338 | .917 |
| Economics and trades | 1.07796 | .59290 | 52.25% | .01228 | .963 |

Lower log loss, Brier and calibration error are better. Brier sums squared probability errors over seats. Top-seat accuracy divides ties evenly. Calibration error averages the absolute gap between observed win frequency and predicted probability across ten equal-width bins, weighting all seats and boards equally. Slope is a one-parameter logit scaling diagnostic, ideally one. A low calibration error alone can hide weak discrimination, as with the points baseline.

In 10,000 paired board bootstrap draws, the selected model's reduction in log loss relative to V22 was −.01290 [−.06027, +.03701] locally and −.00876 [−.03935, +.02170] on competition games. Its improvement over visible points was +.26613 [+.15695, +.37923] locally and +.18835 [+.08818, +.28668] externally. The trade variant won on one external metric but had the worst local loss among the V22 variants. Switching to it after seeing the transfer outcomes would contaminate the test.

## Isolated search experiment

[The experimental candidate](../evaluations/goal_rvaluelearn.py) uses the simple calibrated V22 baseline only. It keeps [Rproof](R_PROOF.md), the existing simulator, four paired worlds and the one-round horizon. The original heuristic still scores each hypothetical world. The learned estimate uses the observer's own simulated holdings and public information. If any branch reaches a terminal, falls outside the calibrated score range or times out, the original search retains control.

If the heuristic search would change the ordinary move, a paired probability advantage for the ordinary move can veto the switch. Otherwise a positive but uncertain point advantage may be reinforced by the learned score. Both checks require a majority of worlds and a mean probability advantage exceeding two percentage points after subtracting one estimated standard error. For reinforcement, a blend of 75% point score and 25% probability on the simulator's 20-point outcome scale must independently pass the old selection rule. This is a heuristic filter with four samples, not a significance test.

On 1,514 eligible post-roll prompts from v2stress, 535 entered search and 420 had complete in-scope batches. A veto alone changed one final move. Adding the reinforcement check changed 12 intermediate selections and nine final moves after pricing. These prompts were reused to check how often the intervention would fire, without scoring its game outcomes. This motivated a separate, fixed 320-board screen.

## Reproduction

Use the [local research environment](AUCTION_V2.md), the filtered archives in `.local/ladder/v2stress` and `.local/ladder/valueaudit`, and the existing local competition archive. No ranked request is made.

```sh
python -m unittest tests.test_r_valuelearn tests.test_rproof
python -m evaluations.r_valuelearn --extract
python -m evaluations.r_valuelearn --final
```

The first training command extracts a local feature cache and reports validation. The second uses the saved cache and prints both holdouts and the fitted coefficients. The experimental candidate uses a fixed scalar, so neither an archive nor a training run is required for inference.

### Full-game screen

The fixed search policy had SHA-256 `0a8ab8859e644f74b2e3e37a70572a4e02d1410c0dd3df154fca52a06a49cfad`. Use the [Rproof screen procedure](R_PROOF.md#independent-multi-field-screen) with `rproof` and `rvaluelearn` for seeds 90940000 through 90940319. This gives 16 boards per seat and field. Up to the first difference, compare a shadow Rproof decision each time the cross-check changes the simulation selection. Independently replay every divergence, plus unchanged seeds whose offset is a multiple of 19. The 18 changed boards and 15 unchanged spot checks resulted in 33 full Rproof repeats. All unchanged comparisons matched.

| Opponents | Boards | Rproof wins | Cross-check wins | Changed boards |
| --- | ---: | ---: | ---: | ---: |
| Normal | 64 | 22 | 21 | 2 |
| Mixed | 64 | 26 | 26 | 2 |
| Transfer | 64 | 30 | 33 | 9 |
| Ladder | 64 | 32 | 33 | 2 |
| Resistant | 64 | 34 | 35 | 3 |
| Total | 320 | 144 | 148 | 18 |

The candidate gained five games and lost one, for a net 1.25 percentage points. The two-sided exact paired p-value is .219. Three gains came when an immediate development draw or road replaced an outbound proposal. Two more came when the model vetoed a switch to a road or city. At seed 90940161 turn 42, building a settlement instead of the original road preceded the loss. These changes describe the first disagreement in each game. They do not isolate the effect of that single action.

Of 879 searched prompts, 706 had complete in-scope learned estimates. The cross-check supported 22 alternative selections and vetoed two. Some intermediate changes did not affect the final action. No partial search or invalid action was observed in 393,355 reference game actions. The median per-game hero p95 was 48.13 ms and the highest observed hero action took 965.05 ms including shadow checks. The screen favors a larger independent trial, without establishing a promotion.

### Single-action follow-up

Replay each of the nine archived v2stress decisions where the final move changed. For each root, sample eight compatible hidden histories from the hero's filtered prefix, using seed 90950000 + 100 times the board offset + assignment index 0 through 7. Verify the root state and hero history, force just the selected action and restore Rproof for all subsequent decisions, including the current turn. Use the original rival assignment, with common dice, deck and theft streams across arms. Each actor receives its own filtered event history. The original game outcome does not determine which positions are included.

```sh
python -m evaluations.r_valuelearn --fork-worlds 8
```

| Board offset · prompt | Rproof action | Cross-check action | Rproof wins | Cross-check wins | Gained | Lost |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 3 · 258 | Offer brick for wood and sheep | Development card | 8 | 6 | 0 | 2 |
| 86 · 334 | Road | Settlement | 5 | 6 | 1 | 0 |
| 100 · 167 | Offer wood for brick and ore | Road | 5 | 3 | 2 | 4 |
| 104 · 124 | Offer wood for brick | Road | 4 | 4 | 0 | 0 |
| 116 · 357 | Development card | Road | 4 | 6 | 3 | 1 |
| 138 · 96 | Offer sheep for two wheat | Road | 3 | 3 | 0 | 0 |
| 160 · 223 | Road | Offer brick for sheep | 5 | 7 | 2 | 0 |
| 167 · 167 | Offer wood for brick and wheat | Road | 3 | 3 | 1 | 1 |
| 186 · 189 | Offer wood for wheat and ore | Road | 1 | 3 | 3 | 1 |
| **Total** | | | **38** | **41** | **12** | **9** |

All 144 reference continuations finished. Within the seven offer-versus-purchase decisions, offering won 31/56 worlds and buying immediately won 27/56. Thus a blanket preference for immediate purchases lacks support. The nine positions were selected for policy disagreement, so 72 pairs do not represent 72 independent decisions. Hidden-state assumptions and opponent responses can materially affect these results. The [separate action experiment](R_ACTIONLEARN.md) tests a broader decision rule with freshly generated outcomes.

### Confirmation decision

The subsequent R37 comparison reported in the [ranked research log](RANKED_V2_PROGRESS.md) favored Rproof, with 345 wins for the cross-check against 349 for Rproof on 1,024 matched pairs, two gains and six losses. Keep the calibrated estimator available for research. The intervention failed to confirm the initial screen.
