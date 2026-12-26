# Independent review of V3 promotion checks

**Do not use an empty concerns list as sole approval.** The [verifier](../evaluations/v3_verify.py) requires independent review. It checks the selected grid and control, the pooled hero latency ceiling, win evidence and recorded rates, then compares both policies' replay signatures for each hero win flip. No confirmation boards were inspected and no games were launched for this review.

## Hardening after the independent review

The original findings below apply to `beb11fd`. The updated gate now checks the following.

- Reject quarantined or incomplete panels, extra board files, mixed telemetry formats and mismatched runtime fingerprints. Shared panels require the parent lineage, sibling completion and matching raw records. The arena now retains a source drift marker across restarts.
- For every traced game, regenerate the opening board hash and validate the action digest, turn sequence, per-seat counts, market activity and seeded compatibility through the integrity checker. New runs also bind turn stamps in a second trace digest. Flag a rival moving differently before the hero. Replay must return each requested seed exactly once with the assigned seat and field. Compare actual stamped payloads, board identity, action digest, action count, winner and terminal turn. Matching stamped replays must also reproduce the declared policy assignment and pass the game, market and telemetry checks.
- Validate the declared per-fork width against each assigned policy and reconcile the hero's raw samples with missing worlds. Enforce bounds for requests, incomplete calls, forks and fewer-than-two samples. New runs use the union of fallback calls for the rate and retain the raw reasons for diagnosis. An exact 0.5 percentage point increase is permitted. Missing search coverage requires review.
- Report the two arms' counts at or above 1.25 seconds separately. A trial maximum at or above three seconds raises a concern in the original run or a matching replay. Elapsed times need not match across runs.

Older traced and digest-only formats keep their original denominators under their original runtime fingerprint. They receive a legacy review flag and cannot silently qualify as fully instrumented confirmation. A digest-only ledger lacks the action payloads needed for independent turn validation. Source fingerprints include the evaluation scripts. Use the frozen export for historical policy replay and keep the historical report unchanged.

The gate still cannot prove holdout independence, hidden-information invariance, live deadline compliance or causal transfer to the leaderboard. Review these separately. Replay remains scoped to hero win flips. A blind sample of nonflips is additional independent validation.

## Timing evidence from completed panel 1

I joined each saved hero timing to its submission by actor and sequence for the 128 V2.2 versus v3trade pairs. All 256 hero peaks matched. Every seat reported zero moves at or above 1.25 seconds and had a peak below that mark. Both heroes completed 1,388 of 1,388 requested worlds across 347 searches, matching the raw search counters, with no recorded fallback. The earlier [trade review](V3_TRADE_REVIEW.md) covers integrity, execution order and selection effects.

| Policy | Hero submissions | Domestic trade submissions | Trade p99 / max, ms | Other p99 / max, ms |
| --- | ---: | ---: | ---: | ---: |
| Auction V2.2 | 43,758 | 34,995 | 80.24 / 404.70 | 117.76 / 819.25 |
| v3trade | 43,298 | 34,632 | 71.80 / 690.41 | 112.88 / 449.76 |

Domestic trades include proposals, accepts, refusals, confirmations and cancellations. Roughly four in five calls are trades. Pooled p99 is sensitive to this mix. Preserve it as predeclared and also report action-specific tails and the slowest decision per board. The observed trade maximum grew despite a lower trade p99.

## Findings in the original verifier at `beb11fd`

1. **Quarantine drift across restarts.** A mocked 16-board run saved all rows, detected a changed fingerprint and raised. After restoring the original fingerprint, the same directory reported 16 pairs with no new worker batch. [The arena](../evaluations/v3_arena.py) rechecks only after successful new work and leaves no durable marker. Record `SOURCE_DRIFT` in a `finally` check, refuse marked runs on load, resume and verification, and retain the failure journal. Check the revision and frozen runtime, including imported engine paths, Python, NumPy and worker thread settings. Bind the exact challenger, cached mode and training provenance to a single predeclared confirmation. The reserved grid and control check alone cannot detect reuse of the holdout.

2. **Validate every trace before replay.** A four-board synthetic fixture with both board IDs removed, edited turn and move, a nonhero peak of 3,100 ms with zero over-budget calls, and a drift marker passed `v3_verify.audit`. The test stubbed only the runtime fingerprint to match its synthetic manifest. The action digest is checked for hexadecimal shape, while `signature` trusts the stored digest. The hash excludes turn numbers. Require [the integrity audit](../evaluations/v3_integrity.py) first, reject extra or missing files, regenerate the board fingerprint, recompute all action hashes, validate turn order and seat counts, and bind the full stamped trace or store a second digest. On replay check the board and stamped signature, plus safety telemetry separately. Exact latency equality would be inappropriate. Replay all flips and a blind sample of nonflips. Verify the returned seed set equals the requested set.

3. **Keep three clocks distinct.** The 1.25 s timer in [Expert](../bots/practice.py) begins after projection, observation and any earlier strategy work. Its [comparison](../evaluations/goal_fastsearch.py) checks time cooperatively. The arena's outer clock measures the full seat call in rounded microseconds. It excludes network, server and prior-turn waiting. The 3,000 ms rule is a post-hoc maximum, with equality rejected correctly. In synthetic checks a 2,999.999 ms maximum and nine calls past 1.25 seconds passed the latency rule. There is no hard kill or separate over-budget rate gate. Keep the declared maximum and p99 rule, report the soft limit separately, and require explicit investigation of deadline failures. A local success cannot establish zero real server timeouts. The [live client](../evaluations/hexbridge/ladder.py) additionally restricts late bidding, while the arena does not model that path. Cached local results also need a check under the deployed adapter.

4. **Count decisions and internal comparisons separately.** One outer call may include multiple choices, for example discards or a Knight followed by a target. In a synthetic single call with two incomplete forks, the meter returned one request, one partial decision and two fallbacks. The current fallback count adds early exits, fewer-than-two samples and incompatible positions, then divides by outer moves. It is a count of reasons per call, potentially over 100%. Track a per-call union of fallback reasons alongside individual counts. The early-exit probe watches pairs of module clock calls against the class budget. It cannot identify every instance-specific override. Record explicit effective deadline, completed and intended samples and exit reason at the comparison boundary. Retain the incumbent telemetry definition for historical comparisons.

5. **Check both totals and rates.** The verifier accepts inconsistent missing-world totals. For the frozen four-world heroes require `pairs + missing == 4 × forks`, raw and monitor agreement, `under_two <= forks`, `partial_moves <= requests <= moves`, appropriate zero-denominator handling, and coherent peaks and over-budget counts on all seats. With variable search widths, sum actual requested samples. A build with no search requests has no measurable completion rate. Report coverage and investigate lost search coverage instead of interpreting a zero denominator as perfect reliability. Compare the allowed 0.5 percentage point increase with integer arithmetic. The current floating subtraction incorrectly flagged 9/1,000 → 14/1,000 in a synthetic case. For positive denominators, flag only when `200 × (trial_count × control_total - control_count × trial_total) > trial_total × control_total`. Validate each metric against its own denominator.

## Hidden information and inferential limits

The local runner filters state and event histories separately for each seat. [Projection](../evaluations/hexbridge/position.py) fills unknown slots using public totals and fixed randomness. In a synthetic observer check I swapped wood and ore and a Knight and VP between two rivals, preserving hand counts, bank and deck. I separately changed an unrelated theft and hidden purchase face. The observer's filtered view, filtered events, projected player state and projected deck stayed identical. This tests the input boundary. Neither the verifier nor this test proves the policy ignores synthetic placeholder identities throughout its decision tree.

Before promotion require the same move and scores on representative prompts with alternative compatible private assignments, preserving the observer's own hand, public counts, board and history. Include hidden VP, fresh purchases, unrelated thefts, visible thefts, expired replies and cached versus uncached observers. Check that information the observer actually sees can still affect the result. Keep each underlying board grouped across all variants.

The exact paired test conditions on gain/loss pairs. The bootstrap resamples whole boards within field and seat. These respect the primary comparison on a previously unused fixed panel. Neither adjusts for repeatedly selecting the best candidate on that same panel. Require the recorded selection decision, one frozen final comparison and independent review of all discordant results.

## Read-only compatibility check on completed comparisons

I ran `audit` on `trade256` and `panel1/v3trade`, temporarily substituting each saved manifest digest for the runtime fingerprint in memory. The verifier and arena had changed since collection. I blocked writes and policy execution in the probe. **This checked historical record compatibility only.** It did not verify frozen source identity, execute a replay or qualify either study for promotion.

Both historical trace formats passed the ledger checks across 384 pairs, 768 games and 3,072 seat records. Every seat recorded zero missing samples, fallbacks and soft-limit overruns. I then tested the new width and call checks on in-memory copies. Zero fallback events imply zero fallback calls. The assigned width was four for 768 hero seats and 192 V2.2 rivals in Novel, and zero for the other 2,112 rivals. All inferred-width checks passed. The original records lack these new monitor fields and retain their original format.

The 128-board screen passed the numerical criteria alone. The 256-board replication failed both the win and field criteria with 105 versus 107 wins and a 6.25 percentage point decline in Normal. The verifier correctly kept these two studies separate.

## Verification performed

The original 28 focused tests passed before hardening. The drift, malformed-ledger, rounding, multi-fork and observer probes were additional synthetic checks. After hardening, the following 43 tests passed, including synthetic legacy ledgers, corrupted digests, missing or duplicate replay results, role-specific widths, replay assignment and market integrity, rate boundaries and mocked replay delays. No policy moves or benchmark outcomes were generated.

```sh
python -m unittest tests.test_v3_verify tests.test_v3_arena tests.test_v3_integrity tests.test_v3_memory tests.test_v3_panel_preflight
```
