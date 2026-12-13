# v_15 expansion and endgame study

v_15 is selectable for local practice. It changes return settlements, active-player trades, and the decision to negotiate before buying a development card at nine points.

## Decisions to look for

**Can this opening buy its third settlement?** On seed 13 the return choice was between node 21 (ore and sheep) and node 10 (brick, sheep and wood). Both leave a legal settlement one road away. Accounting for the opening hand, both settlements’ payouts and current port rates, the latter pair afforded the road and settlement after eight rolls in 14 of 28 sampled futures. The former managed it in two. v_15 takes node 10. The same deterministic roll samples are used for every candidate. Domestic trades, intervening rival construction, robber losses and discards are outside this estimate. The forecast contributes a discounted site value alongside the existing production, port, diversity and draft scores.

**Can we still pay for the house after a counteroffer?** With two wood, two brick, one sheep and two wheat, the seed-one bot can already pay for a road and a settlement. A counter asking for one brick and offering two ore breaks that sequence. v_15 cancels, builds the road and settles. An affordable city can justify taking a different deal, and port exchanges can supply missing cards.

**Can a trade finish the game?** On the practice game's last turn, Orange had eight visible points, a hidden ninth point, four sheep and no brick. v_14 buys a development card. v_15 offers two ore for one sheep. A legal acceptance gives Orange five sheep. It banks four for brick, keeps the fifth and settles for ten. When every seat declines, Orange still buys the development card. In the recorded game it drew a victory point. The offer gives it a second route without needing advance knowledge of the draw. The one-offer limit remains in force.

## Evaluations

* On 420 fresh boards, the first different return choice appeared on 36. We compared the picks by completing each branch with v_14 seats. With ordinary trades each pick produced a city or settlement by turn eight on 34/36 boards. The revised pick won 9/36 versus 10/36. With all domestic offers refused, the new pick produced a build by turn eight on 26/36 versus 21/36 and won 7/36 versus 5/36. These samples are small.
* On 240 other v_14 boards we inspected the first nine-point offer per board that differed. There were 59 such positions. Replaying both lines through the same turn with frozen v_14 responders, v_15 completed four deals versus two and won the turn 12 times versus ten. Two positions became immediate wins and none lost an immediate win. Most offers drew no deal.
* On 400 held-out boards, v_15 and v_14 swapped seats in paired games. v_15 won 55/200 as a lone seat, 203/400 with two seats and 148/200 with three. Its pooled win share was 406/800 (50.75%, board-paired bootstrap 95% interval 49.8–51.7%). All games finished. Mean decision time was 2.08 ms and p95 was below 7.40 ms. By their eighth turn, 1,293/1,600 v_15 seats and 1,291/1,600 v_14 seats had built an additional settlement. An overall increase in early expansion or win rate remains unproven.

* A second test rotated one evaluated seat through all four starting positions on 300 more boards with fixed opponents. Against three v_11 bots both versions won 29/100. Against the two mixed trading tables, v_15 won 31 and 38 games versus 32 and 38 for v_14. The paired win-rate difference was −0.33 percentage points (95% interval −2.00 to +1.00). All 600 games finished.

All 100 regression tests passed. A separate local web API game with a scripted human and three v_15 opponents reached ten points in 339 moves, including counteroffers and all four playable development-card types. A final refactor of the opening-route calculation reproduced all 1,280 setup decisions on 80 comparison boards.

An earlier candidate also waited on uncontested paid roads if its hand was below the discard threshold and had a low chance of affording the full expansion next round. Across 480 games that candidate tied v_14 and had fewer seats with a new settlement by turn eight (749/960 versus 778/960). We dropped that waiting rule.

## Reproduction

After setup, run these commands from the project directory with the release tags available locally.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
.venv/bin/python -m unittest discover -q
.venv/bin/python -m evaluations.eval_opening_builds --reference v_14 --candidate v_15 --disagreements-only --start 533000 --boards 420
.venv/bin/python -m evaluations.eval_finishing_offers --reference v_14 --candidate v_15 --start 539000 --boards 240
.venv/bin/python -m evaluations.eval_strategy --baseline v_14 --candidate v_15 --start 531000 --seeds 400 --workers 6
.venv/bin/python -m evaluations.eval_promotion --reference v_14 --candidate v_15 --start 535000 --boards 300
```

Tune the return-pick forecast in `opening_plan.py`, the build and confirmation decisions in `bot.py`, and the other seats’ estimated willingness to accept in `trade_policy.py`.
