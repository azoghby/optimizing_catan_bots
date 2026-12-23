# Auction V2 search routing

**Experiment** `evaluations.goal_v2route.Candidate` compares the exact Auction price against concrete alternatives and emits the selected move directly. This policy is separate from offline and ranked defaults.

## Why test the final action?

The [routing audit](V2_AUDIT.md#the-search-and-the-final-move) found that Auction replaced 68 of 112 moves after search, including 51 of 53 selected offers. A pass or bank exchange can turn into a proposal too. A search log showing a preferred bank price therefore says little about the action that reached the table.

The alternative [value and depth experiments](V2_VALUE.md#alternative-moves-played-through-to-a-winner) did not improve the archived continuation results. This candidate keeps Auction's four paired sampled worlds, one-round horizon, quick rollout, leaf evaluator and selection margin.

## Decision flow

1. After rolling, run the usual board heuristic. Keep point purchases and tactical card plays. Protect eight-point road and payment decisions. Outside the four-to-eight-point window delegate to Auction.
2. Generate the actual Auction bid from the same filtered supplier posterior, proposal history, price ranking and cap as the ordinary market policy. A synthetic offer from the board heuristic cannot enter search. With no supplier-backed price, an intended offer falls back to passing. Disabled bidding stays disabled.
3. Start with the move Auction would send without a search override. Include its actual price as a possible alternative to a draw or road and preserve a planned legal bank payment. Fill remaining slots from ordinary representative builds, bank exchanges and passing. Compare at most three distinct actions. Skip a bare price versus pass if no purchase or planned bank payment is available.
4. Search only before the first own post-roll action, plus at most once immediately after a confirmed trade or first city or settlement purchase. Earlier proposals and cancellations may precede that material change, but another purchase, payment or card play closes the window. A rejection alone cannot reopen it. The public action sequence reconstructs these windows for a fresh seat. Set class attribute `followup = False` to isolate the first window.
5. Discard an unfinished paired world. Fewer than two complete pairs leaves the routed default in place. The original decision deadline includes heuristic and bid generation. A zero budget delegates to Auction. Return the selected action directly and record its index in `last_search`. No further policy layer substitutes another price.

The simulation still approximates counterparties, limits the number of bids and can omit follow-up negotiations that actual Auction would make. Current rollouts use the existing fast confirmation heuristic. The change does not fix the separate [missed win on confirmation](V2_AUDIT.md#a-reproducible-missed-win). The outer live client can still suppress an offer near its own deadline.

## Checks

Run `python -m unittest tests.test_v2route tests.test_goal_fastsearch tests.test_goal_opposition` in the [development environment](OPENHEX.md#run-a-local-check). All 21 tests passed. Seven new tests cover exact trade terms, selected bank and pass branches, a draw versus an actual offer, disabled bidding, reconstruction after confirmation, partial comparisons, and invariance under a changed hidden deck and rival ownership at fixed public observations.

Four local reference games used matched streams on seeds 433214–433217, seats zero through three respectively, against Normal. All 23 comparisons completed four paired worlds and returned the exact action selected by search. Nine were second windows. Of 22 menus containing a real bid, 18 selected it. Total time inside comparison was 1.718 seconds and the slowest comparison took 165 ms on a shared host. No search changed its routed default. The three wins out of four therefore provide no evidence that routing improved strength. Paired full games and an equal-budget first-window comparison are needed before promotion.
