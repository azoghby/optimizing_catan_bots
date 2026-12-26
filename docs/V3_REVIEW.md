# Independent V3 review

## Scope and verdict

Reviewed the local arena at `6963f1d` and the experimental value and trade files on 2026-12-26. SHA256 prefixes at review time were `6f6c8746a5a6` for v3_arena, `027d5d4505b7` for v3_value, `cefa8d261228` for v3_value_fit and `072eb3bdc3e8` for goal_v3trade. This review used synthetic checks and existing local records. It involved no tuning, new games, final board inspection or public access.

**Retain Auction V2.2.** The arena is suitable for matched exploratory trials. Neither experimental component has demonstrated a win-rate advantage. Treat the value model as a historical diagnostic and the trade rule as a candidate for testing. The confirmation and replay requirements in [the protocol](AUCTION_V3_PROGRESS.md) still apply.

## Trace coverage

- The initial live2, live22, competition, leader and opponents caches contained 261 replay files representing 247 distinct games and boards. The 14 duplicate files came from overlap between leader and opponents. This inventory predates the subsequent leaderboard sample. Check game IDs and static board fingerprints before combining any new archives.
- The old confirmation panels cover 199 general and 85 late prompts. All 85 eligible late boards occur in the general panel and three prompts are identical. They come from the 200 stress boards that also supplied earlier value experiments. Keep all views, intervention arms and futures from a board together. The historical evaluations cannot be pooled or used for fresh confirmation.
- Independently counting original public executions in the 20 live22 games gives 253 deals involving AuctionV22. At execution, the other seat showed six or more points in 54 deals. These comprised 20 of 128 AuctionV22 originals, 23 of 75 opponent originals and 11 of 50 executed counters. The count uses public settlement and city points plus current road and army awards immediately before execution. It bounds the exposure of *these executed deals* to the V3 score threshold. It omits unexecuted decisions and any downstream changes.

## Value and privacy

The archived collector filters events for each observer before reconstruction. Features use public counts, production, awards, completed exchanges and the observer's own cards. The winning seat supplies the label. No direct access to other hands, hidden points or future draws surfaced in the reviewed feature path. The runtime accepts a terminal winner from the caller, which must come from an announced outcome.

The cached folds contain 200 stress boards, 96 paired boards with two arms each and 100 earlier public boards. Of these, 240 local and 100 public boards enter grouped cross-validation. The 56 old local test boards are retrospective. Archive metrics cover all four observer perspectives in qualifying games, so they do not isolate our policy. The grouped fitting weights and paired loss bootstrap preserve one unit per board.

The collector samples after the observer ends a turn with the visible leader on four to eight points. Runtime calibration checks the score range alone. Mid-turn trading and other observers' turns require separate validation. A positive coefficient on executed trade count can reward a pointless exchange. Keep pre-decision history fixed in a branch comparison or validate that effect through matched continuations. As reported in [V3 value](V3_VALUE.md), the 52-game archive loss improvement interval spans zero and the historical local result moves in the opposite direction.

The paired estimator rejects missing cells and inconsistent row widths. A generator can still stop after two complete worlds when eight were planned. The caller should verify distinct expected world IDs and the action order before computing sampling errors. Repeated worlds and model uncertainty are outside that error estimate.

## Negotiation and legality

The trade adjustment uses the actor's actual hand, public resource stock, public development plays, visible scores and compatible posterior samples. Confirmation and response terms have opposite orientation. The fallback uses a legal cancel or reject if present, retaining the inherited choice otherwise. The proof check preserves a tested winning confirmation. No direct hidden-hand read or illegal fallback surfaced in the reviewed adjustment.

The challenger can veto one price. It does not select a different accepted partner or send a revised bid. Cancelling an original loses its other acceptances while standing counters can survive. Test a safe alternate accepter, a live counter after cancellation, simultaneous responses from one seat, and opponents below six visible points who hold development cards. A hosted response may arrive after the recorded decision. The fixed-execution probe cannot establish that its terms were the best legal choice earlier.

[The trade audit](V3_TRADE.md) reports 23 changed late confirmations and a gain of three wins in 170 historical futures. Always cancelling gained five. The two futures per prompt share one board. The estimated interval includes zero and the general panel had no changes. This evidence does not justify promotion.

## Arena verification

Using the patched local environment in [OPENHEX.md](OPENHEX.md), 22 focused tests passed.

```sh
.venv/bin/python -B -m unittest tests.test_v3_arena tests.test_v3_value tests.test_v3trade
```

The arena tests cover grid integrity, deterministic opponent assignments, arm order, incomplete and repeated records, pooled latency, exact paired tests, stratified uncertainty and resumption. An additional synthetic probe injected two searches completing three and one of four worlds, followed by a pre-search timeout. It recorded two partial requests, four missing worlds, one under-two fallback and one early return. Repeated identical actions produced identical digests. A 16-board grid with one observation per seat and field correctly omitted its interval. The revised fingerprint covers the patched engine and OpenHex trees, Python and NumPy versions, and binary model files under the scanned roots.

The five old control panels r36, r43, r44, r45 and r46 contain 2,016 rows, potentially overlapping. They recorded all 21,232 expected worlds across 5,308 searches, with peak hero latency 1,006.94 ms. Historical summaries cannot recover pooled percentiles. For new runs, separate intentional off-turn search suppression from budget failures. Divide partial requests by requests and distinguish world counts from decision counts. The 1.25-second search budget excludes some adapter work. Check full request time against the protocol separately.

Before promotion, verify the active engine paths, immutable model digest and complete safety counters in every saved pair. The report treats absent monitor counters as zero and aggregates fallback events that can include multiple internal calls in one request. Inspect the failure journal even after a successful resume. Replay discordant pairs and compare action digests and outcomes. A missing or changed trace requires investigation.
