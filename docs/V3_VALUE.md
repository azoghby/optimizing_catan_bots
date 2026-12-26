# Auction V3 four-seat win estimates

**Keep Auction V2.2 unchanged.** The new model slightly reduced average log loss in 52 archived OpenHex games. Uncertainty spans meaningful gains and losses. Calibration worsened overall, and the model performed worse on the older local panel. It remains an offline diagnostic. This experiment measured forecast quality only.

## Reproduce

Use the patched local environment from OPENHEX.md. No network requests, credentials or ranked games are required.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m evaluations.v3_value_fit --archive
python -m unittest tests.test_v3_value tests.test_v22_value tests.test_r_valuelearn
```

The fit requires the local `.local/ladder/rvaluelearn.jsonl.gz` cache. Omit `--archive` to skip the historical live2 and live22 replay directories. The original filtered feature collector is in `evaluations.r_valuelearn`. The model constants live in `evaluations.v3_value.COEF`. The fit command checks that the computed snapshot matches those constants before reporting historical results.

- Reference revision `48bbcf8`. Cache SHA256 `0808c51f1b61eb9958a44fa8b5765ffd96f3004d76b4b532f1adbe6556200a2a`.
- Frozen `bots/models/v22_value.json` SHA256 `3bf95b933fc0922ab166a8414be62b33889cecaa95b7e335f402e12da2f2a24f`.
- Fit on 240 local boards from the previous training and validation splits plus 100 older public competition games. All arms, turns and observer views of one board share one fold and one unit of total weight. Fold number is the SHA256 of the group ID modulo five.
- Compare four nested calibration families at ridge penalties 16, 64 and 256. Select the highest minimum cross-validated log loss gain across local and competition groups. The seven-term adjustment at penalty 16 gained 0.01141 locally and 0.00881 on public games. Global scale alone gained 0.00514 and 0.00343 at the same penalty.
- Reserve the 56 older local test boards and 52 archived games from fitting. Two live2 games failed the four-seat, completed, standard-game, no-departure filter. Two valid live2 games omitted the empty collection map on a Monopoly that took nothing. Restore that empty map in memory. Check game IDs against the cache and exact board hashes against the local competition files and prior archive entries. These games have previously informed project research. Treat all results as retrospective and leave new confirmation boards untouched.

## What changed

The estimate begins with the V22 observer-relative logit for each seat. It adjusts the scale globally and by public leader score. Remaining terms cover road and army titles, capped hand size divided by four, log of one plus confirmed domestic deals, and net cards received divided by the square root of one plus deals. The shared coefficients preserve seat symmetry. A softmax normalizes the four scores. No bot names, seeds, future draws or opposing card identities enter the estimate. Only the observer contributes private card features. Unavailable trade history contributes zero. Use the V22 estimate outside the trained public leader range of four to eight.

The strongest warning is the positive coefficient on trade volume. The first equal exchange alone adds about 0.203 logits to both participants, even if the exchanged cards accomplish nothing. Stronger players may simply be better at finding trades. Directly optimizing this estimate could reward pointless exchanges. Before testing a policy, isolate pre-decision activity from any branch actions and validate trade effects with matched continuations. Earlier V22 scale-only search changes also failed to generalize. See R_VALUELEARN.md.

## Forecast results

Log loss uses natural logarithms. Brier sums squared errors over four seats. ECE uses ten equal-width bins and pooled seat probabilities. Lower is better. The last column gives V22 loss minus V3 loss with a paired 95% board bootstrap interval from 10,000 draws. The 52-game row combines the preceding two archives.

| Panel | Boards / positions | V22 / V3 loss | V22 / V3 Brier | V22 / V3 ECE | Loss gain and interval |
|---|---:|---:|---:|---:|---:|
| Old local | 56 / 767 | .99065 / 1.00400 | .54989 / .55431 | .02407 / .02357 | −.01335 [−.03802, .01401] |
| live2 | 32 / 1253 | .76637 / .75263 | .41189 / .40208 | .03865 / .04622 | .01373 [−.03499, .06826] |
| live22 | 20 / 880 | 1.14188 / 1.14263 | .61645 / .62261 | .04611 / .03246 | −.00075 [−.08075, .07988] |
| Combined archive | 52 / 2133 | .91079 / .90263 | .49057 / .48690 | .01152 / .01935 | .00816 [−.03513, .05442] |

The previous 0.859619 multiplier achieved .91873 loss and .49436 Brier on the combined archive. V3's loss gain over that model was .01609 [−.02161, .05398]. Its top-seat accuracy was 61.39% versus 62.05% for the V22 prior. These are historical predictions of the eventual winner. They do not measure a bot's win rate. Repeated opponent lineups may introduce more uncertainty than the game bootstrap captures.

| Combined archive calibration | V22 ECE | V3 ECE |
|---|---:|---:|
| Leader 4–5 | .03634 | .04792 |
| Leader 6–7 | .02661 | .02766 |
| Leader 8 | .04041 | .02748 |
| First in turn order | .03063 | .03528 |
| Second | .03975 | .05244 |
| Third | .02546 | .04884 |
| Fourth | .03249 | .03861 |

## Interface and checks

`probabilities(game, observer, winner=None, deadline=None)` returns a dictionary keyed by seat color. Supply a publicly announced winner for a one-hot terminal result. An expired monotonic deadline returns `None` so the caller can retain the incumbent action. The evaluator never asks the simulator to expose an opponent's hidden victory points.

`paired_changes(worlds, observer, deadline=None)` consumes matched worlds, each containing seat distributions for the same ordered alternatives. The first action is the incumbent. Each result gives mean probabilities, changes from incumbent, paired standard errors by seat and world count. A missing prediction, incomplete row, deadline or fewer than two matched worlds returns `None`. Standard errors describe sampling uncertainty across independent worlds. They exclude model error. Compare the observer's own change directly without subtracting rival gains again.

Nineteen tests passed, including hidden card reassignment, cyclic rotation, historical feature parity with runtime scoring on a synthetic trade, calibration, terminal outcomes, missing history and partial batches. On one synthetic position with 400 repeated setup records, 1,000 warm calls measured 69 / 73 microseconds median / p95 for V3 and 43 / 46 for V22. This microbenchmark excludes simulation and real negotiation histories.
