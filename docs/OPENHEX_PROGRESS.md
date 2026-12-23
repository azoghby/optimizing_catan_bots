# OpenHex research log

## Starting point · 2026-12-23 00:47 UTC

The local research branch starts at b90b0bc, 32 commits ahead of the GitHub branch at 667ee8e. Preserve that checkout and keep candidate policies outside browser builds. The reference engine is ae15139add42f618cdf32b612b25602cb6470735. The current ranked policy is bots.practice.Expert, including the experimental robber and road changes. Its nearest published comparator lacks the hosted bridge. Use the complete current Expert as the control, without assuming its previous tactical revisions improved win rate.

[CatanOfflineExpert](https://openhex.io/bots/d56fa91c3e5d4678) started with 0 wins in 3 four-player games, provisional rating 1387.0, standard error 205.0, unranked. No game or queue entry was active. See [previous game reviews](OPENHEX.md). Only the primary process may use the hosted client. No public release is part of this experiment.

## Research and hypotheses

- [Szita et al. on Catan MCTS](https://spronck.net/pubs/ACG12Szita.pdf) and [Cowling et al. on information sets](https://eprints.whiterose.ac.uk/id/eprint/75048/1/CowlingPowleyWhitehouse2012.pdf) motivate measuring the quality of the decisions that reach search. Share root actions across sampled public histories. Do not let a policy select an action based on the real identities of hidden cards.
- [Deep Catan](https://www.lamsade.dauphine.fr/~cazenave/papers/DeepCatan.pdf) uses expert iteration. Before imitating a policy, test a simpler predictor on whole unseen games and measure the actual decisions it changes.
- [Keizer et al. on negotiation](https://www.semdial.org/anthology/Z15-Keizer_semdial_0015.pdf) train against learned trading partners. Vary counterparties here and distinguish proposing a deal, receiving agreement, executing it and spending the proceeds.
- The archive includes 2,637 complete simulator histories, 162,785 indexed decisions including practice/fixtures, 2,048 paired labels and 352 later self-play samples. Counts describe overlapping sources. In 224 labeled positions with both a city and development purchase the average simulated win difference was about 0.1 percentage point. A blanket preference for cities has little support here.
- A conditional winner model uses the two starting settlements, starting resources, ports and number mix. The features exclude later rolls and decisions. Whole simulator seeds split into 2,126 training, 250 validation and 261 test games. The model predicted 33.0% of test winners versus 29.9% from total pips. Validation log loss was slightly worse than pips (1.386 vs 1.383). Port weights may reflect weak coastal sites in this corpus. Evaluate through play before considering adoption.

## Reproduction and gates

Use the environment in [OPENHEX.md](OPENHEX.md) and set OPENBLAS_NUM_THREADS=1. Keep local results under the ignored .local/ladder directory. The following commands resume completed rows by seat, field and seed. Always choose a fresh output directory or policy name after changing the policy.

```sh
python -m evaluations.goal_draft
python -m evaluations.goal_arena expert --workers 6
python -m evaluations.goal_arena opening draft tactics --games 128 --workers 3
python -m evaluations.goal_arena expert opening draft tactics --report
```

Screen seeds start at 310000. The target rotates seats each board. Blocks of four alternate between three Normal rivals and a table with varying negotiation rules. Board-seeded random streams may diverge as action counts change. Timed decisions can also vary. Reserve seeds 410000 onward for independent validation and 510000 onward for subsequent revisions. Report paired win differences, bootstrap intervals and individual mismatches. Use the strongest credible candidate on the hosted ladder only after checking local legal moves, latency, targeted positions and held-out results. Keep exploratory candidates isolated.

## 01:21 UTC · screening

The [public benchmark](OPENHEX_COMPETITION.md) found early expansion worth testing. The [Longest Road audit](LONGEST_ROAD_PATCH.md) found a scoring discrepancy. Use the corrected simulation for both arms in later runs. This leaves the existing offline installation unchanged.

On 128 initial OpenHex reference boards Expert won 29, opening 29, draft 27, tactics 32. These are exploratory timed runs on the original simulator. Expert won 67 of all 256 baseline games. The other three were only evaluated on the first 128. The maximum measured decision across the entire table was 1.719 seconds. Small results can depend on timed search.

The no-search native study used seeds 320000–320511 and shared dice indexed by roll. Across 512 seeds the control won 129, access 135, trade 129, opening 128, draft 123 and tactics 123. None separated reliably. Access settled by roll 24 on 348 boards versus 331 for control. Tactics changed the winner indicator on only 14 boards, losing 10 and gaining four. Restrict the next test to winning Monopoly sequences and separate pass-only road defense. Do not infer that early expansion wins more from these counts.

```sh
python -m evaluations.goal_native .local/ladder/native.jsonl access trade opening draft tactics --boards 512 --workers 5
sh evaluations/goal_engine.sh
export PYTHONPATH="$PWD/.local/ladder/engine/catanatron:$PYTHONPATH"
python -m evaluations.goal_arena expert access tactics mix --games 256 --workers 6 --seed 410000 --out .local/ladder/confirm --matched
```

The confirmation batch started on b936f41. Matched trials give each seed independent streams for dice, development cards and thefts, holding dice fixed across choices. The first full test suite on the patched runtime passed 447 tests including an exact check of all 4,454 public road positions.
