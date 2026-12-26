# Confidence-dependent correction for public V3

**Retain the original public V3 for research.** The correction did not meet the predeclared improvement criterion. On 256 distinct control boards and 1,008 positions, average board log loss was 1.034824 for V3, 1.044295 for the correction and 1.056949 for scaled V22. The correction gained −.00947 [−.02532, .00732] against V3 and +.01265 [−.00678, .03293] against scaled V22. Both intervals cross zero. The original public V3 had lower loss than the correction at every phase.

## What transferred

At the first crossing of six, V3's mean favorite probability was 54.57% against a 53.52% hit rate. The adjustment reduced it to 48.77%. The model's roughly nine-point excess on the development panel did not carry over. At seven, V3 assigned an average 43.34% to 203 seats in the 30–60% band and 42.86% won. On panel1 the corresponding rates were 43.24% and 30.95%. A general correction learned from such a small panel can turn a temporary gap into systematic underconfidence.

At seven the correction brought average favorite probability within half a percentage point of observed accuracy at both checkpoints. It also reduced ten-bin seat calibration error versus V3 in all four views. This did not translate into lower log loss. The most likely seat was unchanged by construction. The first seat still received too much probability on average and the third too little. Seat biases below are descriptive. They provide no support for introducing fixed seat bonuses.

| Threshold (boards) | Model | Loss | Brier | ECE | Favorite predicted / won (%) | Forecast minus outcome by seat 1–4 (pp) |
|---|---|---:|---:|---:|---:|---|
| cross 6 (256) | v3 | 1.06022 | 0.58087 | 0.03060 | 54.57 / 53.52 | 2.99, -0.80, -2.41, 0.23 |
| cross 6 (256) | scaled | 1.08221 | 0.59399 | 0.03649 | 54.39 / 52.34 | 2.72, -0.92, -2.32, 0.52 |
| cross 6 (256) | corrected | 1.06823 | 0.58250 | 0.02908 | 48.77 / 53.52 | 3.01, -0.40, -2.73, 0.13 |
| end 6 (255) | v3 | 1.07136 | 0.58784 | 0.03340 | 54.92 / 54.90 | 2.50, -0.48, -2.00, -0.02 |
| end 6 (255) | scaled | 1.09173 | 0.60045 | 0.02511 | 54.41 / 52.55 | 2.29, -0.58, -1.99, 0.28 |
| end 6 (255) | corrected | 1.08052 | 0.58976 | 0.02589 | 49.20 / 54.90 | 2.48, -0.21, -2.24, -0.03 |
| cross 7 (251) | v3 | 1.00156 | 0.55889 | 0.02802 | 60.51 / 55.78 | 3.44, -0.89, -2.05, -0.51 |
| cross 7 (251) | scaled | 1.03081 | 0.57787 | 0.03782 | 60.36 / 54.58 | 3.28, -1.07, -2.00, -0.22 |
| cross 7 (251) | corrected | 1.01005 | 0.55829 | 0.02518 | 55.42 / 55.78 | 3.24, -0.50, -2.52, -0.21 |
| end 7 (246) | v3 | 1.02848 | 0.57747 | 0.03922 | 59.59 / 54.88 | 3.26, -1.31, -1.72, -0.22 |
| end 7 (246) | scaled | 1.04954 | 0.59223 | 0.03318 | 59.06 / 53.25 | 3.10, -1.40, -1.77, 0.07 |
| end 7 (246) | corrected | 1.03732 | 0.57706 | 0.02229 | 54.49 / 54.88 | 3.00, -0.92, -2.18, 0.10 |

The scaled column refers to V22 with its previous frozen multiplier. Seat bias averages forecast probability minus the winner indicator for each position in turn order, including all four seats. Missing observations represent games ending without that nonterminal checkpoint. Counts overlap across phases, so the primary estimate uses one observation per board after averaging its available losses.

| Threshold (boards) | Loss reduction vs V3 [95% interval] | Loss reduction vs scaled V22 [95% interval] |
|---|---:|---:|
| cross 6 (256) | -0.008005 [-0.02714, 0.01226] | 0.013986 [-0.00852, 0.03745] |
| end 6 (255) | -0.009158 [-0.02749, 0.01055] | 0.011214 [-0.0109, 0.03322] |
| cross 7 (251) | -0.008491 [-0.02525, 0.00892] | 0.020754 [-0.00142, 0.04327] |
| end 7 (246) | -0.008834 [-0.02578, 0.00873] | 0.012223 [-0.0091, 0.03471] |

No coefficient or selection changes were made after this single transfer test. The frozen correction remains reproducible in [the evaluator](../evaluations/v3_recalibrate.py), SHA256 `a45c96ddf86c1379145e7b7bf07468afd62971bf5b21833caba3855310ae7eef`. The archive has been used for other bot comparisons. It is a disjoint transfer sample for this fit, not an untouched tournament.

## Protocol fixed before evaluating trade256

Fit only on the 128 panel1 Auction V2.2 controls. The prior [phase diagnostic](V3_PHASE_EVAL.md) suggested that V3 was too confident about modest favorites, whereas predictions above 60% were closer to observed frequencies. Reuse its spectator-only extractor, untouched V3 logits, and first nonterminal visible crossings and turn ends at six and seven. No identities, seat-specific intercepts, winner-derived filtering or private observer columns. Each board contributes one unit of weight split evenly among its observed snapshots. Repeated threshold snapshots stay on the same board. Use every board, with no hyperparameter search.

For each position, let p denote V3's four probabilities, and let c be the largest. Multiply all log probabilities by 1 + b0 + b1 × clip((c − 0.60)/0.30, −1, 1), then renormalize. Fit by minimizing summed board-weighted log loss plus 8 × (b0² + b1²). Require a positive scale across the range. This preserves the ordering of the four seats. Freeze both constants before opening trade256. No test-time refitting.

Test once on the 256 completed trade256 controls. Use the same spectator convention and check disjoint board layouts against panel1 and the previous calibration corpus. The primary metric is the mean across boards of within-board average multiclass log loss. Report paired differences versus V3 and scaled V22 with 10,000 board-bootstrap draws. Call this a clear forecast improvement only if both paired intervals favor the correction. Also report phase-specific loss, Brier, ten-bin pooled ECE, top confidence versus hit rate, and mean probability minus win frequency by seat in turn order. Secondary views are diagnostic. This experiment neither tests action selection nor establishes stronger play.

## Reproduce

Use the patched local environment, archived R-value cache, public archive, completed panel1/v3trade and trade256 folders. The first command fits the development coefficients from scratch without accessing trade256. The second loads the constants from the source file and reports the transfer scores without running the optimizer. Both replay recorded prefixes on one worker. Neither plays new games.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m evaluations.v3_recalibrate
python -m evaluations.v3_recalibrate --test
python -m unittest tests.test_v3_recalibrate tests.test_v3_phase_eval
```

The panel1-only fit froze b0 = −0.2273687967491881 and b1 = 0.2419514576167214 before transfer evaluation. The resulting scale equals 0.531 for a 30% favorite, 0.773 for a 60% favorite, and 1.015 at or above 90%. The archived control revision for training is `6f09e2fc`. The transfer manifest specifies `32f0c359`, seeds 131006000 through 131006255.
