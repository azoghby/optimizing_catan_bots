# Auction's second settlement

**Finding.** A pair of settlements on the same ore hex has one point of failure. Settlements on two different hexes that both pay on a six can produce a similar burst with less robber exposure. Auction's opening score pays a small bonus for new numbers and discounts repeated resources. It doesn't directly distinguish these two kinds of concentration.

## Evidence from the local Auction games

I reconstructed all 16 placements on each baseline board in `.local/ladder/r{20,21,22,23}/auction.jsonl`. These logs record outcomes and seeds, so the placements below are reconstructed rather than recorded moves. I regenerated each standard board with the reference engine, projected it through `Geometry`, and ran the unchanged Normal setup policy for each seat in snake order. The two reference-engine spot checks at seeds 2310000 and 2310002 matched all 16 placements. Replaying Auction's return-site scoring against these positions reproduced the reconstructed hero pick on all 1,920 boards. The other policies in these fields use the same setup decisions.

R20 and R21 supplied 1,088 discovery games starting at 2310000 and 2410000. R22 and R23 supplied 832 replication games starting at 2510000 and 2610000. The archived revisions were `1c273f8b`, `ea047322`, `9de18e66` and `b0c9e96c`. The comparison includes all four seats per game. The last column restricts the same comparison to the single Auction test seat per game.

| Condition vs all other seats | Discovery win rates | Replication win rates | Auction seat only, pooled |
| --- | --- | --- | --- |
| Both settlements touch one productive hex | 19.1% vs 26.1% | 18.3% vs 26.2% | 63/288 vs 462/1,632 |
| Three starting cards | 26.1% vs 17.6% | 25.9% vs 19.5% | 476/1,659 vs 49/261 |
| A roll pays on two distinct hexes | 28.3% vs 23.0% | 29.1% vs 22.6% | 221/729 vs 304/1,191 |

I fit one conditional logistic model per split with one winner per board. Controls included seat, test seat, their interactions with field, five resource pip totals, starting payout, roll coverage, resource market share, the number of legal one-road extensions from the two opening roads and access to an uncontested useful port. Market share sums the player's fraction of all opening pips in each resource. A port counts if no rival can also reach it with one road and it is generic or converts a resource yielding at least five pips. The model used a 0.1 ridge penalty on within-board standardized features with a 0.2 scale floor.

* At fixed production, each pip touching a hex with multiple settlements had log-odds coefficients −0.037 and −0.046. If our own settlements touched that same hex, both copies entered that count and the shared physical hex added a further −0.089 and −0.131 per pip. Additional setup cards had coefficients +0.392 and +0.289. Greater distinct roll coverage had coefficients −0.035 and −0.055.
* An exploratory follow-up separated overlapping our own first site from touching a hex already occupied by a rival at the time of the second pick. The latter was weak after adjustment. I left it out. The apparent independent advantages of extra road destinations and convenient ports also weakened on replication.
* These are associations. The Auction-only double-exposure gap narrowed in replication to 30/114 vs 207/718. All players on the same board interact, many features were examined and location can affect later expansion. Neither this analysis nor the candidate establishes that deliberately synchronizing production increases wins.

## Isolated experiment

`evaluations.goal_v2land.Candidate` inherits Auction. Only the second settlement in four-player games to ten changes. To Auction's usual score it adds 1.25 pip equivalents per starting card above or below three, subtracts 0.40 times each pip on a physical hex shared with the first home, and adds 0.24 times each pip on a separate hex matching a roll from the first home. Divide by 36 to match the usual income units. These are conservative hand-set weights. The candidate only uses the public board, with no access to the reconstructed futures or recorded results.

On the archived positions 195/1,088 and 148/832 test-seat picks changed. Within those 343 changes, the number sharing a physical hex fell from 150 to one, and the number starting with fewer than three cards fell from 108 to 25. Total production rose by 0.54 pips on average, but combined wheat and ore fell by 1.55 pips. That loss may slow down city and development-card play. Median decision time was about 22 ms in the local replay, with 95th percentiles of 31 and 34 ms. These measurements include the ordinary land model and vary under parallel load.

Run `python -m unittest tests.test_v2land` in the project development environment. The checks cover physical identity, deterministic public-only choice, the coast payout tradeoff, legal actions and delegation on other placements. Use fresh matched complete games for a promotion decision. Both archived splits informed this experiment and neither is a validation set for its win rate.
