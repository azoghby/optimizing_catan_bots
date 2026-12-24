# OpenHex live trade audit

**Keep the broader menu opt-in.** It fixes a reproducible selection problem, but the archived Expert sample shows little room for this alone to improve wins. No hosted games, credentials or ranked client changes were involved.

## Why the active seat needs all prices

The [OpenHex specification](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/SPEC.md#trading) and [reference engine](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/openhex/engine.py#L431-L569) allow multiple offers and counters to coexist. A supplier can accept the original and independently post several prices. It can withdraw its answer. A counter can outlive its original. Confirming any one closes all the rest. The wire format distinguishes a direct acceptance, which needs a partner, from a counter, which has its own ID.

The [existing adapter](../evaluations/hexbridge/agent.py) projects the first original and one counter per supplier. Acceptance takes precedence over that seat's counter. With no original, only the first remaining counter from each supplier is projected. An omitted price may become available after a cancellation, but confirming another price closes it immediately. Core's finish and risk checks cannot select a price missing from the action list.

In a reference-engine test, Red holds a wood, sheep and wheat. Blue accepts Red's wood for brick and counters twice, offering ore and wheat separately for the same wood. The existing Core adapter cancels the original. The opt-in adapter selects the ore counter and the reference engine executes it, leaving Red with the exact resources for a development card. Another fixture checks a winning road funded by a counter that the actor can still execute after the original closes.

## Historical exposure

I scanned the 24 archived Expert games and the [97 leader games](OPENHEX_COMPETITION.md). Each record follows one designated seat. I counted its active decisions to confirm a trade, cancel an original or reject a counter. This excludes passive closures, unrelated moves and responses to someone else's original. Three leader games had no qualifying decisions. For each decision I reconstructed that seat's own resources, tracked offers by ID and applied answer changes and withdrawals. Automatic closures marked `currentPlayerMoved` precede execution in the event stream, so I retained those prices until the transaction that caused them. I compared distinct affordable combinations of supplier and terms in that snapshot with the choices the existing adapter would expose at that moment.

| Observation | Expert | Leaders |
| --- | ---: | ---: |
| Active decisions | 302 | 967 |
| At least one executable price | 261 | 841 |
| At least one price omitted by the adapter | 3 | 338 |
| Games containing an omission | 3 | 52 |
| Adapter offers no price despite a feasible choice | 0 | 62 |
| Executions using a price outside the adapter's immediate choices | 0 of 109 | 13 of 405 |
| Largest number of distinct executable prices | 3 | 39 |

In [game b47389a41a004efe](https://openhex.io/games/b47389a41a004efe), Red took Orange's counter 26 for two brick and a sheep in exchange for two ore. Orange had also posted counter 27 for one brick in exchange for wood and ore. Retaining only the last counter for that supplier would hide the price Red actually took. In [Expert game b8c01bdde14444ae](https://openhex.io/games/b8c01bdde14444ae), Red declined both outstanding prices from White, first one wheat for sheep and then two wheat for sheep. That omission did not prevent a purchase.

These are historical price sets, not counterfactual wins. The leaders' games include very different negotiation strategies. A client that posts one original at a time will encounter fewer concurrent options. The local arena also serializes replies, so ordinary paired self-play does not recreate the frequency of these situations on a network.

## Isolated adapter

Use `evaluations.v2menu.MenuSeat(board)` in an isolated harness with the coordinate-format public board. Call `decide(view, hero, events, allow_offers=...)` with one filtered seat's state and contiguous filtered events. The standard arena, ladder and browser do not import this class. Merely selecting Core as a policy in the existing adapter does not activate the wider list.

The seat uses Core only once for the live comparison. It passes the original acceptances, all outstanding counters and one decline action in a single list. It reverses counter terms into the active player's payment direction. Identical terms with the same supplier share a single choice, preferring a direct acceptance. The result maps back to the exact live ID and partner. It never tries to execute this wider list in the practice engine. Non-confirmation prompts use the existing bridge.

When new offers are disabled and Core declines every price, the adapter requests a regular turn action with bidding disabled. This clears the standing prices in one server request. A winning counter still has priority. With normal time remaining it preserves the original one-at-a-time cancel or reject behavior.

Run `python -m unittest tests.test_v2menu` using the [ladder environment](OPENHEX_RESULTS.md). Four tests exercise price selection and privacy without the server checkout. Three additional tests exercise actual filtered states, event conversion, execution and closure with the pinned reference engine. All seven passed.

A synthetic timing check used 100 fresh decisions on the same early-game snapshot, with one original and 39 affordable counters. Blue offered all nonempty ore, brick and wheat bundles in lexicographic count order from zero to three of each, stopping at 39. Each asked for one wood. The median and p95 were 0.63 and 1.25 ms with the existing adapter and 1.35 and 4.71 ms with the broader list. This excludes network latency and expensive late-game proofs. OpenHex sets no offer count bound, so these timings cannot establish a worst case.

## Remaining operational risks

- The [ladder configuration](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/config.py) specifies 60 seconds per move and three consecutive timeout strikes. [Trade actions preserve the deadline](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/services/game_manager.py#L297-L312). The [existing client](../evaluations/hexbridge/ladder.py) can wait four seconds for each original. Twelve waits alone consume 48 seconds. Counters do not increment its count of direct answers. The client disables new active bids below 15 seconds and can substitute a pass below 12 seconds. Those checks do not reserve the time for all network requests, retries or clock skew. A final recheck before submitting and a measured request budget remain advisable.
- A rival can change an answer after the state refresh. A failed confirmation requires a fresh authoritative state, and no price selection guarantees execution. The client already refreshes after failed actions and checks for changed trade state after fetching events. A large set of simultaneous changes can keep forcing refreshes.
- The [seat filter](https://github.com/bovard/open-hex/blob/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/services/hidden_info.py) hides opposing resources, development identities, uninvolved thefts and future rolls. Menu selection reads the active hand and public commitments. It does not check a supplier's invented placeholder cards. Core reconstructs resources from filtered events. Missing or incompatible evidence disables its posterior-dependent threat adjustment and can revert pricing to Auction. The projected history retains only one reply per latest original, so it can miss negotiation evidence even when the live prices themselves are correct.
- A displaced seat's buildings remain on the board while its income and turns stop. The bridge still constructs four players and some search estimates may count those buildings or future turns. The menu excludes departed suppliers. It does not repair the wider simulator. The existing bridge also represents bank payments one resource at a time, even though OpenHex allows bundled exchanges. Historical bank purchases can therefore appear as several records in the practice history.
- The reference repository HEAD matched the pinned commit `ae15139add42f618cdf32b612b25602cb6470735` at review. I did not independently verify the hosted deployment revision. The immediate next validation is to replay delayed and withdrawn answers under a simulated clock, logging the final wire choice and remaining time.

## Clock harness integration

The opt-in `--handoff` flag in [v2clock](../evaluations/v2clock.py) installs `MenuSeat` for the measured seat and uses the requested Auction or Sites policy for its decisions. The other three seats use the original adapter. When the clock declines permission for another proposal, the bot can still confirm an attractive current offer. If it declines all prices, the adapter returns one regular action with bidding disabled. A trade action other than confirmation in this situation fails the harness immediately. The ranked client remains unchanged.

Two further reference-engine tests exercise the combination with both Auction and Sites. One preserves a useful ore counter despite simultaneous acceptance of an inferior original. The second returns a regular end-turn action with three detached counters still open, and the engine closes them all. The nine menu tests passed. See [the clock report](V2_CLOCK.md) for the stress assumptions and limits.
