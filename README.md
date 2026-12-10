# Catan Winter Project

Run `./setup.sh` once online with Git, uv, Node and npm installed. Then run `./play.sh` and open http://127.0.0.1:5071. Leave the terminal running while playing. The default table seats you as Red with three Winter bots, a base map, seven-card discard threshold and a ten-point target.

Click Start, then click an outlined intersection and an adjoining dashed road when your setup turn arrives. Use Offer trade after rolling to enter quantities for each resource you give and request. Each other seat can accept, decline, or send a counteroffer. Choose Counteroffer to edit the deal from your own perspective. The proposer can select an original acceptance, pick one of the revised deals, or cancel. Cards move only when the proposer confirms. The separate Trade menu handles banks and ports. Games are saved to games.sqlite. Bookmark the game URL to resume after restarting.

Start with land_strategy.py for opening placements, build priorities, ports and expansion roads. Edit development.py for buying and playing cards, intelligence.py for robber targets and threat estimates, and trade_policy.py for pricing trades. bot.py compares the legal actions. Restart the server after editing. winter.py supplies the acting seat’s cards, the board, public scores and hand sizes, legal choices, and estimates from recent visible actions. A rejected offer can still be worthwhile. The bot limits itself to one proposal per turn. No shared bot memory or network calls. Catanatron supplies rules, map generation, storage, and the React board under GPL-3.0-or-later. setup.sh pins its commit. catanatron.patch integrates the trade controls, default seats and rules, and corrects trade validation and responder order.

Bot pace is saved in this browser. Slow waits three seconds before each bot action. Manual waits for Next bot move. The latest move appears beside the pace control, and a ring or outline marks the latest settlement, city, or road until the next action.

### Testing trade decisions

Run `.venv/bin/python -m unittest -v test_trades test_counter_offers` for focused trade positions and hidden-information checks. Run `.venv/bin/python eval_trades.py --start 3000 --seeds 200 --workers 6` to compare the working policy with the pre-trade-tuning revision in 400 games. The evaluator uses the same seeded board twice and swaps which two colors use each policy. Each seat plays for its own win. The report counts an offer as accepted if any responder accepted the original terms, and confirmed if the proposer selected either original or amended terms. The evaluator withholds counters from historical proposers, whose policy assumes all confirmations are on original terms. A build after a deal means the proposer built a piece or bought a development card before ending the turn.


### Comparing full-game strategy

From this directory, run these commands after setup:

```sh
export PYTHONPATH="$PWD/.upstream/catanatron${PYTHONPATH:+:$PYTHONPATH}"
.venv/bin/python -m unittest discover -v
.venv/bin/python eval_strategy.py --start 73000 --seeds 200 --workers 6
```

The evaluator loads all three original policy modules from commit `e1eff8a` (tag `winter-strategy-baseline-e1eff8a`). Each board is replayed with complementary seat assignments. Half the boards have two copies of each policy. The others pair one new bot against three old bots, then three new bots against one old bot. Equal strength implies a pooled 50% win share. The interval resamples whole board pairs within those two groups. Decision timings include observation and scoring and exclude engine execution.

On held-out seeds 73000–73199, all 400 games finished. The updated bots won 267 games (66.8%, paired bootstrap 95% interval 62.5–71.0%). The single new bot won 41/100 games against three baseline bots, two new bots won 143/200, and three new bots won 83/100. Across 101,147 new-bot decisions on this machine, mean time was 0.65 ms and the 95th percentile was under 2.30 ms. This measures the combined changes against the frozen policy. Human opponents and unrelated bot families were outside this comparison.
