# Auction V2 early growth reserve

**Research candidate** `evaluations.goal_v2growth.Candidate`. The experiment asks when a draw or an incoming exchange delays the first city or a productive third settlement. Existing opening, ordinary bidding, confirmation and play after five actual points stay with Auction.

## What the historical games suggest

I reconstructed the acting player's hand before purchases from the public events in Auction's four ranked games. I included both sides of executed exchanges, setup payouts, production, builds, steals, discards, Monopoly and Year of Plenty. A later win or draw result never enters a decision.

* In [game 21](https://openhex.io/games/e94fbf6db5cc42be), Blue upgraded on roll 8, before its first development purchase on 20. The city and a road were affordable together. The candidate leaves that line alone.
* In [game 22](https://openhex.io/games/748a56c8ec264b2e), White spent the only ore and wheat on a draw on roll 4. It then traded brick and sheep for wood, built a road and ended empty. The city came on 28. Its start had nine brick pips, eight wheat pips, only two ore pips and no wood.
* In [game 23](https://openhex.io/games/bb3132e5be404f5f), Red opened with 11 wheat pips and a wheat port. On rolls 5 and 13 it held three wheat and one sheep, sold two wheat for ore and drew a card. It bought again on 21. All three turns ended empty. The first city arrived on 33 and the first expansion on 73. Yet the paired production forecast before each port exchange estimated just 0.26 discounted extra cards from saving, below the 0.48 threshold after one quiet turn. The long delay by itself does not establish a bad purchase.
* In [game 24](https://openhex.io/games/b2758fa9e9094621), White also drew on 4 but settled on 12 and upgraded on 24. Its opening supplied all five resources. Always reserving ore and wheat would miss some productive early lines.

## Decision change

Auction normally skips its bid generator if the base policy chooses to buy a development card. The challenger checks that purchase and single bank payments that turn an unaffordable draw into an affordable one. It also checks off-turn offers Auction would otherwise accept. It never withdraws an already accepted price on our turn.

1. Identify the best first upgrade and any legal third settlement now or one paid road away. Require at least six marginal pips, discounting currently blocked tiles by half. Price the whole corridor, including its road when needed.
2. Before a draw, try an equal-count exchange that funds a city or directly reachable settlement immediately. Reserve all construction inputs, require enough inferred supply in a single opposing hand in at least half that seat's sampled worlds, and demand a positive margin under Auction's confirmation policy. Only the first two proposal slots are eligible. Respect disabled offers and do not repeat a price.
3. Compare retaining the hand against drawing or completing the proposed off-turn sale. Use 512 common fair-dice sequences from the existing [production simulator](../bots/v18_plan.py) through the next two own build opportunities. For a responder the first horizon depends on seat order. Use actual port ratios and integer sales. Treat a forced discard before the first funded project as a failed plan. Credit only the first funded project on each path and discount the second round's additional production by half.
4. Hold or reject only if the estimated discounted additional production exceeds 0.35 cards plus 0.13 per completed own turn since a draw, settlement or city. After three such turns, stop saving. The decision reconstructs elapsed turns from public history so recreating a player does not restart the clock. Release earlier at the discard limit, when a card play is available on our turn, when we have at least two played or held Knights in total, or when a rival shows seven points.

The payout forecast assumes current robber placement and adequate future import stock. Other seats can take sites, negotiate, steal and change the board. The projected income difference is a heuristic, not a win estimate. A forced discard may leave a route intact in real play. The reserve can also miss the value of a particular development draw. Keep the policy separate until matched full-game results justify promotion.

## Local checks

Use `python -m unittest tests.test_v2growth tests.test_goal_opposition tests.test_v18_plan` in the [development environment](OPENHEX.md#run-a-local-check). The tests cover delayed release with recreated players, off-turn trades, seat order, port payment, discard timing, immediate supplier availability and expansion costs.

All 22 tests passed including nine specific to this policy. The hidden-information test changes actual ownership while preserving public hand counts, bank stock and the inferred distribution. Two sellers with one ore each cannot fill a two-ore request.

The initial purchase-only smoke test changed three of 90 draw or bank decisions across eight local Normal-field games (seeds 432292–432299), with two holds and one proposal. After adding off-turn protection, four different local games (432310–432313) completed legally. None of their 90 checked decisions differed from Auction, so the three wins in those four games provide no evidence of improvement. These checks used matched random streams with the tested seat rotating from seat zero. No ranked games were entered.
