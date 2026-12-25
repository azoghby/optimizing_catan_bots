# Matched return-pick outcomes

The historical [whole-game samples](../evaluations/r_learn.py) contain one chosen opening per seat. They do not say whether another legal site would have worked better. [The pair generator](../evaluations/r_draft_pairs.py) changes one second settlement and records the resulting change in the hero's win indicator. It runs locally against the reference rules with frozen Sites and no live account.

## Intervention and controls

* Recover the archived hero's first and second placements and the exact event prefix from each [stress trace](V2_STRESS.md). Verify the original job, seat, field, call count, move totals, redaction and timing totals using the existing reader.
* Re-run the assigned game from the beginning with the original board seed, rivals and matched streams. The hero must choose the original first and second sites. Immediately before the second settlement, check all prior action records, buildings and roads against the archived prefix.
* Remove only the preferred second site from the legal menu. Re-evaluate the remaining sites using Sites and execute the new top choice. Keep both sets of features from the same board before any return settlement is placed. Allow the returning road, later seats, trades and all future moves to change.
* Read the baseline win label from the archive. As a parity check, run fresh controls for the first five jobs, one per opponent field. Require identical hero, winner, turns, total actions and hero action counts. The simulator matches dice, draws and thefts by random stream. The same draw may go to a different player when move order changes.

## Dataset

Each JSON line represents one board. The identifier is the decimal string of the board seed. The output also records seat, field, hero, archive revision, legal menu size, common first node, factual node `a`, alternative node `b` and the selector version. The numeric feature dictionaries `x_a` and `x_b` use exactly the same 19 map features as the whole-game learner. The labels `winner_a` and `winner_b` are binary hero outcomes. The signed target is `delta = winner_b - winner_a`. Its range is −1, 0, +1. The two turn counts, parity flag and decision timing are audit metadata. Never train on these fields, node numbers, seed, game identity or any later pick.

| Split | Seeds | Boards | Each field × seat |
| --- | --- | ---: | ---: |
| Train | 96230000–96230119 | 120 | 6 |
| Validation | 96230120–96230159 | 40 | 2 |
| Test | 96230160–96230199 | 40 | 2 |

The schedule preserves complete blocks of 20 across Normal, Mixed, Transfer, Dealer and Auction fields. Each board belongs to a single split. Keep reversed pairs, repeated continuations or related decisions in that same split. The stress suite was previously used for unrelated development diagnostics. Treat this final fold as a check on the present fitting loop only. A promotion requires fresh boards.

## Independent review of the learning inputs

All 19 inputs are observable from the static map and the hero's first and proposed second settlements. The first city potential, road inputs, resource diversity, ports, shared tiles and initial card indicators do not require future picks. The features cannot distinguish routes that will be contested, available expansion sites, exact rival strengths or likelihood of a trade. They cannot represent every reason Sites prefers one return over another.

The R25–33 frozen control archives contain 7,424 distinct numeric board seeds, none overlapping this sample. Transfer appears only in R27 and Resistant only in R32. R33 provides a later Normal and Mixed sample. Evaluation should keep all seats of each board together and report performance across these fields. A winner model trained on all seats should account for nuisance differences in hero policy, player position and field. Other seats' completed openings may be useful as training comparisons, but must never be inputs to the live return score. Total pips are exactly the sum of the five resource amounts. Coefficient interpretations require care and regularization.

A single continuation is a noisy label. A zero can mean two wins or two losses. Retain both for effect estimation. Excluding these cases changes the population under study. Score a frozen recommendation by its actual paired win gain, including zero impact when keeping the original choice. This dataset evaluates only Sites' runner-up and cannot identify the value of arbitrary untested sites.

### Reconstruction checks

All 7,424 saved drafts matched the control archives on seed, seat, field, source revision and winner. Every seat had 19 finite features and its resource pips summed to the recorded total. The 5,888 training rows reproduced the frozen model's training digest. The remaining 1,536 were R33 evaluation boards.

I replayed four full games from each R25–33 revision, taking offsets 0, 1, 6 and 7 from each block's lowest seed. This covered all four seats and all four opponent fields. In **36 of 36 games**, the reconstructed row and the features captured during full play matched the saved draft. Winners, turn counts, action totals by type, hero move counts, market summaries and search counters also matched the historical controls. These checks support reconstruction under the current frozen code. The original archives lack placement traces, so they cannot establish exact historical vertex identity for every board.

## Reproduction

Use the [research runtime](AUCTION_V2.md) and the original archived controls. This one-worker command appends to a validated contiguous ledger and resumes at the first unrecorded seed.

```sh
python -m unittest tests.test_r_draft_pairs
python -m evaluations.r_draft_pairs --stop 200
```

Default local output is `.local/ladder/relite-audit/draft-pairs.jsonl`. Raw traces remain local.

## Completed run

All 200 alternatives finished. In the first five control replays, the original hero, winner, number of turns, number of actions and complete hero move counts matched all five archives. Every alternate reached the intended legal return with the same action prefix, settlements and roads.

As a diagnostic I asked whether generation 1 would prefer the runner-up on its unadjusted map score, keeping the baseline on ties. On 120 training boards that rule changed 26 picks and moved from 44 to 42 wins, with five gains and seven losses. On the 40 validation boards it changed 12 picks and moved from 18 to 13 wins, with one gain and six losses. The latter exact p-value was .125. No final fold was used for this diagnostic. [Generation 2](R_LEARNING.md) uses a separate predeclared threshold and learning rule. The raw preference test and the bounded full-menu intervention answer different questions.

```sh
python -m evaluations.r_draft_pairs --summary train
python -m evaluations.r_draft_pairs --summary validation
```

## Ranked map transfer

[The ranked generator](../evaluations/r_ranked_pairs.py) uses completed four-player ranked games only as sources of starting maps, rules, turn order and earlier public placements. It excludes games with departures and nonrandom dice. On a seat indexed from zero, it takes exactly `7 - seat` settlement and road pairs in snake order. The extraction stops at the road immediately preceding the hero's second settlement. Setup cards are recomputed by the reference engine from actual placements. It rejects a populated starting board. The original return, return road, later placements, hidden cards, dice, trading history, player ratings and outcome never enter the simulation. Player identity is used only to locate the seat. No simulation assumes that the local rivals made the recorded moves.

The local engine replays that legal prefix in both arms. The current Auction V2.1 policy recomputes its preferred legal return from scratch. The alternate excludes that site and asks the same policy for the next best legal action. The subsequent road, any later placements and all other decisions remain free. Both arms use the same seed for the continuation and the same local opponent field. No external client is involved.

The first cohort ends at 2026-12-24 23:38:05 UTC, after 24 ranked games. Game nine had a departure. The remaining 23 maps split chronologically into 15 training, four validation and four reserved test maps. Each complete cycle runs one matched continuation with each of Normal, Mixed, Transfer and Resistant. The default schedules two cycles. Different seeds from one game are repeated observations of the same map. The export collapses them to one observation per board and refuses unbalanced repetitions. It checks for duplicate boards, including reordered tile and port lists.

```sh
python -m unittest tests.test_r_ranked_pairs
python -m evaluations.r_ranked_pairs
python -m evaluations.r_ranked_pairs --export train > .local/ladder/relite-audit/ranked-train.jsonl
python -m evaluations.r_ranked_pairs --export validation > .local/ladder/relite-audit/ranked-validation.jsonl
```

Each grouped record has the two maps of features, the board ID and fold, the number of continuations, each arm's win rate and a signed continuous `mean_delta`. Use the board as the unit of training and resampling. Do not feed the repeated binary rows to a trainer designed for one outcome per board. The local policy's first site and road are fixed to the recorded choices. Estimates describe the value of changing only the second placement under substitute opponents.

For subsequent campaigns, set new chronological `--train`, `--validation` and `--through` UTC cutoffs, a disjoint `--start` seed range, and a fresh `--output` ledger. Use the same arguments for exports. An old validation or test map may become training data in a later generation only after it has been retired as an evaluation board. Preserve the held-out cohort until the model, switching criterion and evaluation procedure are frozen.

### Results on ranked openings

All 184 matched comparisons in the initial cohort finished. I evaluated the [frozen generation 2 output](R_LEARNING.md) against the original second choice, switching only above the predeclared predicted win gain of 2.5 percentage points. Generation 2 had selected the original prior.

| Group | Maps | Continuations per policy | Auction V2.1 wins | Always second wins | Frozen model wins | Maps switched |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Training | 15 | 120 | 44 | 42 | 47 | 4 |
| Validation | 4 | 32 | 16 | 12 | 16 | 0 |
| Original test | 4 | 32 | 10 | 16 | 9 | 1 |
| Later ranked games | 7 | 56 | 23 | 19 | 23 | 0 |

I opened the two test cohorts only after finishing the matched comparisons and freezing the model and 2.5-point switch threshold. No weights or thresholds were changed. The three extra training wins came from just four changed maps. The model switched on only one of 11 held-out maps. In [game 23](https://openhex.io/games/97eeb4e0ea1b41f2), switching from node 11 to 8 gained two wins and lost three over eight continuations. The other ten unseen decisions stayed unchanged.

**Keep Auction V2.1.** Across the 88 held-out continuations its first choice won 33, the runner-up won 35 and the model won 32. Always switching helped on four maps, hurt on five and tied on two. The eight continuations on each map share one opening. The evidence is too sparse to infer that the alternate usually wins more often. All 240 comparisons used 30 distinct ranked maps across the four groups. These outcomes came from 480 local games with substitute opponents.

```sh
python -m evaluations.r_ranked_pairs --export train --model .local/ladder/learning/opening_2.json
python -m evaluations.r_ranked_pairs --export validation --model .local/ladder/learning/opening_2.json
python -m evaluations.r_ranked_pairs --export test --model .local/ladder/learning/opening_2.json
```

An additional period can be reserved without changing the first campaign's groups. Keep the same archive, start seed and cycle count. Set `--after` to the previous cohort's exact completion cutoff and `--through` to the new one. The generator checks duplicate boards against the entire archive through that date, keeps the chronological index in the seed assignment, and emits only the newer evaluation boards. This example covers games 25–32, excluding a departure in game 26.

```sh
python -m evaluations.r_ranked_pairs \
  --after 2026-12-24T23:38:05.625593+00:00 \
  --through 2026-12-25T02:10:06.554902+00:00 \
  --output .local/ladder/relite-audit/ranked-later.jsonl
python -m evaluations.r_ranked_pairs \
  --after 2026-12-24T23:38:05.625593+00:00 \
  --through 2026-12-25T02:10:06.554902+00:00 \
  --output .local/ladder/relite-audit/ranked-later.jsonl \
  --export test --model .local/ladder/learning/opening_2.json
```
