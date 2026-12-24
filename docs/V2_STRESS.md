# LocalV2Seat validation on independent boards

The [stress queue](../evaluations/v2stress.py) compares the combined local adapter with frozen Sites on the same filtered position. It measures stability and runtime. Only Sites advances the reference engine, so a win-rate comparison between these observers would be meaningless.

## Trial design

The queue starts at seed 96230000 and runs sequentially on a single worker. It uses distinct boards and the reference driver's matched dice, development and theft streams. Every complete 20-board block covers each seat in each opponent group once. No public or ranked games are involved.

| Opponent group | Three other seats |
| --- | --- |
| Normal | Three default local `browser.engine.Normal` bots, which include the road guard |
| Mixed | The arena's mixed trade responses, selected by seat |
| Transfer | Auction, Dealer and Skeptic in seeded order |
| Dealer | Two Dealers and one Skeptic in seeded order |
| Auction | Auction and Dealer, plus either another Auction or frozen Sites |

The last rival in the Auction group alternates within each hero seat across blocks. The Mixed group intentionally retains the historical seat-dependent lineup. It cannot separate seat effects from rival mix. Every 100-board block includes one additional uncached LocalV2Seat comparison for each of the 20 seat/group combinations.

Each hero prompt goes to frozen Sites and a separate LocalV2Seat with the observation cache enabled. The comparison rotates who evaluates first, checks exact outgoing payloads, pending theft targets and cumulative search counters, then records the reference response. Timings cover the seat's local decision from a filtered view. The three-way subsample incurs extra CPU time and must be compared only on its own boards. Shared caches, background load and search time limits can affect timing. The driver serializes eligible replies and does not simulate network delays.

The ignored directory `.local/ladder/v2stress/` stores one compressed file per completed board. The first record contains the static board and assignment. Each subsequent prompt contains the filtered snapshot, new filtered events since the previous prompt and each observer's answer and elapsed nanoseconds. Reconstruct the event log by concatenating deltas in order. The last record and the run ledger contain matching summaries. Interrupted partial files do not count.

## History checks

The audit verifies the board assignment, filtered inputs, outgoing action counts, paired decisions and timing totals. Additional replay probes deliberately alter only local copies. No corrupted move reaches the engine.

* Revisit an earlier trade response after a later one and then return to the latest state. Verify that the same prices and actions are restored.
* Vary projected rival hand and development-card identities while preserving all public totals. Compare on a late off-turn reply.
* Omit a public setup grant to contradict the visible bank. Compare the fallback to an uncached adapter. Restore the grant and verify the original action.
* Observe a pending theft directly, then reconstruct the next available snapshot after the result. A theft can rewrite the earlier robber record. Compare evidence, sampled worlds and RNG state with fresh Sites.
* Compare every building's location, owner and type and each road's owner at the final hero prompt. Drop the latest city event and see whether the existing projection accepts the stale board. The audit's independent piece check is local to this tool.
* In a separate full replay, keep one cached seat per board. Check the complete board whenever the adapter projects a prompt. Reshuffle synthetic rival cards and unseen development draws at every projection using only the saved public totals and hero's hand. Compare the exact action, pending theft target and search counters to the original Sites record. The dedicated theft-target prompt does not project new hands.

## Results

The local run on December 23–24, 2026 started at revision `47ec5952` plus the evaluation harness. All 200 boards finished, covering seeds 96230000 through 96230199. They had distinct terrain and dice layouts, with 50 games in each seat. The audit rechecked filtered snapshots and event deltas, reconstructed all action and timing totals and found no missing pairings.

| Group | Games | Engine actions | Paired prompts | Off-turn replies | Counteroffers | Mismatches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal | 40 | 40,823 | 13,387 | 1,046 | 80 | 0 |
| Mixed | 40 | 40,883 | 12,799 | 1,051 | 92 | 0 |
| Transfer | 40 | 62,178 | 16,930 | 6,001 | 203 | 0 |
| Dealer | 40 | 41,903 | 12,680 | 2,024 | 148 | 0 |
| Auction | 40 | 74,861 | 19,027 | 10,095 | 334 | 0 |
| All | 200 | 260,648 | 74,823 | 20,217 | 857 | 0 |

The primary 100 boards produced 37,321 matches and the next 100 produced 37,502. Of 20,217 off-turn replies, 18,398 rejected, 962 accepted and 857 countered. All 7,091 wider-menu prompts were counters that remained after the original offer closed. Of these, 1,263 showed multiple remaining trades. None ended in confirmation through that route. A menu activation alone gives no evidence of a better price or more completed trades. Responses within a game share context, so the relevant replication count is 200 boards. The games do not exercise every correction for explicit counter rejection, multiple active originals or departing players. The constructed cases in `tests/test_v2delivery.py` cover those paths.

### Paired latency

| Sample | Observer | Prompts | Elapsed seconds | Median ms | p95 ms | p99 ms | Max ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | Sites | 74,823 | 1,682.669 | 16.954 | 60.746 | 111.646 | 581.798 |
| All | Cached local | 74,823 | 845.842 | 7.156 | 31.755 | 88.050 | 491.585 |
| Three-way | Sites | 15,065 | 339.705 | 16.831 | 61.585 | 121.871 | 581.798 |
| Three-way | Uncached local | 15,065 | 339.118 | 16.658 | 61.445 | 126.397 | 588.235 |
| Three-way | Cached local | 15,065 | 171.489 | 7.181 | 31.822 | 94.993 | 483.915 |

Cached decisions took 49.7% less total elapsed time and were faster in aggregate on each of the 200 boards. On the 40-board three-way sample, the uncached observer agreed with both and took approximately the same time as Sites. Absolute times varied with host load. Each pair uses the same prompt on the same worker and rotates invocation order. Network delays, input filtering and engine execution are excluded.

### Recovery and synchronization

Rewinding and restoring the trade log reproduced all 200 late replies. Changing synthetic card assignments altered rival cards in 200 cases and changed no replies. All 198 available pending-theft probes rewrote an earlier robber record and forced a cache rebuild. Their evidence and RNG state matched fresh observations.

The full replay matched all 74,823 decisions. Of 73,815 projected positions, 72,005 had changed rival resource or development hands, 28,261 had changed rival hidden points and 70,888 had a different deck. These groups overlap. Every projected piece map matched the wire snapshot. The remaining 1,008 prompts requested a theft target without projecting the position. This checks sensitivity to the placeholder identities tried. It cannot prove independence from every possible hidden assignment.

Removing a setup payout triggered the same fallback in both local observers on all 200 games. In 16 cases the reply under incomplete evidence differed from the original. Restoring the payout restored the original move in all 200. A fallback can therefore change what the bot offers even when both observation methods agree.

**The existing projection can silently miss a city upgrade in a partial event stream.** All 200 intact final snapshots matched the projected pieces. Removing the latest city event from each of the 199 eligible snapshots caused 199 stale projections. A settlement and its upgrade contribute the same number of buildings. The bridge's piece-count check accepts both. The audit catches these mismatches by comparing piece type, owner and location. Its regression tests also cover the reverse timing skew and an ownership change on an existing road. These were deliberately damaged local copies. No such discrepancy occurred on the intact final snapshots.

The decision-level test omitted the hero's first city event on boards where a prompt followed that purchase. It changed 7 of the 143 immediately following decisions. Leaving the same gap until the last subsequent own-turn prompt without a pending action or open trade changed 38 of 134 decisions. Ten attempted to upgrade that city again. Restoring the event restored every action. The gap affects both the inferred economy and board. These conditional rates say nothing about the frequency of dropped events.

### Opt-in guard

[GuardedLocalV2Seat](../evaluations/v2guard.py) checks the full set of visible buildings and roads against the setup, construction and upgrade events before choosing a move. It checks type, location and owner, normalizes undirected edges, retains departed seats' pieces and rejects duplicate or impossible upgrades. Validation runs before shortcuts for theft targets or immediate wins. A mismatch raises `PieceMismatch` before the observer advances. The caller should refresh the snapshot and its matching event history together before retrying. Clearing hand memory alone would leave the wrong board.

The guard assumes a standard four-seat game and a complete event history from setup. It cannot detect inconsistent resource payouts, missing steals, changed awards or two feeds that agree on the same stale pieces. Both the guard and the replay tools are opt-in local evaluations. They do not change offline play or the live adapter.

The guarded replay matched all 74,823 actions, targets and search counters with no false blocks. Piece checks averaged approximately 0.263 ms per prompt, based on 19.656 seconds summed from rounded board totals. The recovery run rejected all 476 constructed omissions across the final, immediate and later probes, including the ten that had produced duplicate city attempts. These probes overlap by board.

A separate ownership check took each saved prompt and each nonempty piece list in turn. It reassigned the first piece in the snapshot to the next player in turn order and passed the unchanged event prefix to `PieceGuard.verify`. All 204,500 modifications raised `PieceMismatch`, covering 74,773 settlements, 74,723 roads and 55,004 cities. Counts, locations and piece types stayed fixed.

## Reproduction

Use the project's pinned local Python and OpenHex environments. The command defaults to 100 independent boards. It refuses to overwrite an existing trace. If the time budget expires after N boards, resume using `--start N` and the desired additional count, up to 200 boards total. Report and recovery commands take a completed prefix length. The ledger must contain contiguous seeds starting at 96230000 and a single source revision across all completed batches. Resuming requires that same revision. The recorded Git revision does not capture uncommitted changes, so keep the working tree fixed during a run.

```sh
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.v2stress --count 200 --seconds 8120
python -m evaluations.v2stress --count 200 --report
python -m evaluations.v2stress --count 200 --recover
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.v2stress --count 200 --shadow
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.v2guard --count 200
python -m unittest tests.test_v2stress tests.test_v2guard tests.test_v2delivery tests.test_v2memory
python -m unittest discover -s tests -t . -p 'test_v2*.py'
OPENHEX_ROAD_REPORT=.local/openhex/competition/report2.json python -m unittest discover -s tests -t .
```

The final command also requires the cached public replay report. The pinned environment passed 831 repository tests, including the independent Longest Road comparison on 4,454 positions in 100 games.
