# Auction V2 development card experiment

The challenger in `evaluations.goal_v2dev.Candidate` tests one idea. When a valuable Monopoly is already available, can a single trade before playing it increase what the bot can build this turn? Auction remains the baseline and the offline bot is unchanged.

## Timing in the public replays

I used the pinned [top-four sample](OPENHEX_COMPETITION.md) from December 23, 2026 at 00:41 UTC. Excluding two departures and one aborted game left 97 games. I counted only the sampled leader's actions in each game. All 36 Monopoly plays occurred after rolling. Twenty occurred on the first own turn after purchase. Larger collections did not distinguish winners in this sample.

| Sampled leader | Games | Bought | Played | Median cards taken | Played next own turn | Built a city or settlement later that turn | Bought a development card later that turn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Wins | 30 | 21 | 21 | 5 | 11 | 14 | 13 |
| Losses | 67 | 19 | 15 | 8 | 9 | 11 | 6 |

The last four columns describe plays, so one game can contribute twice. Four cards remained unused in losses. A game can end before a newly purchased card is playable. Turn length, opposition, choice of strategy and luck all confound the comparison.

In [Quo's win on roll 50](https://openhex.io/games/57962317b70b4bb7), Orange gave White two ore for one sheep. Orange then took seven ore, bought wheat at the bank and upgraded. This was the only one of 36 plays where the leader had already sold the named resource that turn. On another 23 occasions the player held at least one copy and a different resource was in another hand. That is an upper bound on candidate opportunities. It says nothing about an opponent's willingness to trade or whether the deal would fund anything useful.

In [daddy-o-0.9's loss on roll 29](https://openhex.io/games/319ab9757f6f4561), Blue held five brick, a sheep and an ore. Blue took ten brick, used four 3-for-1 bank trades and paid for a settlement and a draw. Orange held the only wheat outside the bank. The candidate's pricing function proposes three brick for wheat before the Monopoly. If accepted, Blue would still have 15 brick after collection. Five bank exchanges could then supply the two wheat and three ore needed for a city and a draw. Without the trade that alternative falls one card short. Orange might decline, and the settlement could still be better.

In [puffer-4p-v4s's loss on roll 63](https://openhex.io/games/d90242551912434f), Blue took ten brick, built two roads and earned no award on that turn. Blue had no brick to offer before the play. The new sequence cannot help there. Future work should separately compare the productive value of road routes and the next roll's range of collections.

## Decision and continuation

- Calculate the opponents' combined resource stock from the public bank and our own hand. Consider an original offer only after rolling, below eight actual points, with a playable Monopoly, before any other original offer and while the bridge permits proposals.
- Estimate purchase combinations at current exchange rates and bank stock. Check up to two cities, one reachable settlement and three development draws, capping the total at four purchases. A package scores 1.55 per city, 1.40 per settlement and 0.84 per draw, divided by the square of one plus the number of resources still missing after exchanges.
- Require a haul of at least three cards, a score increase of at least 0.60 without a sale and a further 0.10 from acquiring a single different card. Rank by the haul's score increase plus half the sale's increment. Offer up to three copies of the target for one missing input. Preserve Auction's target if it already chose Monopoly. Never interrupt an award play or a settlement placement.
- Reconstruct the price at each decision from turn history. Confirm only matching terms. If multiple seats accept, take the input from the one with the most public points. After a decline or cancellation play the planned Monopoly without another bid. After a confirmed sale, recover the cards immediately even if the bridge has switched off new offers.
- After the sale and collection, if Auction wants another bid or would pass while a package is funded, use a legal bank exchange or make a purchase. Recompute after each step. This continuation also applies if an ordinary sale of the same resource immediately preceded Monopoly.

## Counterfactual check

On [game 13, roll 21](https://openhex.io/games/d59a0f00d5b743ed), Red really sold six ore in two deals before collecting 13 ore. See the [recorded conversion](OPENHEX_CONVERSION.md) for the actual sequence. In the local variant Red starts with six ore, five sheep and two wheat. The candidate offers three ore for one wheat. In a local replay probe the Auction policy accepted as Blue. Red confirmed and collected ten ore. Relative to an immediate play the net effect was one extra wheat.

| Red's resources after collection | Sheep | Wheat | Ore | Shortfall for two cities plus one draw |
| --- | ---: | ---: | ---: | ---: |
| Immediate Monopoly | 5 | 2 | 13 | 1 |
| Accepted sale and Monopoly | 5 | 3 | 13 | 0 |

The local engine accepted two upgrades, two 4-for-1 bank exchanges for wheat and a development purchase. The initial prototype resumed bargaining immediately after the first city. Adding the continuation removed all intervening offers before these purchases. This verifies the economic opportunity under a simulated acceptance. It does not establish a different winner.

## Reproduction and limitations

Use the ladder engine environment and run `python -m unittest tests.test_v2dev`. The eight tests check both economic examples, an accepted and a rejected offer, exact payment, hidden-resource redistribution, the pre-roll and ownership guards, cutoff behavior and funded purchases across fresh policy instances. The proposal helper took approximately 0.12 ms median and 0.18 ms at the 95th percentile in 200 repeated calls on the game 13 fixture. This excludes Auction's own search and network latency.

To reproduce the replay counts, follow the pinned manifest in [the sample notes](OPENHEX_COMPETITION.md). Reconstruct inventories from public grants, payouts, discards and purchases, settle both sides of executed trades, and apply thefts and Monopoly transfers. Count each player's rolls separately and match Monopoly purchases to plays in purchase order. At each play record the named resource in the active hand, the total collected and the sum previously transferred to others on the same turn. Follow builds and purchases until the next turn end. The historical audit can observe completed-game transfers. The policy only reads public state and the acting player's own cards.

The candidate does not learn a supplier's response model, optimize multiple sales, evaluate betrayal's future bargaining cost or plan new-port access. Late interventions are deliberately narrow. The package scores are hypotheses. Only matched games against diverse opponents can establish a strength gain.
