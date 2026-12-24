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

In the first three games after discovery, the alternative screen flagged 2 of 19 outgoing counters. In [game nine](https://openhex.io/games/7a90a76712434467), counter 179 never closed. Counter 53 sold one wheat for two sheep, bringing us to four sheep. Its estimated gain fell from 0.381 to 0.031. Removing the sale would preserve the settlement on 24 under the later observed payments and leave seven cards at roll 26, avoiding four discards. These decisions preceded the power interruption. No game result is attributed to them.
