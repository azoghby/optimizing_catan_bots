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

## Reproduction

Use the [research runtime](AUCTION_V2.md) and the original archived controls. This one-worker command appends to a validated contiguous ledger and resumes at the first unrecorded seed.

```sh
python -m unittest tests.test_r_draft_pairs
python -m evaluations.r_draft_pairs --stop 200
```

Default local output is `.local/ladder/relite-audit/draft-pairs.jsonl`. Raw traces remain local.
