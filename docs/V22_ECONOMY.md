# V22 opening and market experiments

## Opening choices

The four-player draft starts from the existing land score, including seat order, ports and opening resources. For a first settlement, each projected return pick is paired with the proposed site. The bot subtracts production from the single highest-producing hex across both sites, counting both buildings if they share a tile. It gives a small bonus for remaining income, averaging the mean and worst projected result. On the return pick the first site is known. This stress test estimates exposure to a single robber placement, without predicting how often opponents will block it.

For each starting road the bot scores the best site available one additional road away in each draft scenario. It values access to missing production and useful ports. A fallback destination can still earn credit when another player takes the preferred site. Draft projections are cached only during the choice.

## Negotiation

The bot estimates its share of production for the card it would sell. It adds one pip to the denominator to discount weak supply. Each distinct rival requesting the resource over the last two rounds adds 20% to the numerator. Each copy outside the bank and the bot's own hand adds 0.35 to a divisor starting at one. Repeated requests from the same seat count once. The bot cannot see how those outside cards are divided.

The default bargaining threshold is 0.68, reduced by 0.08 for road materials on a road plan or development materials on a development plan. Above the threshold the bot can make two adjustments.

- When offering two identical cards for one, try one for one first. Allow concessions after bidding this turn or making the same one-for-one bid last turn.
- When inclined to accept a one-for-one offer, consider asking for two instead. The estimated confirmation probability, bargaining strength and proposer's visible lead determine whether to try. Keep the original acceptance if it newly funds a city, settlement or development card, including bank exchanges. Also keep it if public inventory rules out the premium or the buyer has a matching two-for-one port with stock in the bank.

Existing rejections and confirmations stand. Within four points of winning, the bot keeps the underlying finish policy. Any replacement must pass engine validation. These thresholds are experimental. Public supply can rule out a counteroffer but cannot prove a specific player can afford it.

## Checks

Run `python -m unittest tests.test_v22_economy` in the project environment. An isolated smoke test applied both overlays to all four Normal seats with hybrid pricing on seeds 0 through 7. All eight games finished. The overlays changed five initial settlements, three starting roads, three acceptances and one outgoing offer. These checks demonstrate that the rules fire during play. A controlled seat-rotated comparison is needed to measure strength.
