# Catan Winter Project

Run `./setup.sh` once online with Git, uv, Node and npm installed. Then run `./play.sh` and open http://127.0.0.1:5071. Leave the terminal running while playing. The default table seats you as Red with three Winter bots, a base map, seven-card discard threshold and a ten-point target.

Click Start, then click an outlined intersection and an adjoining dashed road when your setup turn arrives. Use Offer trade after rolling to enter quantities for each resource you give and request. Each other seat can accept, decline, or send a counteroffer. Choose Counteroffer to edit the deal from your own perspective. The proposer can select an original acceptance, pick one of the revised deals, or cancel. Cards move only when the proposer confirms. The separate Trade menu handles banks and ports. Games are saved to games.sqlite. Bookmark the game URL to resume after restarting.

Start with `turn_search.py` to tune what Winter builds on its turn. `opening_plan.py` models the settlement draft, `land_strategy.py` scores locations and roads, and `development.py` decides when to buy or play cards. For trades, edit `trade_policy.py`. For robber moves, edit `intelligence.py` and `race_search.py`. Restart the server after editing. Each seat reconstructs its own beliefs from the game log and can make one domestic offer per turn. Catanatron supplies rules, map generation, storage, and the React board under GPL-3.0-or-later. setup.sh pins its commit. catanatron.patch integrates the trade controls, default seats and rules, and corrects trade validation and responder order.

Bot pace is saved in this browser. Slow waits three seconds before each bot action. Manual waits for Next bot move. The latest move appears beside the pace control, and a ring or outline marks the latest settlement, city, or road until the next action.

### Testing trade decisions

Run `.venv/bin/python -m unittest -v test_trades test_counter_offers` for focused trade positions and hidden-information checks. Run `.venv/bin/python eval_trades.py --start 3000 --seeds 200 --workers 6` to compare the working policy with the pre-trade-tuning revision in 400 games. The evaluator uses the same seeded board twice and swaps which two colors use each policy. Each seat plays for its own win. The report counts an offer as accepted if any responder accepted the original terms, and confirmed if the proposer selected either original or amended terms. The evaluator withholds counters from historical proposers, whose policy assumes all confirmations are on original terms. A build after a deal means the proposer built a piece or bought a development card before ending the turn.


### Comparing full-game strategy

From this directory, run these commands after setup:

```sh
export PYTHONPATH="$PWD/.upstream/catanatron${PYTHONPATH:+:$PYTHONPATH}"
.venv/bin/python -m unittest discover -v
.venv/bin/python eval_strategy.py --start 120000 --seeds 600 --workers 6
.venv/bin/python eval_strategy.py --opponent value --start 121000 --seeds 160 --workers 2
PYTHONHASHSEED=0 .venv/bin/python eval_card_memory.py --start 55100 --seeds 64
```

The evaluator loads the previous Winter policy from commit `95e4d8b`. To select a different historical opponent use `--baseline SHA`. Use `--candidate SHA` to evaluate a historical challenger. The value-function opponent uses the pinned upstream implementation with a separate simulation RNG. Each board is replayed with complementary seat assignments. Half the boards have two copies of each policy. The others pair one new bot against three old bots, then three new bots against one old bot. Equal strength implies a pooled 50% win share. The interval resamples whole board pairs within those two groups. Decision timings include observation and scoring and exclude engine execution.

In the earlier comparison of `95e4d8b` against `e1eff8a`, on seeds 73000–73199, all 400 games finished. The updated bots won 267 games (66.8%, paired bootstrap 95% interval 62.5–71.0%). The single new bot won 41/100 games against three baseline bots, two new bots won 143/200, and three new bots won 83/100. Across 101,147 new-bot decisions on this machine, mean time was 0.65 ms and the 95th percentile was under 2.30 ms. This measures the combined changes against the frozen policy. Human opponents and unrelated bot families were outside this comparison.


### What Winter plans

- During setup it estimates production over 12 and 24 rolls, including the starting cards and ports from a proposed pair. Three opponent models take their intervening turns in snake order and remove nearby sites under the distance rule. The local site's production still carries weight when the return pick is uncertain.
- After rolling it examines up to four builds ahead. Each branch can pay with multiple bank or port trades. Building a settlement can unlock a cheaper port on the next branch, and an upgraded city frees a settlement piece. Near ten points it also considers whether a legal Year of Plenty draw makes a finishing sequence possible. Branch and position limits keep decisions interactive and can miss longer wins.
- When comparing a development purchase with saving for another build, it can enumerate the next round's fair dice outcomes. This preserves the correlation between hexes with the same number. The estimate assumes current production and port access persist. Actual rolls, robber moves and trades can change the plan.
- Each bot follows up to 12 possible hand allocations from setup. Public trades, builds and hand sizes constrain those estimates. Hidden discards and thefts create alternatives. Monopoly values the possible hauls, including what each could buy. The robber compares blocks and steals against projected rival finishes using common dice and card samples. Its short forecast can miss multi-build wins and future negotiated deals.
- Trade responses estimate how much closer the offered cards take the partner to a feasible point. Paying a leader their last ore for a city can change the decision even when the same exchange is attractive against another seat.

The opening and time-to-build comparisons draw on Guhe and Lascarides' experiments with JSettlers. Work on multiplayer Monte Carlo search informed the use of bounded branches and repeated comparisons of rival outcomes. Winter combines these ideas with deterministic search over its own affordable builds. [Game Strategies for The Settlers of Catan](https://www.pure.ed.ac.uk/ws/portalfiles/portal/19351482/CIG2014_GS.pdf) · [Monte-Carlo Tree Search in Settlers of Catan](https://spronck.net/pubs/ACG12Szita.pdf) · [Optimizing UCT for Settlers of Catan](https://abdn.elsevierpure.com/en/publications/optimizing-uct-for-settlers-of-catan/)

On 2,673 held-out rival-hand snapshots, the full-history model's mean absolute error was 0.162 cards per resource. The two-round model's error was 0.490. Choices and estimates were made before the evaluator inspected the real hands. On 891 nonempty tables, choosing a Monopoly target by estimated volume missed the largest actual haul by 0.102 cards on average, compared with 0.553 under the two-round model. This measures target selection independently of whether anyone held a Monopoly card.

### Held-out results for the planning update

All 1,200 games against the immediately previous Winter finished. The new policy won 683 (56.9%, paired bootstrap 95% interval 54.3–59.5%). One new bot against three previous bots won 98/300 games, two new bots won 343/600, and three new bots won 242/300. Across 292,327 decisions, mean compute time was 1.15 ms and p95 was under 4.40 ms on the development machine.

On a separate 160 boards with the same complementary assignments, the new policy won 276/320 against Catanatron’s value-function player (86.25%, interval 82.8–89.7%). Previous Winter won 269/320 (84.1%, interval 80.9–87.2%) under the same schedule. The seven-win difference is small. Both versions won all but one of their three-Winter-seat games against that opponent.

Isolated experiments were less decisive than the full comparison. A conservative opening draft won 124/240 against the previous opening with the same updated midgame. Six four-road expansion variants won 172–179 out of 360 each against the current road policy on the same 180 boards, so the existing paid-road policy remains the default. Adding a next-round production forecast to the tactical search leaves won 197/400 against the cheaper deterministic search. The development-card purchase decision retains its separate dice forecast.

The local web API also completed a 465-action game on a temporary database with outgoing network connections disabled. Three new bots played with a scripted human seat running the previous policy. The game included 21 confirmed trades, 33 counteroffers and all four playable development-card types. These results cover simulation and the UI’s backend action path. Human play and tournament strength remain unmeasured.
