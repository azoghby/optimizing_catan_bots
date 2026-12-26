# Independent compact results and transfer review

**The six completed screens reproduce.** I checked the 3,072 underlying runs against [the compact records](../evaluations/deal_data/v3_screens.json), reading each shared control once. All 18 comparisons agreed on winner vectors, gain and loss directions, exact two-sided tests, flip seeds, offer and move totals, action digest aggregates, timing percentiles and monitor sums. The revised exporter also reproduced all six compact objects exactly from the pair files. I used no gameplay or unfinished labels.

| Screen | Distinct seeds | Arms | Runs | Control | Control wins | Challenger wins in manifest order |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| adapt64 | 64 | 2 | 128 | V2.2 | 19 | 21 |
| retry64 | 64 | 2 | 128 | V2.2 | 25 | 26 |
| learning128 | 128 | 2 | 256 | V3adaptpop | 54 | 56 |
| panel1 | 128 | 8 | 1,024 | V2.2 | 49 | 51, 53, 51, 47, 53, 48, 60 |
| panel2 | 128 | 8 | 1,024 | V2.2 | 47 | 45, 46, 44, 43, 50, 48, 49 |
| trade256 | 256 | 2 | 512 | V2.2 | 107 | 105 |

There are 768 disjoint seed assignments. The four more recent screens had 640 unique recorded board hashes shared across arms within each seed. The first two screens lack board hashes. Their seed pairing is verifiable, while actual geometry equality cannot be established from those files. The compact artifact supports recomputing paired results without original logs. Its summaries and action hashes alone cannot independently establish legal play, source identity, monitor correctness or immutable pairing. Retain local audit records.

Use `source.policies` for direction because JSON object keys may be sorted alphabetically. V3trade's selected panel1 result was +15/−4 (unadjusted p=.01921) and its subsequent trade256 result was +9/−11 (p=.82380). The original result came from a seven-way screen. Pooling it into the later assessment introduces selection bias. Learning128 used a different control.

## Transfer

The [transfer challenge](../evaluations/v3_transfer.py) scores a fixed earlier model and an expanding-window model using only prior blocks. Within each 32-board block, changing all earlier outcomes inside that block left the current block's choices unchanged in a synthetic intervention. The next block could change. The model sees four features derived from the observer-filtered prompt. The future-derived labels determine later fits and scores. Calling `fit` on all later rows to check their saved digest does not feed that model into the choices. The ability to identify exposure still depends on reproducing both policies’ first disagreement.

The completed ordered8 training data passed the verifier. All 32 combinations of its four known feature categories have estimated paired changes between +.04193 and +.06230. Every one exceeds +.025. Thus the frozen policy duplicates the unconditional veto in this feature domain. Agreement is expected and supplies no separate evidence for useful personalization.

`opportunity_delta_pp` treats unexposed boards as zero and scales by the entire challenge count. The reported interval pertains to exposed boards only. Adaptive predictions share training data, so resampling fixed predictions does not measure variability of refitting. The verifier checks pinned runtime and source identities, expected counts and the local refit. To authenticate an externally copied dataset, pin the examples digest independently or regenerate from verified roots and paired world files. A replacement of both examples and fitted snapshot can otherwise remain self-consistent.

## Reproduce

```sh
.venv/bin/python -B -m evaluations.v3_results evaluations/deal_data/v3_screens.json
.venv/bin/python -B -m unittest tests.test_v3_results_review tests.test_v3_transfer
```

Seven tests passed with the reference environment. The standalone review suite ran four compact tests and skipped the transfer test when OpenHex was unavailable.
