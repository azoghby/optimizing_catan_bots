# Bot versions and development history

Run `./setup.sh` once online with Git, uv, Node and npm installed. Then run `./play.sh` and open http://127.0.0.1:5071. Leave the terminal running while playing. The default table seats you as Red with three v_9 bots, a base map, seven-card discard threshold and a ten-point target.

Click Start, then click an outlined intersection and an adjoining dashed road when your setup turn arrives. Use Offer trade after rolling to enter quantities for each resource you give and request. Each other seat can accept, decline, or send a counteroffer. Choose Counteroffer to edit the deal from your own perspective. The proposer can select an original acceptance, pick one of the revised deals, or cancel. Cards move only when the proposer confirms. The separate Trade menu handles banks and ports. Games are saved to games.sqlite. Bookmark the game URL to resume after restarting.

Start with `turn_search.py` to tune what the bot builds on its turn. `opening_plan.py` models the settlement draft, `land_strategy.py` scores locations and roads, and `development.py` decides when to buy or play cards. `army_draw.py` compares an upgrade to buying into the Army race. For trades, edit `trade_policy.py`. For robber moves, edit `intelligence.py` and `race_search.py`. Restart the server after editing and select v_17 for the seats you want to run the working policy. Each seat reconstructs its own beliefs from the game log and may initiate a second domestic offer only after a confirmed deal and only to fund a point build that turn. Catanatron supplies rules, map generation, storage, and the React board under GPL-3.0-or-later. setup.sh pins its commit. patches/catanatron.patch integrates the trade controls, default seats and rules, and corrects trade validation and responder order.

Bot pace is saved in this browser. Slow waits three seconds before each bot action. Manual waits for Next bot move. The latest move appears beside the pace control, and a ring or outline marks the latest settlement, city, or road until the next action.

### Bot versions

Choose a version independently for every bot seat at game creation. The browser defaults to v_9. Older implementations load from the local Git history, so use a full clone for offline access to the version menu. Existing saves with the old unversioned bot key resume with the current bot.

| Version | Strategy introduced |
| --- | --- |
| v_1 | First playable four-seat bot and domestic trading |
| v_2 | Mixed-resource offers |
| v_3 | Expansion-road planning |
| v_4 | Partner estimates and counteroffers |
| v_5 | Public threats, ports, and development-card timing |
| v_6 | Snake-draft forecasts, resource-card memory, and same-turn build search |
| v_7 | Trade sequencing, discard planning, and tactical card and build choices |
| v_8 | City investment timing and last-pick expansion denial |
| v_9 | First settlements selected for forecast return picks against individually modeled rivals |
| v_10 | Coastal opening pairs scored by what their exports can fund |
| v_11 | League-selected, moderate development buying and expansion-resource valuation |
| v_12 | Confirmed finishing sequences, observed trade responses and calibrated opponent threat |
| v_13 | Opening tempo, contested settlements and trades, road award durability, Knight timing and late VP draws |
| v_14 | Opening-road survival, patient free roads, recipient-aware trade prices and development-card timing |
| v_15 | Fundable third-settlement routes, protected expansion cards and negotiated finishes |
| v_16 | Public finish estimates, multi-rival robber defense, conditional trades and midgame plan switching |
| v_17 | [Army-aware city and card choices, VP draw odds, and trades that fund builds through the bank or ports](V17_RESULTS.md) |

Git tags use the same names. The board-only presentation update between v_1 and v_2 used the v_1 strategy.

The [midgame learning study](MIDGAME_LEARNING.md) indexes the saved games, plays competing actions to ten points under matched hidden hands and dice, and evaluates an offline-trained Python policy against v_15 and v_16. Start with `midgame_policy.py` for the candidate actions and features, or `eval_midgame_examples.py` to recheck a saved decision.

### Practice against v_17 and review moves

Open http://127.0.0.1:5071 after running `./play.sh`. Select Human and three v_17 seats. Slow or Manual bot pace makes it easier to mark an exact decision. Click **Bookmark this move** after the move you want to keep. Under **Saved moves**, **Before** and **After** open that exact board in a new read-only tab. Use **Add note** beside a saved move and click **Save note**. You can edit the note later. Notes appear alongside the game ID and move number in `./review.sh`. The bookmark and game stay in the local SQLite database across restarts.

After the game, use the terminal to inspect the acting seat's hand, its estimates of other hands when available, the recorded move and legal alternatives. Run from the project directory:

```sh
./review.sh
./review.sh GAME_ID MOVE
./review.sh GAME_ID MOVE --alternative OPTION_NUMBER --samples 32
./review.sh GAME_ID MOVE --threats
./review.sh GAME_ID BOOKMARK --decision-move EARLIER_MOVE --alternative working --samples 32
```

The first command lists saved game IDs and one-based move numbers. Choose an option number printed by the second command, or pass a legal JSON action for a custom offer. Comparisons keep the starting hands fixed and pair future dice and remaining development-deck order. The recorded bots occupy their original seats, with the working bot playing the human seat. These simulations measure that specific position. They leave the save untouched.

For a finished game, `--threats` also accepts an unbookmarked move. On a late turn it shows the acting seat’s estimate of who can win before it acts again and one plausible scoring action per rival. The [v_16 study](V16_RESULTS.md) measures those forecasts, defender wins and full-game strength. The [v_15 study](V15_RESULTS.md) tests expansion timing and offers that can win the game. The [v_14 practice study](V14_RESULTS.md) covers the bookmarked positions and paired-game results. The [midgame study](MIDGAME_LAB.md) describes the positions that shaped v_13. [v_13 evaluation](V13_RESULTS.md) covers the opening and trade tests, full-game comparisons and remaining weaknesses.

### Testing trade decisions

Run `.venv/bin/python -m unittest -v tests.test_trades tests.test_counter_offers` for focused trade positions and hidden-information checks. Run `.venv/bin/python -m evaluations.eval_trades --start 3000 --seeds 200 --workers 6` to compare the working policy with the pre-trade-tuning revision in 400 games. The evaluator uses the same seeded board twice and swaps which two colors use each policy. Each seat plays for its own win. The report counts an offer as accepted if any responder accepted the original terms, and confirmed if the proposer selected either original or amended terms. The evaluator withholds counters from historical proposers, whose policy assumes all confirmations are on original terms. A build after a deal means the proposer built a piece or bought a development card before ending the turn.


### Comparing full-game strategy

From this directory, run these commands after setup:

```sh
export PYTHONPATH="$PWD/.upstream/catanatron${PYTHONPATH:+:$PYTHONPATH}"
.venv/bin/python -m unittest discover -v
.venv/bin/python -m evaluations.eval_strategy --candidate v_6 --baseline v_5 --start 120000 --seeds 600 --workers 6
.venv/bin/python -m evaluations.eval_strategy --candidate v_6 --opponent value --start 121000 --seeds 160 --workers 2
PYTHONHASHSEED=0 .venv/bin/python -m evaluations.eval_card_memory --start 55100 --seeds 64
```

The evaluator loads the v_6 policy from commit `7204a01` by default. To select a different historical opponent use `--baseline SHA`. Use `--candidate SHA` to evaluate a historical challenger. The value-function opponent uses the pinned upstream implementation with a separate simulation RNG. Each board is replayed with complementary seat assignments. Half the boards have two copies of each policy. The others pair one new bot against three old bots, then three new bots against one old bot. Equal strength implies a pooled 50% win share. The interval resamples whole board pairs within those two groups. Decision timings include observation and scoring and exclude engine execution.

In the earlier comparison of `95e4d8b` against `e1eff8a`, on seeds 73000–73199, all 400 games finished. The updated bots won 267 games (66.8%, paired bootstrap 95% interval 62.5–71.0%). The single new bot won 41/100 games against three baseline bots, two new bots won 143/200, and three new bots won 83/100. Across 101,147 new-bot decisions on this machine, mean time was 0.65 ms and the 95th percentile was under 2.30 ms. This measures the combined changes against the frozen policy. Human opponents and unrelated bot families were outside this comparison.


### Planning decisions

- During setup it estimates production over 12 and 24 rolls, including the starting cards and ports from a proposed pair. Three opponent models take their intervening turns in snake order and remove nearby sites under the distance rule. The local site's production still carries weight when the return pick is uncertain.
- After rolling it examines up to four builds ahead. Each branch can pay with multiple bank or port trades. Building a settlement can unlock a cheaper port on the next branch, and an upgraded city frees a settlement piece. Near ten points it also considers whether a legal Year of Plenty draw makes a finishing sequence possible. Branch and position limits keep decisions interactive and can miss longer wins.
- When comparing a development purchase with saving for another build, it can enumerate the next round's fair dice outcomes. This preserves the correlation between hexes with the same number. The estimate assumes current production and port access persist. Actual rolls, robber moves and trades can change the plan.
- Each bot follows up to 12 possible hand allocations from setup. Public trades, builds and hand sizes constrain those estimates. Hidden discards and thefts create alternatives. Monopoly values the possible hauls, including what each could buy. The robber compares blocks and steals against projected rival finishes using common dice and card samples. Its short forecast can miss multi-build wins and future negotiated deals.
- Trade responses estimate how much closer the offered cards take the partner to a feasible point. Paying a leader their last ore for a city can change the decision even when the same exchange is attractive against another seat.

The opening and time-to-build comparisons draw on Guhe and Lascarides' experiments with JSettlers. Work on multiplayer Monte Carlo search informed the use of bounded branches and repeated comparisons of rival outcomes. The bot combines these ideas with deterministic search over its own affordable builds. [Game Strategies for The Settlers of Catan](https://www.pure.ed.ac.uk/ws/portalfiles/portal/19351482/CIG2014_GS.pdf) · [Monte-Carlo Tree Search in Settlers of Catan](https://spronck.net/pubs/ACG12Szita.pdf) · [Optimizing UCT for Settlers of Catan](https://abdn.elsevierpure.com/en/publications/optimizing-uct-for-settlers-of-catan/)

On 2,673 held-out rival-hand snapshots, the full-history model's mean absolute error was 0.162 cards per resource. The two-round model's error was 0.490. Choices and estimates were made before the evaluator inspected the real hands. On 891 nonempty tables, choosing a Monopoly target by estimated volume missed the largest actual haul by 0.102 cards on average, compared with 0.553 under the two-round model. This measures target selection independently of whether anyone held a Monopoly card.

### Held-out results for the planning update

All 1,200 games against v_5 finished. The new policy won 683 (56.9%, paired bootstrap 95% interval 54.3–59.5%). One v_6 bot against three v_5 bots won 98/300 games, two new bots won 343/600, and three new bots won 242/300. Across 292,327 decisions, mean compute time was 1.15 ms and p95 was under 4.40 ms on the development machine.

On a separate 160 boards with the same complementary assignments, the new policy won 276/320 against Catanatron’s value-function player (86.25%, interval 82.8–89.7%). v_5 won 269/320 (84.1%, interval 80.9–87.2%) under the same schedule. The seven-win difference is small. Both versions won all but one of their games with three versions of the evaluated bot against that opponent.

Isolated experiments were less decisive than the full comparison. A conservative opening draft won 124/240 against the previous opening with the same updated midgame. Six four-road expansion variants won 172–179 out of 360 each against the current road policy on the same 180 boards, so the existing paid-road policy remains the default. Adding a next-round production forecast to the tactical search leaves won 197/400 against the cheaper deterministic search. The development-card purchase decision retains its separate dice forecast.

The local web API also completed a 465-action game on a temporary database with outgoing network connections disabled. Three new bots played with a scripted human seat running the previous policy. The game included 21 confirmed trades, 33 counteroffers and all four playable development-card types. These results cover simulation and the UI’s backend action path. Human play and tournament strength remain unmeasured.

### v_7 decision checks

- **Discard with a build in mind.** On boards 155000–155199 we replayed 980 natural v_6 discard obligations from identical hands. After discarding, v_7 could still pay for a city or settlement in 150 cases, compared with 122 for v_6. It gained 28 opportunities and lost none. This measures affordability before the robber moves. In one position it kept two wood, two wheat and two ore, using a wood port to cover the third ore for a city. Tune the retained-hand search in `discard.py`.
- **Price both sides of moving the robber.** A voluntary Knight can free an opponent's blocked city. A high-value steal can also pay for the bot's own final point. In 16 qualifying decisions from 240 independent games, the average chance of stealing a card that funded the finish rose from 36.5% to 52.4%. The best target with the actual hands revealed scored 55.1%. Only the evaluator saw those hands.
- **Time development cards around concrete builds.** With Road Building the finishing search follows both compulsory roads before testing the new settlement. Monopoly can take a smaller haul when it removes the resource a rival needs to finish. A city upgrade now discounts production under the robber. The isolated building change won 313/600 games, which is compatible with parity.
- **Trade before revealing points.** Across 320 paired games, 1,348 of 1,364 confirmed deals on point-building turns closed before the first point build with the sequencing change, compared with 943 of 1,389 previously. The change won 156/320 in isolation. An immediate win takes precedence over negotiating.
- **Adapt to draft order.** In 1,200 games with identical v_6 seats, first picks averaged 11.67, 11.26, 10.99 and 10.73 production pips in placement order. Return picks averaged 8.66, 9.14, 9.54 and 9.58. The first seat won 325 games, the second 293, the third 300 and the fourth 282. The global seat spread was consistent with chance (simulation p = 0.305). The new forecast considers the starting hand and when each seat first gets to build. Its isolated 303/600 result was inconclusive and added about 54 ms to the first pick.

For the reproducible positions run `test_v7_tactics`, `test_trade_timing`, `test_intelligence`, `test_development`, `test_land_strategy` and `test_opening_plan` with unittest. To repeat the full-game and seat comparisons after setup:

```sh
export PYTHONPATH="$PWD/.upstream/catanatron" PYTHONHASHSEED=0
.venv/bin/python -m evaluations.eval_strategy --candidate v_7 --baseline v_6 --start 170000 --seeds 600 --workers 6
.venv/bin/python -m evaluations.eval_strategy --candidate v_7 --baseline v_6 --cautious-table --start 172000 --seeds 240 --workers 3
.venv/bin/python -m evaluations.eval_positions --start 150000 --seeds 1200 --workers 4
```

The offline web action API completed a 466-action, 66-turn game with three v_7 bots and a scripted human seat. Blue won. The game included 28 confirmed trades, 42 counteroffers and all four playable development-card types. The test used a temporary database, blocked network connections, and reloaded a game with a legacy seat key. The median bot action including database work took 9.5 ms and the 95th percentile was 23.7 ms.

### v_7 held-out match results

Against frozen v_6, v_7 won 598/1,200 games (49.8%, paired bootstrap 95% interval 47.4–52.2%). It won 71/300 with one seat, 307/600 with two seats and 220/300 with three seats. All games finished. The 284,524 measured decisions averaged 2.29 ms with p95 below 9.80 ms. With a separate population that always refuses domestic trades after the proposer builds a city or settlement, v_7 won 252/480 (52.5%, interval 48.8–56.2%). All games finished. Neither comparison establishes an overall strength gain. v_7 became the default for its verified tactical behavior. v_6 remains selectable for a faster opening forecast.

### v_8 and DandyDrew’s game decisions

Drew Elliott describes saving for an early city when a particularly productive settlement makes the upgrade valuable. The v_8 purchase decision compares how often buying a card would delay a city until after the next turn, then weights that delay by the extra production available at the best upgrade and the estimated time left in the race. The weights and forecast horizon are our implementation choices. In the focused test, a hand of one sheep, two wheat and two ore buys a development card with an ore 4 settlement. Adding wood 8 and brick 9 to that settlement makes the bot save. With that same premium site and a rival threatening nine, it buys again. [Drew’s tournament Q&A](https://www.reddit.com/r/Catan/comments/1vlo4hi/i_won_the_usa_east_pirates_region_going_40/)

A fellow finalist described Drew’s eighth-pick wheat port in the 2024 US final as both a flexible position for Drew and a block on Xiao. v_8 applies a narrow version of that idea at the final pick. It compares each rival’s best immediate or one-road settlement with its best surviving alternative. On seed 5, Orange takes intersection 29 when Blue points its road toward that site. When Blue turns the same road toward 12, Orange takes 20 instead. The estimate uses public roads and terrain and only looks one road ahead. [Fellow finalist’s account](https://www.reddit.com/r/Catan/comments/1fcc1nc/i_just_played_in_the_2024_usa_national/) · [Championship result](https://www.catan.com/championships/catan-us-national-championship-2024)

To reproduce the focused decisions and the combined match, run:

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
.venv/bin/python -m unittest tests.test_development tests.test_opening_plan
.venv/bin/python -m evaluations.eval_strategy --candidate v_8 --baseline v_7 --start 209000 --seeds 350 --workers 6
```

Across 3,475 opportunities to buy a development card in 100 frozen-v_7 games, replaying each choice with the new purchase rule deferred 190 purchases and initiated 18 that v_7 passed up. The purchase change alone won 196/400 games in an initial comparison and 400/800 on separate boards. On another 200 drafts, the cutoff rule changed 23 final placements. These are measurements of when the decisions change. Strength is measured separately in complete games.

The combined v_8 policy won 333/700 against v_7 (47.6%, paired bootstrap 95% interval 44.9–50.4%). One v_8 seat won 35/175, two won 169/350, and three won 129/175. All games finished. Decisions averaged 2.58 ms, with p95 under 10.45 ms. On 60 additional boards against Catanatron’s value-function opponent, v_8 won 109/120 and v_7 won 110/120. At the v_8 release, v_7 remained the default. A separate offline web API game with three v_8 seats and a scripted v_7 human seat finished in 74 turns, including 28 completed domestic trades.

The cutoff check in `eval_last_pick.py` isolates the placement decision. On 400 boards, the rule changed the pick on 50. We played each alternative to completion with the same three continuation seeds per board and identical policies for subsequent moves. The last drafter won 34/150 with the cutoff and 27/150 with the original pick. Those 150 pairs share only 50 starting boards, so this small difference is exploratory.

### v_9 opening pairs

For every legal first pick, the bot plays through the intervening placements seven ways. Each rival has its own mix of preferences for production, ore and wheat, or balanced development. A visible first settlement changes that rival’s mix according to what else was available then. On the way back, simulated rivals value resources that complement their first settlement. Each pick removes that intersection and its neighbors. The acting bot scores the best remaining partner in each scenario and recalculates from the real board when its turn arrives.

On board seed 3, the strongest stand-alone score was intersection 15 (wood 6, sheep 5, wood 9). The bot chose 23 (brick 9, ore 6, ore 2). Five scenarios predicted 21 on the return (wood 4, sheep 8, wheat 3), and the other two predicted different fallbacks. In four-seat v_9 self-play it actually took 21, covering all five resources.

We recorded forecasts before observing the intervening moves on 200 frozen v_8 boards, using the same first settlement and opponent moves for both predictors. The fourth seat was excluded because it picks twice in succession. On the 600 remaining return picks, the most frequently predicted site matched the actual choice 376 times for v_9 and 214 for v_8. That forecast site was still legal 443 and 390 times respectively. The samples measure prediction against this bot population.

```sh
export PYTHONPATH="$PWD/.upstream/catanatron" PYTHONHASHSEED=0
.venv/bin/python -m evaluations.eval_return_draft --start 225000 --seeds 200
.venv/bin/python -m evaluations.eval_strategy --candidate v_9 --baseline v_8 --start 228000 --seeds 250
.venv/bin/python -m evaluations.eval_strategy --candidate v_9 --baseline v_7 --start 227000 --seeds 200
```

All 900 held-out games finished. v_9 won 251/500 against v_8 (50.2%, paired bootstrap 95% interval 46.4–54.2%) and 188/400 against v_7 (47.0%, interval 42.8–51.5%). The default selects the requested draft behavior. An overall win-rate gain remains unproven. On 20 fresh boards, median CPU time for the first pick was 61 ms for v_9 versus 46 ms for v_8. An offline web API game with one scripted human seat and three v_9 bots finished in 74 turns.

### v_10 coastal openings

Two captioned DandyDrew videos informed this experiment. In his world-final analysis Drew compares an inland wood/brick pick, a double-sheep 3:1 port, and the ore port actually selected. He favors the double sheep for development purchases and the effect on a rival's army prospects. He also explains why doubling the first settlement makes the actual ore port viable. In his wheat-pile game he describes prioritizing a first city and using the wheat port to keep buying development cards while retaining sheep. [World-final comparison, 9:20–12:18](https://www.youtube.com/watch?v=FL58dDpb4As&t=560s) · [Wheat-pile game, 5:08–6:30](https://www.youtube.com/watch?v=i4XBuR22FdM&t=308s)

The editable policy in `opening_plan.py` estimates how many city-plus-development or road-plus-settlement bundles the pair can sustain per 36 rolls. It reserves the recipe's resources before exporting surplus. It also considers upgrading the stronger settlement, discounted according to the projected shortfall for a first city. This compares the pair's specific port rates with ordinary bank rates. It is a steady-income approximation; robber targeting, negotiated deals and contested expansions can change the outcome.

We tuned the port weight in simulation using 80 paired boards (235000–235079). Of three weights tested before adding the projected-city branch, 0.12 performed best and preserved the existing draft regression positions. This is expert-informed heuristic tuning with simulated games. The videos supplied decision examples, not a move-by-move imitation dataset.

On seed 14, the first pick has ore 6, wheat 9 and brick 10. At pick eight v_10 takes wood 10 and ore 8 on a 3:1 port, passing up wheat 4, sheep 6 and wood 2 inland. Remove only that port and it takes the inland site. This counterfactual is covered by `test_opening_plan.py`.

On fresh boards 240000–240159 the final policy won 159/320 against frozen v_9 (49.7%, paired bootstrap 95% interval 48.4–50.9%). All games finished. Measured decisions averaged 1.38 ms with p95 under 4.90 ms. v_9 remains the default and v_10 is selectable.

### Evolutionary self-play league

Run `PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron" .venv/bin/python -m evaluations.eval_league` for the 3,584-game league. Each entrant starts from frozen v_10. Mutations change either the incentive to buy development cards or the resources valued at building sites. Four distinct bots play every qualifier board four times, rotating through all seats. The best two advance on total wins. Their head-to-head uses fresh boards, including one-against-three tables. An offspring inherits the winning parent's trait and the strongest compatible trait from the other family. The next match selects between that parent and the offspring. Finally the selected bot plays both frozen versions on separate held-out boards. Win shares are expected to average 50% across the balanced head-to-head schedule; uncertainty intervals resample boards within lineup groups.

In the four-way qualifier, the card-buying variant won 162/512 games, expansion 125, ore 114 and city-saving 111. Card buying beat expansion 261–251, then the offspring beat its card-buying parent 258–254. Neither playoff margin established superiority. The aggressive candidates also changed decisions covered by the focused position tests, including when to hold for a productive city. Two lower-risk follow-ups used quarter-sized adjustments or limited the extra card-buying incentive to seats without a knight in reserve or Largest Army.

The quarter-sized offspring became selectable as v_11. Against v_10 it raised the development purchase score from 5.0 to 5.75 and moved the five terrain weights slightly toward wood and brick. Across 4,086 legal purchase decisions replayed from 100 v_10 games, it bought in 161 additional positions, including 64 previously used for offers and 63 previously used to end the turn. All 74 existing tests passed. A scripted human seat and three v_11 seats completed a 77-turn offline web API game with 26 confirmed trades and all four playable development card types.

To reproduce its primary comparisons after setup:

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
.venv/bin/python -m evaluations.eval_strategy --candidate v_11 --baseline v_10 --start 259000 --seeds 256
.venv/bin/python -m evaluations.eval_strategy --candidate v_11 --baseline v_9 --start 260000 --seeds 256
.venv/bin/python -m evaluations.eval_strategy --candidate v_11 --baseline v_10 --start 265000 --seeds 384
.venv/bin/python -m evaluations.eval_strategy --candidate v_11 --baseline v_7 --cautious-table --start 266000 --seeds 160
```

Across all league and follow-up matches, all 6,656 games finished. The full-strength offspring tied v_9 (512/1,024) and won 528/1,024 against v_10. The knight-reserve alternative won 235/480 against v_10 and 254/480 against v_9. v_11 won 274/512 against v_10 (53.5%, board-paired 95% interval 50.2–56.8%) and 394/768 in the independent replication (51.3%, 48.3–54.2%). Against v_9 it won 267/512 (52.1%, 48.8–55.5%). Against v_7 under the cautious-trading condition it won 162/320 (50.6%, 45.9–55.6%). These are mixed-table seat-group win shares. In the two v_10 runs a lone v_11 won 77/320 (24.1%, equal-strength expectation 25%). The browser still defaults to v_9.

### v_12 practice opponent

At game creation, select v_12 for each bot seat to play that release. It searches for funded finishes, adjusts offers to each partner's observed replies and estimates hidden victory points from public card history. The [decision studies](DECISION_STUDIES.md) give reproducible positions, held-out results and full-game comparisons. The [DandyDrew exam](EXPERT_EXAM.md) replays opening picks, road directions, a port trade and a first-city decision on the recorded boards.
