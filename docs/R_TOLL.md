# Charge for port conversions in counteroffers

[Toll](../evaluations/goal_rtoll.py) tests one source of expensive resales. Frozen Auction V2 gives a bank-funded purchase the same readiness score as a directly affordable purchase, then credits the whole hand at 0.095 per card. Four wood can make a development card appear ready even though three net cards must disappear at the bank to obtain the missing ore.

For a project, first reserve the ingredients already in hand. Count the missing ingredients the bank can supply. For each useful conversion, starting with the cheapest feasible port, subtract 0.095 times the number of net cards consumed. Apply the original shortage discount to the adjusted project score. Use the existing counteroffer hurdle with the active player’s visible score.

The candidate can replace an otherwise selected off-turn counteroffer with a rejection. It leaves confirmations, incoming direct acceptances, ordinary asking prices, tactical search, offline players and ranked registration unchanged. It does not try a second counteroffer when the first fails.

## Public game evidence

In [game six](https://openhex.io/games/5a1305c596994a72) our counter 195 offered the last brick to Blue for a fourth wood. The original evaluation treated us as one four-for-one exchange away from a ready development purchase without charging for the exchange. Accounting for the conversion lowers the estimated gain from 0.546 to 0.183. Blue had nine visible points and the existing counter hurdle was 0.47. Toll also declines counter 203, whose gain fell from 0.140 to 0.053 against a hurdle of 0.11. It keeps counters 155 and 199 at their recorded prompts. Changing one decision could prevent later prompts from arising.

## Counterfactual labels

I replayed 855 counter proposals from 200 frozen games using seat-filtered prefixes. The alternative screen flagged 103. Fifty of them eventually executed. Using the [first-dependency rule](R_RETENTION.md), those fifty funded eight purchases directly, eight bank exchanges and two resales before any other dependency. Ten encountered a discard first. The remaining 339 completed counters funded 144 direct purchases, twenty bank exchanges and 59 resales, with twelve reaching discard first.

The fifty flagged transactions gained 43 net cards, so declining them could sacrifice real value. A recorded direct purchase is only one route to improved winning chances. These labels motivated a separate matched trial.

Four unit tests check the cheapest conversion, resource preservation, bank shortage, small-hand consistency, the fourth-wood example and the counter-only action boundary. The frozen source hash starts with `cced28830b17`.

## Follow-up games

In games seven through twelve, the alternative screen flagged four of 29 outgoing counters. Three executed. In [game nine](https://openhex.io/games/7a90a76712434467), counter 179 never closed. Counter 53 sold one wheat for two sheep, bringing us to four sheep. Its estimated gain fell from 0.381 to 0.031. Removing the sale would preserve the settlement on 24 under the later observed payments and leave seven cards at roll 26, avoiding four discards. These decisions preceded the power interruption. No game result is attributed to them.

In [game eleven](https://openhex.io/games/d311262fb9cc49f1), counter 46 sold a sheep for two wheat and pushed a seven-card hand to eight. The next roll forced four discards. In [game twelve](https://openhex.io/games/89aa9421916846ce), declining counter 204 would have left us one wheat short of the development card after the recorded bank payments. The [inventory review](R_RETENTION.md) gives the full sequences.

Among the fifty flagged historical transactions, seven returned a single card, thirty returned two of the same type and thirteen returned two different types. The first subsequent dependency was a direct purchase in zero, three and five cases respectively. Combining the first two groups therefore catches seven of the ten first-discard cases while losing three of the eight first-purchase cases. These subdivisions are exploratory and contain very few outcomes.

Games thirteen through fifteen added eight outgoing counters. None closed and none crossed Toll’s adjusted hurdle from above. Two separate [seven-card mistakes](R_RETENTION.md) came from accepting another player’s terms, outside the outgoing-counter decision.

## Matched pilot

**Keep frozen Auction V2.** Toll won 76 of 192 games against 78 for the frozen control. Three boards became wins and five became losses. The difference was −1.04 percentage points with a paired 95% bootstrap interval of −4.17 to +2.08 points and a two-sided exact McNemar p-value of 0.727. The available evidence does not support promotion.

| 64 games per field | Frozen wins | Toll wins | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| Normal | 25 | 22 | 0 | 3 |
| Mixed | 24 | 24 | 0 | 0 |
| Transfer | 29 | 30 | 3 | 2 |

The number of outgoing counters fell from 3.11 to 2.77 per game. Own-turn deals fell from 11.72 to 11.47, a paired difference of −0.26 with an approximate 95% interval of −0.44 to −0.07. Net cards from trading declined from 6.24 to 6.01 per game. Other-turn deals stayed almost unchanged at 4.72 and 4.71. This experiment altered an off-turn decision and measured all subsequent events, so later effects can reflect changes in the game state and rival behavior. The candidate’s mean per-game hero p95 was 43.75 ms and the maximum observed decision took 479.45 ms.

The pilot used archived controls on 2911000–2911127, alternating four Normal and four Mixed games, and 3010200–3010263 for Transfer. Seats rotated every game. The first board from each field reproduced the control’s outcome, actions, market counts and search statistics. These seeds are disjoint from the [Quote pilot](R_QUOTE.md), which describes the matched streams and bootstrap procedure.

I replayed all eight changed win outcomes in both arms. All sixteen runs reproduced the archived winner, hero, turns, action counts, market totals, hero moves and search statistics. The first economic difference in each case involved a deal with our seat. On five boards the first altered response declined a counter for two identical cards. Those boards accounted for one win gained and four wins lost. Mixed pairs accounted for two gained and one lost. This small post-hoc split weakens the case for a stricter single-resource filter. It does not isolate an effect for any one deal because later decisions can also change.

Games sixteen through eighteen added fifteen outgoing counters. Six were flagged, including two that closed. Game sixteen counter 305 was unused within the review window. Game eighteen counter 170 acquired a brick and a wheat for wood. The second road on roll 19 depended on that brick.
