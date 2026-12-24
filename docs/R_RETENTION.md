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
