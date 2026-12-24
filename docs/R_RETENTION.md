# Trade acquisition and retention audit

**The first five ranked games do not support removing one-for-two trades.** The two most costly speculative wood purchases sat below the discard threshold when made. In the high-profile sheep discard, skipping both purchases would still have forced five discards. A potentially stronger intervention was available several rolls after the first purchase.

## Method

Working from completed local replays, I tracked our own observable hand, robber transfers involving us, public production, costs, trades and bank stock. The decision model does not inspect opponent card identities, unseen development cards or later rolls. Later events enter only as outcome labels or explicit conditional scenarios.

For each deal that gained a net card, remove the exchange and replay subsequent recorded transfers against the alternative hand. Stop at the first unaffordable purchase, bank exchange or resale, at a forced loss that makes the paths incomparable, or at the next discard. A required payment establishes dependence given the later actions. It does not establish that the purchase was optimal. For a discard, compare the count required by the rules with and without that exchange. Do not assign physical identities to fungible cards. Overlapping attributions cannot be added together.

| Game | Net-positive trades | What the later actions tell us |
|---|---:|---|
| [1](https://openhex.io/games/48fa4adb44cb4c4c) | 0 | No discard. At roll 9 we could have exchanged four ore. Keeping it preserved the city plan. |
| [2](https://openhex.io/games/1146ff3a3114422a) | 2 | Counter 45 helped pay for a development card. Buying two wood for wheat in trade 64 raised the hand at roll 23 from a hypothetical seven to eight, triggering four discards. The later five-card discard followed a one-card turn ending and new production. |
| [3](https://openhex.io/games/843189652a1348ca) | 3 | Trade 100 funded a bank purchase and 179 a road. Selling one ore for two wood in 272 raised the roll-66 hand from seven to eight. Without it, sheep, five wheat and one ore would have avoided the four-card discard. The later theft of wood could no longer be replayed unchanged. |
| [4](https://openhex.io/games/7f327bb4b00c4b2d) | 3 | Neither sheep purchase alone changed the six-card discard count. Trade 118 later supported a development purchase. |
| [5](https://openhex.io/games/951efdae4ab24319) | 2 | Trade 17 helped fund a settlement. Trade 132 funded a later bank exchange. On roll 75 we lost four cards after ending our prior turn with one brick and receiving two consecutive four-card payouts. |

## Game four, roll 19

Trade 54 on roll 15 sold one wood for two sheep, creating a four-sheep bank lot. On roll 19 we ended with four sheep, two ore and two wood, facing a four-for-one bank with 16 wheat available. On roll 20 we received two more sheep and accepted trade 74, selling one ore for another two sheep. Roll 22 paid two more. On the seven we discarded five sheep and one wood. After stealing a brick, we exchanged four sheep for wheat, built a settlement and had one ore left.

The following ledger holds later payouts, the seven and the brick theft fixed. It preserves the observed settlement, allows different discards and changes the timing of the bank exchange. The unchosen branches are examples of feasible resource allocations. Other players could have acted differently, especially if we declined their trade.

| Decisions | Cards before seven | Forced discards | One feasible hand left after settlement |
|---|---:|---:|---|
| As played | 13 | 6 | One ore |
| Decline trade 74 | 12 | 6 | Empty |
| Omit both sheep trades | 11 | 5 | Empty |
| Buy wheat at roll 19 and keep trade 74 | 10 | 5 | One ore and one wood |
| Buy wheat at roll 19 and decline trade 74 | 9 | 4 | Two ore |

The last branch reaches the seven with two ore, two wood, four sheep and one wheat. Discard three sheep and one wood, then use the stolen brick to settle. The earlier bank exchange is the actionable difference. Missing the first sheep purchase also removes that specific option at roll 19.

## Broader check

The existing valuation adds 0.095 per card before a separate net-card bonus at confirmation. Three of the ten net-positive exchanges in these games paid one card to get two of the same resource with at most 0.025 improvement in estimated purchase value after removing the card-count term. Trades 64, 272 and 74 all reached a discard before any purchase needed their receipts. The cutoff was selected during this audit.

I checked direct one-for-two sales in the 200 archived [stress games](../evaluations/v2stress.py). Among 276 similarly weak duplicate receipts, 169 were required for a purchase, bank exchange or resale by the end of the following active turn. Only 36 reached discard before first use. The first 100 games contributed 78 early uses out of 132. The second hundred contributed 91 of 144. This check excludes off-turn acceptances and successful counters. Refusing every such pair would remove useful trades.

The traces contained 45 recorded turn endings at eight or more cards out of 3,112, and 36 of those hands had four or more of one resource. This puts a low ceiling on how often an end-of-turn bank hedge can help.

## Game six and trade chains

In [game six](https://openhex.io/games/5a1305c596994a72) four of our ten executed deals supplied a later resale before a purchase needed the receipts. Trades 69 and 71 exchanged wood for brick and then brick for two wood, earning a card. Trades 91 and 101 exchanged wood for brick and then brick and wheat for wood and sheep. Across the two trades the effective price was wheat for sheep. A resale can be useful arbitrage or a way around a missing market.

The more expensive sequence started on roll 50 with two ore, two wheat and three wood. Trade 188 sold one ore for brick. Our counter 195 sold the brick for wood on 51 and Blue built a road. On 52, our counter 199 sold the other ore for brick and sheep and White bought another development card. On 53, counter 203 sold the second brick for sheep and wood and Red built a road. After the two sheep payouts on rolls 53 and 54, we spent four sheep at the bank for another brick and built one road.

Without those four exchanges, fixed later production leaves two ore, two wheat, three wood and four sheep. Converting four sheep to ore pays for a city on 54 and leaves three wood. This is an inventory comparison, not a claim that opponents would have made the same moves or that we would have won. The two ore were held on 50. The subsequent favorable sheep rolls could not be known then.

Across all six games, 48 player trades executed with us. For each, remove the exchange and find the first later payment the alternative hand could not have funded by the end of our next full active turn. Nineteen were needed first for a direct purchase, one for the bank, seven for resale, and two encountered a forced loss. Nineteen had no identified dependency within the window. Four of the seven resales recovered some of the original payment type and three relayed it to a different resource. None exactly reversed the original terms.

The same rule found 469 resale dependencies in 3,488 trades in the 200 stress games. Only 16 were exact reversals. More than two thirds of the resales gained at least one net card across the linked trades. Counting every resale as a strategic error would misclassify many profitable chains.

### Price reversals and missed purchases

A separate check counts a reverse exchange even with enough spare stock to pay without the original receipt. This adds one exact price reversal, ore for sheep in game one trade 293 followed by sheep for ore in 302. There were four partial reversals in the six games. The equivalent stress-game check found 37 exact and 494 partial reversals among 3,488 executed trades, counting the first exchange overlapping both directions within the same window.

Across 39 windows with a player trade and a completed own turn, I tested whether omitting any subset of player exchanges exposed an additional purchase while preserving all recorded builds. Bank trades could be skipped or replaced and intervening costs had to remain payable. I excluded branches crossing ambiguous forced losses. This is a check on our feasible inventory under fixed external events. It does not assume opponents would accept the same subsequent offers.

* In game one on roll 61, five ore and three sheep before our bank exchange could buy wheat for four ore and then a development card. Instead we bought wood for four ore and sold the last ore for sheep.
* In game five on roll 40, without trades 132 and 139 both recorded roads still fit. We could have retained two ore, sheep and wheat, enough to buy a development card as well.

Game six’s final turn is a different problem. Even after the recorded road purchase we had four wood, two sheep and two wheat, with 19 ore in the bank and eight development cards in the deck. Four wood for ore could have funded another development purchase. A local reconstruction of that prompt selected a pass both with and without further proposals enabled. The missing purchase was therefore reproducible independently of a quote timeout. The reconstruction restores the public market, hand, bank and placement information needed for pricing. It does not recreate precise decision-clock state, road-length bookkeeping or every development timing flag.

### Experimental end-turn exchange

I tested an isolated pass replacement on the 200 archived stress boards. It considered legal bank conversions that took an eight-to-ten-card hand down to seven or fewer cards before the next four rolls. It estimated first-seven losses and purchase readiness across the fair-dice distribution on a fixed board, ignoring future trades and thefts. It favored lower variance and required at least one expected discard avoided. In local reconstructions it exchanged four sheep for wheat in game four and four wood for ore in game six. After that game-six exchange, the base policy selected a development card.

The heuristic changed 25 pass decisions across 19 games. Replaying all 19 from their original seeds yielded one previously lost win and three lost wins, for a net loss of two. This was a development screen on reused boards. The small sample does not establish harm. It provides no support for promotion, so the prototype remains outside the tracked policies.

## Games seven through nine

* [Game seven](https://openhex.io/games/5044832907f342a4), trades 147–149. We traded our last ore for two sheep. Blue played Monopoly immediately, taking all three sheep from us, then bought our last wheat with a brick. We bought wheat back with a brick on the next roll and sold wheat for brick and ore in 157. At the end of roll 37 we held four brick and three ore. Without exchange 148, the same later payments are possible with our inventory and leave three brick, three ore and one wheat. The 3:1 port can then supply the second wheat for a city. This example holds Blue’s subsequent behavior fixed and does not presume knowledge of its card before the reveal.
* [Game eight](https://openhex.io/games/cf012113a911409c), trade 65. We paid a brick for sheep. Retaining that brick could have funded a development purchase instead of a road, using a port. This is a choice of projects. It is not an additional build while preserving the road.
* [Game nine](https://openhex.io/games/7a90a76712434467), counter 53. We sold wheat for two sheep and held four sheep with two wood. The additional pair had not been needed by the next discard. Omitting this exchange permits the observed settlement on roll 24 and leaves seven cards before roll 26, avoiding four discards under the observed subsequent payouts, thefts and purchases. The [counter cost adjustment](R_TOLL.md) would decline 53 and keep counter 70, which supplied the necessary brick for that settlement.

## Two competing risks

A four-roll fixed-board estimate gives context for game six trades 188 and 199. I enumerated the public dice distribution, kept the current robber and ports fixed, and checked city funding at the end of four rolls. I ignored thefts, discards, later trades, purchases and changes in external bank demand. Under those assumptions, selling ore in 188 reduced the estimated chance of a funded city from 79.6% to 47.1%. Selling the second ore in 199 at its actual later prompt reduced it from 62.3% to 40.7%. Only 16 of 3,488 historical stress transfers started one card or less from a city, gave away wheat or ore, reduced that forecast by over 20 percentage points, funded no new settlement or development purchase and occurred below seven actual points. Six funded a later build. This is weak support for a blanket refusal.

Game seven also suggested a way to detect a seller preparing Monopoly. I counted executed original deals where an active player sold two identical cards for one, had an old development card and had not yet played one on that turn, with at least one Monopoly still unplayed. Of 87 such sales in the 103-game historical cohort, three sellers played Monopoly for the sold resource later that turn. The disjoint 60-game sample had one recovery in 35. The first nine ranked records had two in seven, including game seven trade 147. In every recovery, the estimated seller gain from the buyer’s visible information was nonpositive and at least nine cards of that type were outside the bank. These features were examined after observing the games. Six examples cannot calibrate a reliable refusal threshold.

## Games ten through twelve

* [Game ten](https://openhex.io/games/0a096a2245b64bb9), offer 46. On roll 13 we sold three wheat for a sheep, then played Monopoly and collected ten wheat. Two bank conversions supplied brick and ore. We built a road, settled and bought a development card, leaving an empty hand. The separate Monopoly pricing path is critical here. The standard closing test would have considered three wheat for a sheep too expensive.
* [Game eleven](https://openhex.io/games/d311262fb9cc49f1), counter 46. On roll 15 we sold a sheep for two wheat. A seven on roll 16 forced us to discard three wheat and one wood. Without this trade our original seven cards already covered the development card bought that turn. We would have avoided all four discards, at the cost of forgoing one net card from the sale.
* [Game twelve](https://openhex.io/games/89aa9421916846ce), counter 204. On roll 50 we sold ore to an eight-point opponent for wood and wheat. After another ore sale and two rolls, we used four of five wheat for brick and the last wheat in a development purchase on roll 52. Removing 204 while keeping those payments fixed breaks that purchase. The same turn also saw a productive resale. In trades 213 and 218, wood became ore and sheep, then the sheep became ore and wood. We regained the wood and added two ore. Aggregate resale counts alone would obscure this benefit.

## Crossing seven cards in games thirteen through fifteen

Two consecutive games exposed an ambiguity in how we score a city one ingredient away. We held exactly two ore, two wheat and three wood or brick in both cases. We traded a wheat for ore and one more wood or brick. The evaluator still saw a one-card gap and assigned the entire 0.095 hand-value increase to the extra card. In both positions the missing wheat was harder to replace than the missing ore.

* [Game thirteen](https://openhex.io/games/3dcba6e072c14820), trade 73. We accepted an offer on roll 33, then discarded two ore and two wood on roll 35. With the original seven cards, the later ore-for-sheep trade and settlement are still affordable. Our four-roll city funding estimate fell from 81.0% to 53.3% at the trade.
* [Game fourteen](https://openhex.io/games/5e764f9d6fe5419b), trade 35. We accepted a counteroffer on roll 13, then discarded three brick and a wood on roll 14. Keeping the original seven cards lets us build the same city on roll 17 after the two recorded ore payouts. Estimated four-roll city funding fell from 68.7% to 30.2%.
* [Game fifteen](https://openhex.io/games/3f0a72b899bf4f0f), roll 47. We ended with three brick, four wheat and one wood, then discarded four on roll 48. The previous trade exchanged one card for one card. Removing that trade would not avoid this discard.

The forecasts use the fixed-board assumptions above, including no future discards. They describe the scarcity signal present at each decision independently of the unlucky sevens that followed. Game seven trade 236 illustrates the reverse effect. Estimated city funding rose from 50.5% to 72.8% even though the trade also expanded a seven-card hand without advancing the ordinary readiness score.

### How often would a simple refusal lose a useful trade?

I counted executed offers and counters **proposed by another player** that raised a seven-card hand above seven and produced no positive readiness change after removing the 0.095 bonus per net card. A direct purchase and four avoidable discards are mutually exclusive first-dependency labels. Other outcomes include later transfers, bank exchanges, theft, a smaller discard difference, and unused cards.

| Sample | Qualifying deals | Direct purchase first | Four avoidable discards first |
| --- | ---: | ---: | ---: |
| Frozen hero in 200 stress games | 32 | 10 | 5 |
| All seats in 103 historical games | 24 | 5 | 5 |
| All seats in 60 additional games | 11 | 5 | 3 |
| Our first 15 ranked games | 4 | 1 | 2 |

A narrower exploratory filter also required paying ore or wheat, fewer than seven actual points and a decrease of over 20 percentage points in projected city funding. In the two historical cohorts combined it selected seven deals, including three direct purchases and one four-card discard. These are small, selected samples. Neither rule warrants a blanket rejection. A future price model should compare the ingredients we are giving up with the other projects the offered cards can enable.
