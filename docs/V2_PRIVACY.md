# Sites privacy and execution audit

This is an offline diagnostic of the frozen `goal_v2sites.Candidate` and the ordinary `hexbridge.agent.Seat`. It leaves both unchanged. No ranked games, production keys, held-out trial data or result-based selection enter this test.

## Paired decisions

Run `python -m evaluations.v2privacy` with the local reference engine, service filters and project Python path. The default diagnostic uses twelve dedicated boards from 98340000 through 98340011. Each four-board block rotates the hero seat once through a field of Normal, Mixed, then Auction plus a countering dealer and a wheat-premium trader. Each board runs once with independent server streams for deck, theft and rolls. This checks decision equivalence and does not estimate win rate.

The reference simulator supplies a filtered state and event history. The primary decision and a shadow decision independently project the same view. The shadow permutes the bridge's synthetic opponent resources, unseen development cards, hidden point totals and future deck. It preserves card counts, public inventories, played cards, own cards and public scores. These are adversarial placeholder changes. They can conflict with the resource allocation implied by past public events. A robust policy should prefer that public evidence to any invented placeholder. The script never reveals the server's private allocation to the bot. It checks both the outgoing action including terms or trade ID and the saved victim for a subsequent theft.

The decision check also covers calls with no changed opponent hand, including openings and theft follow-through. In the separate targeted server test the reference engine's real hidden hands are exchanged between seats and a hidden point is exchanged with the deck. All three filtered states are equal. Additional tests exercise a dangerous late trade with fixed public receipts across 16 permutations, a winning counter followed by a road, a Monopoly sale and immediate recovery, and an Army tie with no holder. No terminal hand or private result is used as a decision input.

## Results

All 12 games completed. **Zero mismatches in 3,875 paired Sites decisions** and no action refused by the local reference engine. In 3,729 pairs at least one opponent hand changed. In 3,817 pairs the deck changed. The following categories overlap.

| Probe | Decisions |
| --- | ---: |
| Different rival resource identities | 3,658 |
| Different rival development identities | 2,005 |
| Different rival hidden VP counts | 1,229 |
| Changed hands, hero has at least seven total points | 883 |
| Changed hands, rival has at least seven public points | 935 |
| Changed hands, active trade resolution | 905 |
| Changed hands, off-turn trade reply | 827 |
| Changed hands, Knight or robber placement | 51 |

With new offers disabled, none of the 1,365 originals or 33 counteroffers produced another proposal. Primary wall-clock decision times on this host were 25.5 ms median, 84.8 ms at p95, 150.7 ms at p99 and 459.0 ms maximum. The sample is trade-heavy and individual decisions within each game are correlated. These observations support independence from invented cards on the tested paths. They do not bound the rate of rare failures or the quality of the inferred hands.

## Two reproducible edge cases

1. **The same rejected price can return with overlapping offers.** An opponent offers one wood for two brick and simultaneously one sheep for two brick. Sites counters the older offer with one brick for one sheep and one ore. The opponent declines the counter, closing only that counter. The bridge still lists the older original first. Its projected history records only replies to the newest original, so the bargaining module can send the exact rejected price a second time. With only the first offer open, Sites rejects on the follow-up. The raw-event allowance caps the exposure at two counters per turn. A later candidate can block identical own terms for the current turn directly from the visible trade events, while still allowing a new price. This diagnostic establishes reachability, not prevalence.
2. **A departed Army holder can suppress a real finish.** In the reference engine with public knight counts 2, 1, 2, 4, the fourth seat leaves and the first player's third knight earns Largest Army. The bridge retains the departed four in the player list. The inherited `army_possible` test incorrectly reports that three would be insufficient. This is a false negative in the certificate, and other policies in the stack can still choose a knight. The analogous risk for Longest Road follows from the bridge taking the maximum over all seats while the reference recomputes only seats in play. A future adapter should preserve departed buildings and public played-card history while excluding departed seats from award comparisons. The test separately verifies that a genuine tie with an active rival does not certify a win.

The two characterization tests record the behavior of this frozen version. Update the corresponding assertions when correcting those paths. The local simulator normally processes responses serially and does not induce departures. Routine self-play alone is unlikely to exercise these cases.

## Deadline and scope

An in-memory transport verifies that the standard client allows an active bid with 15.1 seconds left but substitutes an end turn if the bid is ready with 11.9 seconds left. Off-turn counters bypass this guard, so a stale counter can race the active seat. Every proposed price in the paired run is separately reevaluated with new bids disabled. That fallback must not offer again, and the targeted tests verify an existing winning confirmation and an existing Monopoly recovery still proceed. A stronger fallback for a slow original would be to recompute with bidding disabled if enough time remains. The current client can miss a useful build when it substitutes end turn.

The inherited 1.25-second search limit applies to Expert's comparison phase. Projection, replay, finish enumeration, pricing and network overhead have no shared hard limit. Local timings exclude the shadow decision, fallback checks and network. They cannot establish a live response-time guarantee. A mismatch on a loaded host should be replayed without a time cutoff before attributing it to private information.

Run `python -m unittest tests.test_v2privacy tests.test_v2win_review tests.test_v2integration` for the focused fixtures. All 24 passed locally, including nine privacy and execution probes. The reference-engine tests skip when the optional engine is absent.
