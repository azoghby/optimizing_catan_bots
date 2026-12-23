# Auction V2 Army and production experiment

`evaluations.goal_v2engine.Candidate` is an independent Auction subclass. It changes how the bot funds early purchases, starts the Knight clock and exits an Army race. It does not use the Monopoly challenger, alter the offline modes or change the original Auction.

## What leaders did

I reused the [pinned four-player sample](OPENHEX_COMPETITION.md) of 97 completed games with no departures. Each observation is the sampled leader's seat. I split the games at three development purchases in the table's first 32 rolls, approximately eight turns per seat. Timing is measured in rolls across the table, including the active player's roll. A Knight played before rolling belongs to the upcoming turn.

| Development cards bought by roll 32 | Seats | Finished holding Army | Won | Opening ore + wheat pips | Opening wood + brick pips |
| --- | ---: | ---: | ---: | ---: | ---: |
| None | 22 | 1 | 10 | 6.32 | 10.95 |
| One or two | 52 | 13 | 12 | 8.35 | 7.23 |
| At least three | 23 | 12 | 8 | 10.39 | 5.52 |

**Winning Army was insufficient.** Eight of the 12 fast buyers who finished with Army lost the game. The eight fast buyers who won averaged 1.88 additional settlements or city upgrades by roll 24. The 15 who lost averaged 1.07. The no-purchase group had considerably more wood and brick production. Forcing all openings onto an Army path would discard a strong alternative.

The four leaders played 188 of 243 Knights before rolling. Across 24 public replays for the historical Expert profile, including [its first game](https://openhex.io/games/3218543055a24830), our seat played 18 of 36 before rolling. Those games span different historical revisions. **Auction itself already played six of seven Knights before rolling** in its four most recent public games. The historical comparison alone is weak evidence for a timing change. In the 768-game R20 local Auction archive the policy already averaged 5.05 development purchases and 2.53 Knights played per game, so the experimental target is **timing and financing**, not total card volume.

- [daddy-o-0.9 as White](https://openhex.io/games/ba7e80c2324c4ed7) added a settlement on roll 6, bought cards on 10, 14, 18 and 22, took Army and upgraded on 30, then upgraded again on 38. On roll 18 White had five sheep and one ore. No opponent held wheat. Exchanging four sheep at the bank made the third purchase possible. The regression reconstructs this economy and tests the bank action and subsequent draw separately.
- [Quo as White](https://openhex.io/games/7c1c7e1298ef40be) reached a first city on roll 4 and a second on 12. A domestic deal on 16 supplied sheep, an ore conversion on 20 supplied another sheep, and the third Knight took Army on 36. White won on 44.
- [Quo as Blue](https://openhex.io/games/78969d8eef2a4183) bought five cards by roll 25, captured Army on 25 and played a fifth Knight on 33. Blue still lost on 63 without building a city. An early Army lead alone should not keep the bot spending on defense.

These are observations of board selection, draws, luck and opponent behavior. The cutoffs and weights below are experimental hypotheses. The table is descriptive and does not estimate the treatment effect of switching a bot's strategy.

## How the challenger decides

1. **Reassess before each action.** Count played and held Knights separately. Beating the current holder requires one more Knight than its record. Use a five-purchase budget with at least 11 production pips across ore, wheat and sheep or at least two Knights already played or held. Otherwise use three. Purchases already made count against this budget, including cards that turned out to be victory points or non-Knight actions.
2. **Check the competition.** Estimate the chance of drawing enough Knights without replacement from the unseen pool. For each rival, estimate whether its unknown hand could reach the current target within the number of turns before our claim. Use the strongest such probability to blend the ordinary target and a target one Knight higher. This is an approximation which ignores later rival purchases and correlation between our cards and rivals' cards. Opponent identities, actual hidden points, development card types and draw order remain inaccessible to the policy.
3. **Start the clock.** When the race is live and theft is possible, play an eligible Knight before rolling. Preserve the option of a large Monopoly, Year of Plenty or Road Building unless the Knight immediately claims the award. Eligibility comes from legal actions, so a newly bought Knight cannot advance the race that turn.
4. **Finance the route.** Reprice profitable bids, responses and confirmations using the same project list. Price a first reachable third site, including a road when required. Keep a stronger weight on upgrades than on a draw. Consider direct trades for one missing resource using surplus only, with at most two distinct opening prices on the turn. Skip extra proposals under the bridge's deadline cutoff. Prefer the bank if no one can supply the missing input. The baseline can still make ordinary offers later in the turn.
5. **Pivot.** Stop the extra purchase pressure when enough Knights are already in hand. Return to Auction on capturing Army, exhausting the purchase budget, reaching seven actual points, seeing a rival at eight public points, facing an implausible time horizon or falling below 20% estimated Knight supply. The normal policy can still buy cards for other reasons or play a necessary defense.

## Validation

Run `python -m unittest tests.test_v2engine` with the ladder engine and evaluation environment. Twelve tests exercise a recorded purchase sequence, first expansion, city priority, legal Knight timing, rival pressure, hidden substitutions, budget and leader pivots, financing offers, rejected prices and the no-offer deadline. The roll 18 fixture reconstructs the network, prices, inventory and public development counts. It uses a synthetic map for geometry and placeholder opponent development types. The funding test substitutes a pass for the base decision to isolate the new payment logic. With all original cards playable, Auction and the challenger can instead choose the Knight first. A separate test runs both policies without substituting a decision. Given the same synthetic hand hypotheses, Auction asks for one brick and one wheat in exchange for one wood. The challenger asks for just the missing wheat to finance a draw. This demonstrates a difference in prices. Whether that concession increases wins depends on the responses.

To reproduce the archive split, use the manifest and filters in [the competition audit](OPENHEX_COMPETITION.md). For each sampled bot ID, locate its seat and increment a global counter on every `diceRolled` event. Count that seat's `devCardBought` events through 32 and its `cityBuilt` and `settlementBuilt` events through 24. Read the last `largestArmyAwarded` owner, compare the winner ID, and group the seat's opening totals from the audit. For Knight timing, clear the roll flag on each `turnEnded` and set it on `diceRolled`.

Key risks include giving up a valuable port or expansion to fund a draw, exposing Army too early and leaving the new ports gained mid-turn out of the funding calculation. A full paired trial must compare win rate, time to the first expansion, early card purchases, offers and latency, with held-out boards and multiple opponent fields.

## Small matched behavior check

I ran 36 local four-player games through the OpenHex reference engine, with 12 boards per policy. The first prototype had a static Army target, no dedicated one-road settlement price and no extra market check before an expensive bank payment. The revised candidate above includes those three changes. Each policy played seeds 2464100 through 2464111, rotating the hero through seats zero to three. The middle four games used mixed opponents. The other eight used Normal. All games used the bridge's matched dice, theft and deck streams. I reused the same Auction controls for both comparisons.

| Per hero game unless marked | Auction | First prototype | Revised engine |
| --- | ---: | ---: | ---: |
| Wins out of 12 | 3 | 2 | 1 |
| Army observed at last hero decision, out of 12 | 6 | 8 | 9 |
| Draws by roll 32 | 2.75 | 3.92 | 3.83 |
| Cities built by roll 32 | 0.25 | 0.25 | 0.50 |
| New settlements by roll 32 | 1.00 | 0.67 | 0.83 |
| Total development cards purchased | 6.00 | 7.33 | 6.92 |
| Total city upgrades | 1.25 | 1.33 | 0.67 |
| Total new settlements | 1.83 | 1.42 | 2.00 |
| Offers | 142.25 | 143.75 | 139.58 |
| Mean of game-level hero p95, ms | 53.65 | 58.17 | 48.37 |

The Army snapshot is taken immediately before the last hero action. The award can still change before the game ends. To reproduce the timing counters, instrument the hero's `decide` in `evaluations.hexbridge.local.run`, recording purchases, upgrades and placements after setup while `state.num_turns <= 32`. Record the Army holder via `get_largest_army` at each hero decision and retain the last observation. The latency figures include variable host contention. Fixed streams do not prevent policy-dependent changes in when a stream is consumed.

**Keep this strategy experimental.** Relative to Auction the revised policy lost two previously won boards, gained none and retained one win. The exact two-sided paired sign test on the two discordant boards gives p = 0.50. These are development boards reused during iteration. They support no claim about out-of-sample win rate. The policy moved early purchases and Army ownership in the desired direction. Later city upgrades fell enough to motivate a separate test of saving for the second city after securing the third Knight. Increasing Army pressure again without measuring production and the remaining route to ten would risk optimizing the wrong outcome.
