# Independent review of the V3 arena

## Decision

The default four-field design supports a **single frozen confirmation** under the [prespecified gates](AUCTION_V3_PROGRESS.md). Treat screens as exploratory. Use the same cache setting, engine, opponent assignment and machine conditions for both arms. Keep the canonical uncached environment as the reference for promotion unless equivalent behavior and comparable deadline margins have already been demonstrated.

This review used source inspection, synthetic assignment checks with the game function replaced by a stub, two historical V2 panels and a saved four-board V3 pilot. It generated no games, inspected no reserved boards and made no requests to OpenHex. It establishes assignment and reporting behavior. It does not establish a stronger player.

## Seat and opponent balance

[The grid](../evaluations/v3_arena.py) assigns one distinct seed per pair. It rotates heroes in order through red, blue, white and orange, then advances the field. In the standard 1,024-pair design each field has 256 pairs and each seat within a field has 64. Each version runs first 32 times in each cell. This follows from the arm-order parity reversing every 16 seeds. The four seats are balanced across boards. Each board has just one hero seat and two policy arms.

I checked non-reserved synthetic grids starting at 40000 with 64 assignments and 40003 with 1,024. Each had all 16 field and seat combinations, respectively four and 64 assignments per cell. Each arm ran first twice and 32 times respectively. Both arms received the same key and cache flag. For alternate field subsets or custom counts, check arm order separately. The CLI checks complete seat blocks but does not require a multiple of 32.

| Field | Opponents | Interpretation |
| --- | --- | --- |
| Normal | Three Normal players | Same policy in each opposing seat. |
| Mixed | Premium, cautious, reluctant and normal responses assigned to physical seats 0–3, with the hero replacing one | Each style appears equally often over a complete block. Within Mixed, hero seat also determines which style is missing. |
| Resistant | Selective, Bargainer and Seller | Each appears once per game. A seeded shuffle places them around the hero. |
| Novel | Auction V2.2, Selective and Dealer | Each appears once per game. In the control arm, two seats therefore play V2.2. This tests a new combination of familiar opponents. |

Resistant and Novel use different shuffle seeds. Their assignments repeat exactly within each pair. Rival identities are randomized across the three relative positions, without enforced equal frequencies. In the synthetic 1,024-pair check, individual rival and relative-position counts within a hero seat ranged from 12 to 28 out of 64. Report seat effects as conditional on this lineup scheme. The Mixed design and the [serial response order](../evaluations/hexbridge/local.py) can both affect seat results. Local negotiation gives eligible respondents priority in physical turn order. Hosted players can respond concurrently.

## Randomness and observation parity

The local engine constructs the standard board from the board seed and retains the supplied turn order. The default configuration uses random dice. Each game recreates separate server-side generators for dice, development purchases, theft and other actions. V3 always requests matched streams. The engines receive identically seeded streams within each pair, so an extra development draw or theft does not advance the dice stream. The actor gets a filtered observation and its own filtered event prefix.

Random draws are coupled by event order. A change of buyer, victim, inventory or event count can change the realized card and subsequent game. In particular, a random choice from a different victim hand can consume a different number of generator draws. This design does not require identical stolen resources after policies diverge. The action digest records actor and submitted action in order. It does not attest to all hidden draws or every intermediate observation. Use the digest together with the winner, action count and turns as implemented in [the verifier](../evaluations/v3_verify.py).

## Cache and restart

The default arena is uncached. With `--cached`, [the observation adapter](../evaluations/v3_memory.py) wraps only V2.2 subclasses with the same observation hooks. I checked support for auctionv22, v3adapt, v3adaptpop, v3learn, v3open, v3plan, v3retry, v3trade and v3block. An unsupported hero fails before play. Unsupported rivals take the original path. The Novel field's V2.2 rival uses the cache in both arms. A fresh seat owns its prefix. The actor is rebuilt at each prompt and public resource inference is rerun. The cached component reuses compatible projected history.

[Wrapper tests](../tests/test_v3_memory.py) cover edited robber records, posterior changes without projected changes, observer and policy changes, separate seats, missing information, observation mutations, custom hooks, offer limits and restoration after an exception. They cannot guarantee every full game is identical under wall-clock search. A faster observation can change timing under contention. Before relying on cached confirmation, compare action signatures against uncached play on separate exploratory boards across all four fields, including the V2.2 rival. Replaying only discordant pairs with the same cache mode checks reproducibility within a mode.

The manifest records the cache flag and the verifier passes it through to both arms. Keep an immutable checkout, model files, interpreter and patched engine import paths. Use separate directories for different modes. Older manifests lacking the cache field, including the four-board pilot, need their originating verifier. A nested source archive can inherit its enclosing checkout's Git revision. Check the archived revision independently before relying on a restart. Review the failure journal even when a restarted job completes.

## Comparison with V2

The [V2 report](../evaluations/v2report.py) requires a complete ordered grid and calls the same two-sided exact paired test as V3. I loaded two saved Rproof versus Rwealth panels and verified every seed, seat and field against the corresponding V3 grid. I recomputed wins and discordant counts using the V3 outcome definition. These are historical consistency checks only.

| Panel | Fields | Pairs | Rproof wins | Rwealth wins | Gained / lost | Exact p |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| r36, start 3910000 | Normal and Mixed | 1,024 | 326 | 334 | 36 / 28 | .381733 |
| r43, start 4910000 | Resistant | 384 | 165 | 169 | 12 / 8 | .503445 |

V2's transfer lineup differs from Novel and its champion alias refers to V2.1. Its Normal and Mixed trials used a lower action limit. Its report summarizes the median of game p95 timings and uses an unstratified paired bootstrap. V3 pools individual decision times and resamples within each seat and field. Historical V2 summaries cannot recover pooled latency or the new uncertainty bounds. The current V3 report reproduced the complete saved four-board Normal pilot summary exactly. Four pairs and zero flipped wins give no evidence of equivalence.

## Statistical interpretation

- The primary statistic averages the challenger win indicator minus the incumbent win indicator over distinct matched seeds. Count every scheduled board, including identical actions and outcomes. The 5,000-draw percentile bootstrap resamples paired differences within each field and seat, preserving the scheduled weights. The grid groups by seed. New records include board hashes checked for agreement within pairs and uniqueness across pairs. Use the independent ledger audit below to regenerate the expected hash from each seed.
- A 64-board screen supplies just four observations per cell. A constant effect within cells can give a zero-width bootstrap interval even when few games changed. The two-sided exact McNemar test conditions on discordant pairs and assumes exchangeable win directions under the null. Four gains and no losses still give p = .125. Neither statistic removes model-selection bias.
- Keep training, screening and selection disjoint from the one reserved 1,024-board challenge. Fix the selected policy, cache mode, source and analysis before viewing confirmation outcomes. Do not promote based on the best screen among candidates or repeatedly inspect confirmation results. The verifier checks the final grid and control name. It cannot enforce prior data isolation or prevent a second attempt.
- Require a positive lower 95% bound and paired p below .05, gains in at least two fields, no field loss exceeding three percentage points and no seat loss exceeding five. Those subgroup limits are practical safeguards. They do not imply separately significant subgroup gains. Recheck hero latency, incomplete searches, fallbacks, failure logs and every flipped outcome before independent sign-off.
- The estimates concern this four-player simulator and lineup mix. Repeated policy families, serialized trades and machine-dependent search deadlines limit what they establish about the live ladder.

## Completed learning128 audit

**The ledger passed. The advantage from learning remains uncertain.** This separate, cached, two-arm experiment compared population pricing with within-game response updates on seeds 131004000–131004127. The [scheduled contrast](AUCTION_V3_PROGRESS.md) kept the same offer model on both sides. Neither arm was the frozen V2.2 control.

The archived source at `62e083fedbd60f3cb36803e6f8678a49d7c085af` reproduced the manifest fingerprint `a8fb9e7a94d5cbf59cd32b21a74152eddb6e289ac167e3d2275927fa8ed63908`. I matched the archived policy, arena, cache and local runner files to their Git blobs. The control alias `v3adaptpop` resolves to `Population` with adaptation disabled. The `v3adapt` subclass enables it and inherits the same rank method. Both support cached observation. This verifies the snapshot and recorded configuration. The submitted actions alone cannot prove which executable produced them.

The [independent audit](../evaluations/v3_integrity.py) reproduced the report, regenerated all 128 distinct board hashes, and reconciled all 256 action digests and 298,267 submissions with the per-seat ledgers. Each field and seat cell contained eight pairs. No failure journal was present. Every first difference was a hero original offer. Only the requested bundle changed on 96 boards, only the offered bundle on two and both bundles on 30.

I also regenerated the board layouts for the completed four-board Adapt pilot and the 64-board Adapt and Retry screens. Across those three grids and learning128, the 260 distinct seeds gave 260 distinct tile layouts and 260 distinct board hashes. The earlier ledgers lack stored board hashes, so this cross-panel check covers their scheduled layouts only. Keep the comparisons separate because their controls and revisions differ. Within learning128 count one observation per board, including the 44 double wins, 62 double losses, 12 gains and 10 losses. Six double losses changed the winning rival.

Run these checks in the patched environment. The second command uses only previously submitted moves.

```sh
python -m unittest tests.test_v3_integrity
python -m evaluations.v3_integrity .local/v3/learning128 --replay 4
```

The deterministic sample selected 131004001, 131004016, 131004091 and 131004121. All four were double losses spanning Normal and Resistant. To cover changed outcomes I then took the lowest discordant seed in each field, 131004012, 131004034, 131004037 and 131004058. Both recorded traces on each of those eight boards passed reference-engine action validation and reproduced the winner and final turn, covering 19,126 submissions. The second sample was deliberately outcome-conditioned. These checks add no independent games and do not establish reproducibility of wall-clock policy decisions. Hidden random draws are absent from the ledger. The fixed traces were compatible with the specified dice, development and theft streams.

Adaptation won 56/128 against 54/128 for population pricing, a +1.56 percentage point difference with a paired 95% interval of −4.69 to +7.81 and exact p = .832. Novel had three gains and eight losses, a −15.63 point difference. Selecting only the other fields would overstate performance. This secondary screen followed earlier exploration of the offer model. Retain the full grid, report the Novel risk and test revisions on fresh boards before selecting a policy.
