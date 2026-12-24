# Opening choices against the four OpenHex leaders

## Conditional draft comparison

I replayed all 97 completed games without departures in the [archived four-leader sample](OPENHEX_COMPETITION.md#sample). The four names refer to the December 23 leaderboard snapshot. Two entries come from the same bot family. For every sampled player, I presented Auction V2 Sites with the public board immediately before each settlement choice. Both policies see the same vacancies, previous roads and prior placements. On the second pick the first settlement is the one the leader actually took. This isolates each choice and avoids assuming that the rest of the table would make the same moves after a different first pick.

Sites matched 37 of the 97 first picks and 50 of the 97 second picks. The first pick showed the larger difference. Total expected income was almost identical, but Sites preferred wheat and ore. One pip is one expected card per 36 rolls before interference or bank limits. Paired pips are the smaller of wood and brick production, since each road consumes one of each.

| First settlement | Total pips | Wood | Brick | Sheep | Wheat | Ore | Paired pips |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Leaders | 11.10 | 2.33 | 1.98 | 2.25 | 2.54 | 2.01 | 0.55 |
| Sites | 11.13 | 2.12 | 1.15 | 1.47 | 3.81 | 2.57 | 0.21 |

The direction held for all four leaders on paired production. Restricting the comparison to the 30 games leaders won gives 0.70 against 0.20. In their 67 losses it was 0.48 against 0.21. Matching a winning player's action alone gives no estimate of how Sites would have finished that game.

| Leader | Games | Paired pips | Sites on same first pick | First picks matching Sites |
| --- | ---: | ---: | ---: | ---: |
| daddy-o-0.8 | 25 | 0.44 | 0.00 | 9 |
| daddy-o-0.9 | 25 | 0.64 | 0.12 | 11 |
| Quo | 24 | 0.58 | 0.46 | 9 |
| puffer-4p-v4s | 23 | 0.52 | 0.26 | 8 |

## What an early road can buy

The sample supports a link to early expansion. The link to winning is weaker. Each row counts the actual leader's results. The two pairs of rows partition the same 97 games at different times. Purchases include the full turn of the 24th table roll. Expansion means at least one paid settlement.

| Production | Games | Expanded | Cities built | Devs bought | Wins |
| --- | ---: | ---: | ---: | ---: | ---: |
| Both wood and brick on first pick | 17 | 15 | 5 | 8 | 7 |
| Missing at least one on first pick | 80 | 50 | 34 | 89 | 23 |
| Both after setup | 64 | 54 | 18 | 51 | 19 |
| Missing at least one after setup | 33 | 11 | 21 | 46 | 11 |

The last two rows show the tradeoff. Drafts with wood and brick expanded more often, yet the others built more cities and bought more development cards in half as many games. Two Quo games illustrate why the first expansion time can be misleading.

* In [a win](https://openhex.io/games/47370c624dde42df), Quo took three wood, five brick and four sheep pips. Sites preferred five wood, four wheat and two ore. Quo left setup with no wheat production, traded ore for wheat on roll three, settled on roll ten, bought wheat for two sheep on roll 21 and built a city on roll 22.
* In [a loss](https://openhex.io/games/41b04ea98348458a), Quo opened on three wood, four brick and four sheep, finished setup without ore, settled by roll four and paid two brick for ore on roll five. Its first city waited until roll 36 of a 50-roll game. The early lead in expansion did not carry through to a win.

## Experiment

[Relite](../evaluations/goal_relite.py) changes only the first settlement in a four-seat game to ten. It keeps the existing land and draft forecast. In cards per roll it adds 0.40 times paired production, 0.10 times total wood and brick production and 0.08 times sheep production. The small sheep term recognizes the settlement cost. These weights are a hypothesis. The policy uses only the public board, and all subsequent choices delegate to Sites. There are no browser or ranked-client changes.

The local screen reserves seeds 40734000–40734479, rotating the hero and alternating four Normal and four mixed seats. It uses the official local engine with matched dice, development and theft streams. When the first pick is identical, every remaining policy is identical and the win difference is counted as zero. Only different first picks require full continuations. This measures the change in wins per scheduled board and cannot estimate either player's absolute win rate. Wall-clock search budgets may cause residual variation. The trial's first decision also runs the reference comparison, so the observed trial maximum includes this audit overhead. The exact two-sided paired test uses only changed winners for the hero.

## Reproduce

With the [Auction V2 runtime](OPENHEX_RESULTS.md) and the archived manifest and completed public replays in `.local/openhex/competition`, the following commands operate locally. The audit makes no network requests.

```sh
python -m unittest tests.test_r_elite
mkdir -p .local/ladder/relite-audit
python -m evaluations.r_elite > .local/ladder/relite-audit/elite.jsonl
python -m evaluations.r_elite --summary .local/ladder/relite-audit/elite.jsonl
python -m evaluations.r_elite --seed 40734000 --games 480 > .local/ladder/relite-audit/screen.jsonl
python -m evaluations.r_elite --report .local/ladder/relite-audit/screen.jsonl
```

## Ranked draft with no wood or brick

In [game 48fa4adb44cb4c4c](https://openhex.io/games/48fa4adb44cb4c4c) Auction V2 played Orange, drafting first and last. Sites reproduced the first pick at `(1,-1,2)`, worth three sheep, five wheat and four ore pips. Relite preferred `(-1,2,0)`, worth four wood, three brick and four wheat. Blue took this site third in the recorded game. A branch that changed our first pick and then replayed Blue's recorded choice would be illegal.

I redrafted the rest of both openings against the same three Normal players. Sites gained a 3:1 port with brick and sheep, ending with 20 pips and no wood. Relite added the double-ore site and ended with 17 pips, no sheep and no port. In the gross funding test below, the Sites redraft could afford a road and settlement by roll 24 on 73.1% of paths against 51.6% for Relite. This is one modeled rival response. It shows why merely securing the wood and brick pair can be misleading.

For a cleaner comparison, I fixed the first seven settlements and roads exactly as played. None of the 29 legal return choices supplied both missing resources. The following sites all had a legal expansion one paid road away after Sites chose the last free road. Each probability uses the same 32,768 fresh fair-dice paths. I granted the second settlement's starting cards, counted gross production and reserved each recipe before selling whole lots at the actual bank or port rate. Each column measures a separate purchase option. These estimates omit previous spending, new production, robber blocks, discards, steals, domestic deals, lost races and bank depletion.

| Return site | Added production | City by roll 12 | Road and settlement by 24 | Two cities by 24 |
| --- | --- | ---: | ---: | ---: |
| Actual `(2,0,0)` | Six ore pips | 59.0% | 1.2% | 51.6% |
| `(2,-2,1)` | Four wood, three sheep, 3:1 port | 28.5% | 72.0% | 18.6% |
| `(3,-1,0)` | Four wood, one ore, 3:1 port | 40.8% | 62.7% | 26.8% |
| `(1,0,1)` | Two brick, four ore | 43.6% | 28.6% | 28.9% |

The ore site led all legal choices for a first city by 12 rolls. The issue is how to reach ten afterward. Two cities and Largest Army give six points. Without expansion or Longest Road, Orange needs four hidden points. The general port on sheep and wood led all choices for expansion affordability. The wood and ore port led for city affordability among choices with at least a 50% expansion chance by roll 24.

```sh
game=.local/ladder/live2/replays/48fa4adb44cb4c4c.json
python -m evaluations.r_elite --case "$game"
python -m evaluations.r_elite --branches "$game" --games 24 > .local/ladder/relite-audit/branches.jsonl
```

## First-pick result

Relite matched the leader's first move on 43 of 97 boards, six more than Sites. It increased paired production from 0.21 to 0.77 pips, overshooting the leader average of 0.55. On the 480 scheduled local boards, 124 opening choices changed. Sites won 46 of those 124 and Relite won 37. The 21 gains and 30 losses give **−1.875 percentage points** across the schedule, with exact paired p = .262. Keep the first-pick change experimental.

On the changed boards Relite built 317 settlements against 298 for Sites, but only 122 cities against 165. It bought 559 development cards against 569. These are totals across games of unequal lengths. Better access to expansion did not yield a demonstrated win-rate gain. The mean per-game 95th-percentile hero decision time was 35.6 ms against 33.2 ms.

## Alternative return-pick experiment

[Rport](../evaluations/goal_rport.py) keeps Sites' first pick, setup roads and ordinary play. Its second pick adds two terms to the prior measured in pips. First it adds twice the probability of affording either a city or an expansion at 12 rolls. Then it adds four times the probability that both options would be affordable alternatives **from the same hand** at 24 rolls. A hand can support either option even when it cannot pay for both together. The forecast uses 1,024 common deterministic fair-dice paths, each opening's starting hand, whole bank lots, available ports and the existing forecast of extra roads needed. Candidates more than six pips behind cannot win even with the maximum bonus.

The simulation is deliberately limited to gross production before spending. Its two fixed horizons omit seat timing and future rival placements. The branch study above helped motivate the scoring terms, so the ranked board is development evidence. On that board Rport selects the 3:1 wood and ore intersection. A return decision is never allowed to see later placements, future dice or any actual hidden hand.

```sh
python -m evaluations.r_elite --port-audit .local/ladder/v2stress > .local/ladder/relite-audit/ports.jsonl
python -m evaluations.r_elite --port --seed 40736000 --field transfer --games 512 > .local/ladder/relite-audit/transfer.jsonl
python -m evaluations.r_elite --report .local/ladder/relite-audit/transfer.jsonl
```

### Full continuations on the ranked board

The branch run forced the recorded first seven settlements and roads, then fixed the return intersection. Sites chose the final road and all subsequent decisions. The 24 matched futures used seeds 40735000–40735023 and alternated Normal and mixed opponents. Opponents were local substitutes. The expansion branch maximized the chance of funding the route by 24 rolls. The balanced branch maximized the chance of a city by 12 rolls among branches with an expansion chance of at least 50% by 24. The latter coincides with Rport's actual choice.

| Return | Wins vs Normal | Wins vs mixed | Ever expanded | Paid settlements | Cities | Dev purchases |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Actual double ore | 1/12 | 3/12 | 22/24 | 43 | 40 | 126 |
| Wood and sheep, 3:1 | 1/12 | 3/12 | 23/24 | 42 | 38 | 121 |
| Wood and ore, 3:1 | 5/12 | 3/12 | 24/24 | 52 | 42 | 86 |

The wood and ore port gained six wins and lost two relative to double ore, with exact paired p = .289. All the net gain came against Normal. Double ore eventually led to an expansion in 22 of its 24 full futures, despite the poor 24-roll gross funding probability. Player trades, theft and new city production give several routes around the initial shortage. The recorded outcome was possible, but far from inevitable.

### Independent economic check

I replayed the 200 archived [stress positions](V2_STRESS.md) from the original seat-filtered history, stopping at the hero's return choice. Sites reproduced its recorded move on all 200. Rport changed 23. For those 23, I completed each remaining snake legally with Sites taking the hero's free road and Normal handling any later rivals. I measured the minimum additional road count from each final network and used a separate set of 8,192 fair-dice paths. These are paired estimates on the changed positions only.

| Measure | Sites | Rport |
| --- | ---: | ---: |
| Production pips | 20.13 | 19.43 |
| Starting cards | 2.91 | 2.74 |
| Starting port | 1/23 | 5/23 |
| Could fund at least one project by roll 12 | 41.0% | 40.8% |
| Could choose either project by roll 24 | 40.4% | 70.7% |
| Could pay for both together by roll 24 | 7.8% | 22.9% |
| Could pay for two cities by roll 24 | 17.5% | 17.4% |

The ability to choose either project rose in 21 of the 23 cases. Paying for both simultaneously is a separate check outside the scoring rule. The costs are real. Rport gave up production and immediate cards, both useful in the trading game. The matched full-game screen decides whether that tradeoff is worthwhile.

The independent transfer screen changed 51 of 512 decisions. Rport won 21 of those games against 17 for Sites, gaining 12 and losing eight. The scheduled win difference was **+0.78 percentage points** with exact paired p = .503. Settlement totals were 116 each and cities rose from 72 to 90. Mean per-game 95th-percentile hero decision time rose from 36.6 to 37.5 ms. This result supports further study and falls short of promotion evidence.

## Does scarce land force poor trades?

I analyzed 60 completed public matches cached through December 24 at 07:28 UTC. Five had departures, leaving 55 games and 220 seats. I kept the first six ranked Auction V2 games separate. A site is reachable if a player can build there now or after one paid road. A site is protected if no rival could reach it or an adjacent settlement vertex within the same road budget. This definition uses the board after setup, before the first roll. An opponent taking two roads can still block it.

| By roll 24 | No protected site | At least one protected site |
| --- | ---: | ---: |
| Seats | 37 | 183 |
| Expanded | 12 (32%) | 113 (62%) |
| Won the game | 13 (35%) | 42 (23%) |
| Own-turn player deals paying extra cards for wood or brick | 5 | 27 |
| Extra cards spent at the bank on wood or brick | 24 | 87 |

A premium means paying more cards than received, with wood or brick included in the incoming bundle. The bank fee is the number of cards paid minus the number received. These measures describe cost. An expensive trade can still be worthwhile.

I resampled whole games 10,000 times to retain dependence among the four seats. The difference in expansion rate for seats without a protected site was −29.3 points, 95% interval −46.9 to −11.3. Their difference in own-turn premium exchanges per seat was −0.012, interval −0.150 to +0.146. The difference in road-input bank fees was +0.17 cards, interval −0.24 to +0.62. The sample connects limited land with slower expansion. It gives little evidence that land pressure causes expensive deals or lower win rates. Resource mix, seat order, opponent policy and draft style all confound the comparison.

Across 407 executed player trades, the active player could never have obtained the identical incoming cards at the bank for fewer cards from that same payment. One payment matched the bank cost. This narrow comparison uses the public stock, current ports and whole lots. It cannot rule out superior alternative offers or the cost of helping another player.

### Check the funding window

I tracked each player's own resource ledger before voluntary purchases, proposals, executed trades and passes. Card identities from robber transfers affect only the two participants' ledgers. A turn is ready if the player could at some point pay for the first expansion using their hand and available bank lots. A near miss requires one missing card and at least one spare after reserving the project and whole bank exports. A possible market price means at least one one-for-one swap closes the entire gap and the requested card exists outside the player's hand and the bank. Willingness to trade remains unknown. Columns overlap when the hand changes during a turn.

| Through roll 24 | Turns before first expansion | Ready | Expanded | One card short with spare | Possible market price |
| --- | ---: | ---: | ---: | ---: | ---: |
| Public sample | 1,081 | 149 | 125 | 229 | 180 |
| Other seats in six ranked games | 94 | 13 | 10 | 21 | 18 |
| Auction V2 | 35 | 2 | 2 | 5 | 2 |

Auction V2 had one or more reachable sites in all six games. It paid no wood or brick premium and spent no bank fees on either before roll 25. The low expansion count reflects limited funding opportunities under the decisions made so far. No funded expansion went unbuilt within this sample. This does not exempt earlier decisions that consumed or traded resources.

* In [game two](https://openhex.io/games/1146ff3a3114422a), Auction V2 tried wheat for brick on roll 11. On rolls 15 and 19, each apparent opportunity to buy brick before drawing a development card had zero brick in opponents' hands. [Another game](https://openhex.io/games/951efdae4ab24319) had the same issue on roll 16. The public bank and own hand establish this without identifying an opponent's cards.
* In [game one](https://openhex.io/games/48fa4adb44cb4c4c), the roll-17 Monopoly left six ore, five brick, three sheep and one wheat. There was a single wood outside the bank. One brick for that wood and four ore to the bank for another would have funded a road and house. Auction asked for wood **and** ore, then traded four brick for wheat and took a city. The alternative depended on a willing seller. A policy limited to better parity offers would address this one opportunity and leave the other funding problems open.

### Learning where players expand

Of 125 early expansions, 105 landed on a site available within one paid road at setup. Among the 92 with at least two choices, I fit a conditional logit model using the first 35 games by completion time and held out the remaining 20 by game. The six inputs were raw production, Sites' marginal land value, income from previously missing resources, protection, a new port and a useful new port. A general port qualified automatically. A specialized port required at least five pips in its matching resource after building. The three income features were divided by four. The fit used a unit ridge penalty. Training labels are the first actual settlement by roll 24. No later production, rival actions or win labels enter the features.

| Correct destination | Training | Later public games | Six ranked games, all seats |
| --- | ---: | ---: | ---: |
| Raw pips | 34/55 | 23/37 | 7/9 |
| Sites' marginal land value | 35/55 | 24/37 | 5/9 |
| Fitted model | 40/55 | 22/37 | 7/9 |

The apparent training improvement disappeared on later games. I excluded this model from the candidate. This test conditions on an early expansion within the observed choice set and cannot tell us whether to expand or whether imitating the destination would win.

```sh
python -m unittest tests.test_r_corridors tests.test_r_elite
python -m evaluations.r_corridors > .local/ladder/relite-audit/corridors.jsonl
python -m evaluations.r_corridors --report .local/ladder/relite-audit/corridors.jsonl
python -m evaluations.r_corridors --fit .local/ladder/relite-audit/corridors.jsonl
```

## Fourth drafter and a forecast mismatch

The fourth drafter gets two settlements consecutively. In [the third ranked game](https://openhex.io/games/843189652a1348ca), Blue took two sites sharing the same ore-4 hex, with no wood or brick production. That single hex supplied all six opening ore pips. The site pair still produced two early cities. There were four reachable expansion sites, three protected, and no early paid expansion.

I enumerated 1,710 legal ordered pairs after the earlier three placements, letting Sites choose the two free roads. Order affects the opening cards. There are 24 pairs without shared productive tiles that matched or exceeded 17 pips, reached a site in one paid road and had at least a 40% chance of funding either project as alternatives by roll 24. This count uses 2,048 common fair-dice paths before the remaining rival placements. Road access can disappear when rivals finish the draft.

I compared Sites with two selected alternatives. Both maximize measured flexibility among unshared pairs with at least the actual production and one-road access. The second also requires all five resources. Each branch fixes the first three rival settlements and roads and lets the rivals redraft afterward. The 32 matched seeds start at 40737000 with alternating Normal and mixed opponents. All arms play Sites after the two specified settlement choices.

| Ordered pair | Wood, brick, sheep, wheat, ore pips | City by 12 | Flexibility by 24 | Wins vs Normal | Wins vs mixed |
| --- | --- | ---: | ---: | ---: | ---: |
| Actual 18 then 15 | 0, 0, 4, 7, 6 | 62.8% | 3.4% | 2/16 | 3/16 |
| 5 then 23 | 6, 2, 0, 5, 4 | 38.1% | 63.5% | 4/16 | 3/16 |
| 4 then 23 | 2, 2, 4, 5, 4 | 35.2% | 59.8% | 7/16 | 7/16 |

Nodes 4 and 23 correspond to `(0,1,1)` and `(2,-1,0)` in replay coordinates. This all-five branch gained 13 wins and lost four against the recorded opening. The raw paired p value of .049 rises to .098 under a two-comparison Bonferroni correction. This result is specific to one selected board. The all-five branch built 72 settlements and 21 cities against 44 and 49 respectively. The unconstrained flexible branch gained five wins and lost three.

### Align the two placement decisions

Auction V2 adds a correction for starting cards, shared robber exposure and simultaneous income when choosing its second site. Its first site still uses the old return estimate. [The aligned experiment](../evaluations/goal_rcorridor.py) includes that same correction in the first site's seven hypothetical drafts. It leaves opponent responses, actual second-site scoring and all subsequent play unchanged. This is a limited correction. The forecast still simplifies future roads and possible cutoffs. On the fourth-seat example it picks 5 then 6, a different branch from either forced alternative.

I logged both forecasts at the recorded first choice, then read the actual Sites return from the 200 archived stress games. This is conditional prediction accuracy against the original choice. The candidate would change 45 of those initial decisions. A modal prediction uses the most frequent node across scenarios, breaking ties by first occurrence. Coverage counts any scenario matching the observed node.

| Recorded seat | Modal hits before | Modal hits after | Covered before | Covered after |
| --- | ---: | ---: | ---: | ---: |
| First | 21/50 | 24/50 | 25/50 | 30/50 |
| Second | 17/50 | 23/50 | 25/50 | 35/50 |
| Third | 27/50 | 28/50 | 39/50 | 43/50 |
| Fourth | 41/50 | 47/50 | 41/50 | 47/50 |
| Total | 106/200 | 122/200 | 130/200 | 155/200 |

Modal hits gained 19 and lost three, exact paired p = .00086. Coverage gained 28 and lost three. The 95th-percentile opening time rose from 103 to 110 ms with the terrain economy cache cleared before each arm. These outcomes test agreement with Sites' own return choices. Only a separate full-game test measures play strength.

```sh
game=.local/ladder/live2/replays/843189652a1348ca.json
python -m evaluations.r_elite --snake "$game" > .local/ladder/relite-audit/snake.jsonl
python -m evaluations.r_corridors --snake "$game" --games 32 > .local/ladder/relite-audit/snake_pairs.jsonl
python -m evaluations.r_corridors --forecast .local/ladder/v2stress > .local/ladder/relite-audit/forecast.jsonl
python -m evaluations.r_elite --aligned --seed 40738000 --games 1024 > .local/ladder/relite-audit/aligned.jsonl
python -m evaluations.r_elite --report .local/ladder/relite-audit/aligned.jsonl
```

### Aligned forecast screen result

On 1,024 fresh matched seats, 221 first picks changed. Sites won 65 of those continuations and aligned won 68. The 48 gains and 45 losses amount to **+0.29 percentage points** over the scheduled boards, exact paired p = .836. Against Normal the intervention gained 28 wins and lost 22. Against mixed opponents it gained 20 and lost 23. On the fourth seat, where forecasting agreement improved the most, the 72 changed openings gained ten and lost 14.

The forecast better predicts the behavior of Sites' own second pick. It did not establish a win-rate improvement. Keep the existing player. The run spanned the laptop's sleep interruption, so I exclude full-game timing from the comparison. The separate 200-position diagnostic was collected before sleep.

### Independent check on fourth-seat coverage

I reserved all four other uninterrupted fourth-seat openings through game 15. The rule keeps a Sites pair with all five resources. Otherwise, it requires a replacement with all five resources, at least the original pip total, no shared productive tile and a one-road exit after both free roads. Among eligible pairs it maximizes the estimated probability of being able to choose either a city or a settlement plus its access road by roll 24. Each pair shares the same 2,048 fair dice paths. Earlier rival placements are fixed. All later placements and moves use the local agents. This test evaluates the placement decision and does not include the cost of enumerating pairs in live play.

I scheduled 24 paired seeds on each board, alternating Normal and mixed opponents. Only [951efdae4ab24319](https://openhex.io/games/951efdae4ab24319) changed, from nodes 4 and 9 to 13 and 22. That board finished **seven wins apiece**, with three gains and three losses, exact p = 1. The coverage branch completed 68 settlements against 50, made 17 cities against 27 and confirmed 263 trades against 346. It changed the way the seat played without gaining wins. The remaining 72 scheduled pairs required no games because the rule retained the same draft. Keep the intervention experimental.

```sh
python -m evaluations.r_corridors --holdout .local/ladder/live2/replays --games 24 > .local/ladder/relite-audit/holdout.jsonl
python -m evaluations.r_elite --report .local/ladder/relite-audit/holdout.jsonl
```
