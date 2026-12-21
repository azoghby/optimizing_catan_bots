# V22 position evaluation

`bots.v22_value.probabilities(game, observer)` estimates all four seats’ chances of winning from the specified seat’s information. It is designed for nonterminal positions in ten-point games. Handle terminal results directly in search. The portable evaluator loads 82 shared coefficients from `bots/models/v22_value.json` and normalizes the four seat scores using softmax.

## Evidence and assumptions

The training set contains simulator traces from the existing v7, v15 and mixed archives. No browser saves were used. We replay each completed game and take one snapshot per round after a turn ends, starting at four public points for the leading player. The sampling turn depends on the seed and the observing seat rotates across rounds. Each seed has one fixed split using `evaluations.v18_corpus.split_for_seed`. Each game contributes equal total weight. The conditional logistic fit uses a fixed ridge penalty of 2.

Public inputs include visible scores, production and complementary resources, robber-blocked income, ports, reachable settlement sites, road and army competition, card counts, turn order and game phase. Only the observer’s row gets its own hidden points, Knight count and purchase readiness after possible bank exchanges. Opponent resource identities, development identities, deck order and future dice are excluded. The model does not explicitly forecast trades or a particular opponent’s style. A development purchase readiness feature measures affordability, not whether a card remains in the deck.

## Evaluation

The baseline is the frozen V20 public winner estimator. V22 also has access to the observing seat’s private information, so the comparison includes an information advantage over a purely public evaluator. Both estimators score the same snapshots. Lower log loss and multiclass Brier scores are better. The interval is the paired 95% bootstrap interval for V20 minus V22 log loss, sampling whole games 5,000 times.

| Split | Games | Positions | V20 log loss | V22 log loss | Log loss gain interval | V20 Brier | V22 Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| Training | 2,126 | 22,391 | 0.9710 | 0.9565 | 0.0110 to 0.0181 | 0.5331 | 0.5253 |
| Validation | 250 | 2,609 | 0.9117 | 0.9113 | −0.0099 to 0.0101 | 0.5037 | 0.5036 |
| Held-out archive | 261 | 2,726 | 1.0270 | 1.0115 | 0.0061 to 0.0253 | 0.5666 | 0.5586 |
| Fresh Normal | 48 | 533 | 1.1199 | 1.1158 | −0.0202 to 0.0283 | 0.6323 | 0.6281 |

The held-out archive improved on probabilistic metrics while top-choice accuracy was nearly unchanged (55.72% for V20 and 55.67% for V22). The fresh check used four offline Normal seats on seeds 72800000–72800047. Its interval spans zero. These results support experimental search evaluation. They do not show that selecting moves with this model wins more games. The archive contains older strategies and the model has little evidence for opening or within-turn states.

## Reproduction

Use the project virtual environment with the archived simulator traces in `.local/midgame-study/cache`. The primary training command replays the traces and replaces the model JSON. The optional `--reuse` switch skips extraction and requires the existing `.local/v22-value.gz` snapshot cache. The fresh validation command needs only the project and the trained weights.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD:$PWD/.upstream/catanatron"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python -m evaluations.v22_value
python -m evaluations.v22_value --fresh 48
python -m unittest tests.test_v22_value
```

## Specialist experiments

To test whether broader strategies improve the estimates, add games starting at seed 72900000 with the four specialist response styles rotating across Normal seats. The trainer splits the combined data by game seed and reports separate specialist validation and test results when those folds contain games. It keeps the extra games in memory and requires a separate model path so the baseline stays frozen.

```sh
python -m evaluations.v22_value --reuse --specialists 128 --output .local/v22/specialist.json
```

Each run starts at the same seed. Increasing the count extends the sample. Use a new independent evaluation set before promoting a model selected through repeated experiments.
