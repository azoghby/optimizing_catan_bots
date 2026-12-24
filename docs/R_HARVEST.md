# Game 16 and the value of a first city

[Game 99020721c9bd4873](https://openhex.io/games/99020721c9bd4873) ended on roll 76. Orange, our seat, finished at eight. White held Largest Army and won with a city. The +26.6 gross production surprise in the ranked report looks dramatic. The timing and the resources tell a different story.

## What the rolls bought

For each roll, count production claims from the settlements and cities already on the board. The gross column ignores both robber and bank constraints. Its expectation uses fair dice on those same claims. Actual production uses the recorded allocations. The windows end at the first guaranteed city opportunity, the first recorded city, Orange's last turn, and the end of the game.

| Rolls | Expected gross | Rolled gross | Actual | Actual resources |
| --- | ---: | ---: | ---: | --- |
| 1–58 | 35.00 | 45 | 43 | 23 wheat, 14 sheep, five wood, one ore |
| 59–70 | 9.22 | 9 | 9 | Four wheat, four ore, one wood |
| 71–74 | 4.44 | 12 | 12 | Eight sheep, three wheat, one wood |
| 75–76 | 2.72 | 12 | 12 | Eight sheep, four wheat |
| Total | 51.39 | 78 | 76 | 34 wheat, 30 sheep, seven wood, five ore |

Orange got 12 cards after its last chance to build. That accounts for +9.28 of the gross surprise. Another +7.56 arrived during the final orbit before the last available build. At the earlier roll 58 checkpoint, gross ore was **two against 6.44 expected**, of which only one was actually paid. Orange had no brick production. The bank eventually took 15 wheat, nine sheep and four wood for eight ore. Domestic exchanges moved 22 cards in each direction overall. Individual prices and effects mattered more than total volume.

Two examples illustrate the risks. On roll 14 Orange spent four wheat for ore and accepted Red's counteroffer of two wood for that ore and the remaining wheat. This left five wood with no brick, sheep, wheat or ore. On roll 24 Orange gave its sole ore for two sheep. White followed with Year of Plenty for two ore and built its first city. The hidden Year of Plenty was unknown to Orange. The result illustrates the opportunity cost of an off-turn sale and does not prove declining that exact offer would have won.

## Check for a forced win

[The audit](../evaluations/r_harvest.py) restores all 16 Orange decisions immediately after ordinary production. Rolls 10, 18 and 42 were sevens, outside the supported reconstruction. It uses [sampled prefixes](R_POSITION.md), filters to Orange and checks the [separated road search](R_PROOF.md) within four points of victory. A second calculation deliberately grants unrealistically favorable conditions. It allows universal 2:1 exchanges, unlimited bank supply, arbitrary city and settlement locations, ideal Knight theft and zero-cost road connections between existing roads. It counts a possible cut of the opposing road at any unoccupied legal settlement junction on its line. It allows one currently playable development action, including the maximum public Monopoly haul.

Even this optimistic bound never reached ten. It reached nine at roll 74, when Orange actually had seven points, one wood, 11 sheep and three wheat. The deck was empty. Nine sheep bought three ore for one city. The bound concerns immediate scoring from existing cards, with neither a partner's consent nor speculative development draws. It says nothing about positions after a trade, a different earlier plan or a future turn.

## Development cards or a city?

The first post-production hand able to pay for a city without a partner came on roll 58. Orange had six points, four sheep, two wheat, two ore and access to a 3:1 port. It held Largest Army with four Knights played and White had already matched four. Orange bought two development cards. The historical draws were a victory point and Monopoly. White played its fifth Knight on roll 60. Orange used Monopoly on roll 62 to take two brick and build a settlement.

The potential draws were defensible. Eight cards remained in the deck. Publicly played cards and Orange's own holdings left six Knights, four victory points, one Road Building and two Monopolies unknown between the deck and five rival cards. Under a uniform allocation, two draws had a 42/78 chance of at least one point and a 57/78 chance of at least one Knight. White held three down cards, giving a 251/286 chance of at least one Knight under the same assumption. One Knight would only tie White's fifth. The chance of drawing two Knights was 15/78, and playing both would take two more turns. These are neutral card-composition estimates, with no behavioral inference.

Two alternatives spend three sheep for one ore, then upgrade either the 11-pip wood, sheep and ore settlement or the nine-pip all-wheat settlement. Both lines reach seven points immediately. They return to Sites after the upgrade. The [official engine checks](../tests/test_r_harvest.py) verify the trades and both distinct cities through separate projections. A second checkpoint on roll 70 offered a similar exchange of three sheep for one wheat. Orange instead traded with White, built the mixed city and traded back, ending with three ore and three sheep. White took those three ore with Monopoly on roll 72. The forced bank branch would also leave three ore, so merely avoiding White's offer would not eliminate that particular vulnerability.

## Reproduction

Use the [research environment](AUCTION_V2.md) with the completed archive and local OpenHex engine. No account is required.

```sh
python -m unittest tests.test_r_harvest
python -m evaluations.r_harvest
mkdir -p .local/ladder/relite-audit
python -m evaluations.r_harvest --games 60 --roll 58 > .local/ladder/relite-audit/harvest58.jsonl
python -m evaluations.r_harvest --report .local/ladder/relite-audit/harvest58.jsonl
```

## Results from the roll 58 fork

I ran 60 matched triples, 20 for each opponent field. The two city targets shared a control, sampled hidden state and matched future streams within each seed. The simulator did not force the historical draw order, future rolls or opposing moves.

| Local field | Sites wins | Mixed-resource city wins | Wheat city wins |
| --- | ---: | ---: | ---: |
| Normal | 4 | 1 | 2 |
| Mixed | 6 | 2 | 2 |
| Transfer | 1 | 3 | 3 |
| All | 11 | 6 | 7 |

The mixed-resource city gained three wins and lost eight relative to Sites, exact paired p = .227. The wheat city gained three and lost seven, p = .344. The two comparisons share a control and neither provides a reliable direction. Both had better raw counts against Transfer and worse counts against the other two fields. All results condition on a single selected position.

The tradeoff was substantial. Over the 60 continuations, Sites bought 244 development cards and played 102 Knights. The mixed-resource branch bought 129 and played 39 Knights, while the wheat branch bought 129 and played 37. City counts were 53, 116 and 109, respectively. Median final turn numbers were 75, 74.5 and 73. The mean of per-game hero p95 times was 76.5, 71.1 and 69.3 ms, with maxima of 386, 346 and 298 ms. The counterfactual changed the whole development race. The recorded loss gives insufficient reason to overrule the development purchases.

## Late intervention and earlier alternatives

A separate 60 matched triples started at roll 70, on seeds 40744200 through 40744259. Sites won once, against Transfer. Neither immediate bank-funded city won. With just one changed win in either comparison there is no evidence favoring either policy. All three lines had little success against these local opponents. These game states include Orange's previous choices and do not estimate the probability of winning from a different opening.

I next evaluated all 33 legal second settlements after preserving the first six settlement and road pairs. Sites placed the returning road and Normal selected Red's final settlement and road. Each candidate received the same 32,768 simulated 24-roll paths and its correct starting cards from the second placement. The funding calculation allows bank conversion, assumes no spending, robbery, discards or partner trades and gives no credit for new income from an early upgrade. It evaluates the opening's production potential. It does not predict how often the action would actually be taken.

| Return | Pips | Starting cards | City by roll 12 | Road and settlement by 24 | City plus another building point by 24 |
| --- | ---: | --- | ---: | ---: | ---: |
| Sites, 0 | 20 | Three wheat | 30.6% | 49.1% | 21.0% |
| City funding, 5 | 19 | Two wheat, one ore | 67.4% | 45.1% | 48.7% |
| Expansion funding, 13 | 19 | Wood, brick, ore | 0.6% | 84.0% | 0.4% |

The alternative city site adds two ore pips at the cost of three wheat pips. It still lacks brick. The expansion site covers brick but gives up all wheat production. No legal return covered all five resources. The final column requires the same inventory to cover two cities or one city plus a road and settlement. Independent city and settlement affordability alone would double count the same resources.

```sh
python -m evaluations.r_harvest --games 60 --roll 70 > .local/ladder/relite-audit/harvest70.jsonl
python -m evaluations.r_harvest --report .local/ladder/relite-audit/harvest70.jsonl
python -m evaluations.r_harvest --drafts
python -m evaluations.r_harvest --drafts --games 60 > .local/ladder/relite-audit/harvest-opening.jsonl
python -m evaluations.r_harvest --report .local/ladder/relite-audit/harvest-opening.jsonl
```

### Paired opening outcomes

I ran 60 matched triples on seeds 40747000 through 40747059. The selected second settlement was the only intervention after the first six settlement and road pairs. Sites chose the returning road. The assigned opponents chose their own subsequent placements and moves.

| Local field | Sites wins | City funding wins | Expansion funding wins |
| --- | ---: | ---: | ---: |
| Normal | 10 | 12 | 10 |
| Mixed | 6 | 5 | 6 |
| Transfer | 11 | 11 | 10 |
| All | 27 | 28 | 26 |

City funding gained 16 wins and lost 15 compared with Sites. Expansion funding gained 13 and lost 14. Each two-sided exact paired p-value was 1. A large improvement in the chance of affording a particular build did not translate to a measurable win gain. This board gives no reason to override the original return or the later development decision. The three checkpoints condition on different histories, so win rates across checkpoints cannot measure how much one particular past decision cost.
