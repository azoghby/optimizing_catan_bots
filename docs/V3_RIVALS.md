# Anonymous trading challenge

Use `evaluations.v3_rivals.field_for(seed, seat)` as the optional `rival_policy` tuple for the four-player local OpenHex adapter. It inserts an empty hero slot at zero-based `seat`. Use the same seed and seat for both arms. For a balanced independent challenge, use a fresh, disjoint contiguous range starting on a multiple of 24, rotate seats with `seed % 4`, and schedule complete blocks of 24 boards. Each hero seat then faces all six permutations of three opponents once per block. Seed influences lineup order only. Freeze the challenger before checking results. No existing arena field or ranked client changes.

## Why this mix

Current screening includes Normal, Mixed, a resistant field of three selective bidders, and a novel field with V2.2, Selective and Dealer. The challenge retains frozen Auction V2.2 as a strong reference alongside two new trade policies. Both inherit Rival's Normal board play and evaluate offers from their own hand, public victory points and the standard seat view. Their proposals use Rival's joint hand feasibility estimates. Neither uses player identities, private opponent cards or stored match outcomes.

- **Busy** may send eight distinct original offers per turn. It prefers parity in a near tie, adding 0.20 to Rival's existing parity preference, but can demand or pay a premium. Its reply threshold is 0.055 in Rival's build-value units.
- **Guarded** may send one original and seeks only one card. Its reply threshold is 0.28. Both add 0.15 per opposing visible point above six and 0.15 for each net card surrendered on an acceptance.
- When refusing a one-card bid for two, either can counter for parity with one requested card. Busy can also replace the requested card in a one-for-one with a different card held in duplicate. Both keep the proposer's original payment, require gain exceeding the reply threshold by 0.08 and skip repeated quotes. This prevents demanding an unadvertised second card. Confirmation still depends on the original proposer.

## Evidence and limitations

The public cache at `.local/v3/elite` includes 40 completed four-player games without departures, giving 160 seat-games. All seats count, including opponents of the sampled leaders. Median original offers per own roll were 1.52, with 25th and 75th percentiles of 0.93 and 4.86. The 90th percentile was 31. Busy deliberately caps bids below that extreme because local responses are serialized. The median explicit rejection fraction was 88.4%, with quartiles of 78.4% and 97.4%. Silence was excluded.

Count only the first explicit reply per original proposal and supplier, and only terminal counters with known outcomes. Among one-for-one counters preserving the proposer's advertised one-card payment, 25 of 190 closed (13.2%). Other counters closed 133 of 3,400 times (3.9%). Selection, initial price, correlated seats and timing differ. These pooled figures motivate the quote shape without establishing a causal benefit.

## Filtered decision check

Use cached stress boards 96230000–96230039. For each board from turn 10 onward, take up to five initial and five repeat original-bid prompts selected by the archived Sites policy, plus five incoming offers. Each new rival receives identical filtered events and state through the local adapter. No changed action is carried into a later state.

| Frozen prompts per role | Busy | Guarded |
|---|---:|---:|
| Originals sent on 200 first bid opportunities | 199 | 152 |
| Originals sent on 200 repeat opportunities | 200 | 0 |
| Rejections on 200 incoming prompts | 178 | 188 |
| Acceptances | 15 | 8 |
| Counters | 7 | 4 |

All eleven counters kept the original payment. These are conditional decision counts. They cannot establish actual offer volume, closure rate, win rate or latency in a new game. The policies are style approximations. Only a future evaluation with untouched boards can serve as held-out evidence. Keep experiments separate from the screening panels.

Run the synthetic tests and the read-only cached checks in the pinned Catanatron environment.

```sh
export PYTHONPATH="$PWD/.local/ladder/engine/catanatron:$PWD"
.venv/bin/python -m unittest tests.test_v3_rivals
.venv/bin/python -m evaluations.v3_rivals
```
