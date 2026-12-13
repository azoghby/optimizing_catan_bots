# v_16 practice study

v_16 uses public observations to estimate which rival might win before the observer's next turn. It uses those estimates to weight production blocks and to value closing a rival's last settlement site. It also checks the actual terms of dangerous trades and switches between a near-term expansion, a road award and development cards as the position changes.

## Reading the table

The finish estimate is a ten-coefficient logistic model fitted offline on 360 frozen v_15 games (seeds 561000–561359). Inputs include public points, the previous threat score, development-card count, readiness to build or claim an award, resource hand size, production and seat order. At runtime the coefficients are fixed Python constants. Each observer supplies its own inferred hands and publicly available board state. The model estimates the chance of each rival winning before the observer's next turn if the observer ends here. It was fitted to four-seat, ten-point games after a rival reached six visible points.

The audit recorded predictions at turn end before seeing subsequent moves. It scored the winner's rank on turns when a rival actually won before the observer acted again. Tied rankings share credit. Intervals resample boards, since multiple seats can observe the same ending.

| Held-out boards | Observer turns ending in a rival win | Pick by public VP | v_15 threat rank | v_16 finish rank |
| --- | ---: | ---: | ---: | ---: |
| 320 ordinary v_15 boards | 955 | 67.0% | 75.4% | 83.1% |
| 320 boards with two v_11 seats, observed by v_15 seats | 469 | 67.9% | 76.5% | 81.4% |

When a lower-scoring rival won, v_16 identified it in 51.0% of 206 observations on ordinary tables and 53.3% of 105 observations on mixed tables. v_15 identified it in 23.8% and 22.9%, respectively. The paired 95% intervals for the overall ranking gains were +4.8 to +10.7 and +1.1 to +8.8 percentage points. On ordinary tables a nine-point rival with at most two resources won before the observer's next turn in 20/176 observations (mean forecast 12.5%). With six or more cards that rose to 199/431 (forecast 45.2%). The highest probability band on mixed tables was overconfident, with a 65.6% average estimate and 54.8% observed.

The postgame review separately names a plausible finishing action. On another 200 boards, it called the exact action in 314/598 endings versus 286/598 for a simple fastest-build/award rule. It caught 43/139 road finishes and 9/60 winning development purchases. Multi-step wins, negotiated trades and unknown development cards remain hard to forecast. In the saved practice game at move 460, Red assessed Orange at 33%, White at 3% and Blue below 1%. Orange had eight visible points and one held development card. The review suggested a settlement; the recorded Orange win came from a development purchase.

## What changed in play

* **Robber.** Each destination and victim are evaluated across 64 shared futures. Opponents draw from one unseen development pool. Either rival can finish, including by funding a road and settlement or buying a hidden point. We compared the isolated revised robber with v_15 on 300 boards. They disagreed at the first eligible changed decision on 96. Across eight paired continuations per disagreement, the defender survived until its next turn 547/768 times versus 521/768 and won 119/768 versus 104/768. The win difference was +1.95 points (board-bootstrap 95% interval +0.39 to +3.65). A separate direct test of the higher defense weight alone gave +2.20 points, with an interval of −0.24 to +5.12. These are effects among selected robber disagreements.
* **Trades.** The responder estimates what each side can build after a deal, considering the active player's public offer, ports, possible hidden points and plausible resource hands. In the saved Orange example both Blue and Red reject the two-ore offer for a fifth sheep. Lower only Orange's public score to seven and both accept in replay. v_15 also refused the original offer. In a controlled position a nine-point rival offers a premium that leaves it one resource, no development cards and no direct scoring play; the trade funds the defender's city and v_16 takes it. The policy still falls back to caution when a small sample of possible hands misses a vital card.
* **Build versus block.** On the seed-8 test board, the rival at nine can settle at node 32. The defender chooses settlement 33 when the rival appears to have a settlement hand, and city 14 when the rival appears ready to upgrade. In 64 paired synthetic continuations with the settlement hand, closing node 32 let the defender survive 62 times and win 23 games; building the city lost before its next turn all 64 times. With a funded rival city, neither choice prevented the next-turn loss. Hands and public points were set explicitly for this diagnostic.
* **Change of plan.** On the seed-4 position, with two wood and one of each other resource, v_16 compares buying a card with funding the road and house through node 34. The one-round estimate is 51.8% with the current hand and 4.8% after buying the card. It builds the road. If a rival settles at neighboring node 33 first, the route closes and v_16 buys development. It also prices verified one- and two-road award routes. A rival extending Longest Road beyond reach removes that goal.

## Full games

On 400 held-out boards with seats rotated across 800 games, v_16 won 396 games (49.5%, paired board-bootstrap 95% interval 47.4–51.6%). All games finished. The mean decision took 2.96 ms, and the 95th percentile was below 11.45 ms. By their eighth turn, 1,273 of 1,600 v_16 seats had added a settlement versus 1,254 v_15 seats.

On the first 300 paired boards against frozen opponents, v_16 won 85 games and v_15 won 94 (difference −3.0 percentage points, 95% interval −6.33 to 0.00). Both versions played the same seat, board and opponents. Each of the three table types appeared 100 times. v_16 won six fewer games against three v_11 opponents, one more against the premium/cautious/reluctant table, and four fewer against the reluctant/normal/wheat-premium table.

We replayed the first 300 boards with individual changes switched off. Restoring v_15 land goals and development-purchase scoring recovered six wins (91/300), restoring its robber scoring recovered three (88/300), and disabling the new trade adjustment yielded the same total (85/300). These exploratory runs reuse the boards that exposed the drop. The next priority is distinguishing worthwhile expansion from spending on a road when buying development gives a faster route to ten.

A fresh 360-board check produced 92 candidate wins versus 94 reference wins (−0.56 percentage points, 95% interval −3.33 to +2.22). All 720 games finished. The two independent blocks together yielded 177/660 candidate wins and 188/660 reference wins. The evidence supports offering v_16 as a practice variant while retaining the existing default.

## Replaying disputed choices

On 96 frozen boards we found 44 first disagreements about buying development or taking a late-game action. Across three paired continuations each, v_16 produced an early city or settlement in 72/132 versus 63/132. The acting seat won 53/132 versus 54/132. On 240 frozen trade boards, 27 had an eligible late response change. Across six paired continuations per position, the proposing player won that turn 12/162 times with v_16's response and 18/162 with v_15's. The responding seat itself won 45/162 versus 48/162. Stopping the proposer can benefit a third seat. These replay studies substitute a single action, then use frozen players for both continuations.

## Reproduction

Run from the repo after local setup.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
.venv/bin/python -m unittest discover -q
.venv/bin/python -m evaluations.eval_threat_rank --start 561000 --boards 360 --fit
.venv/bin/python -m evaluations.eval_threat_rank --start 564000 --boards 320
.venv/bin/python -m evaluations.eval_threat_rank --start 565000 --boards 320 --opponent v_11
.venv/bin/python -m evaluations.eval_threat_rank --start 573000 --boards 200
.venv/bin/python -m evaluations.eval_defense_shadow --race-only --risk-penalty 105 --reference v_15 --finish --start 550000 --boards 180 --continuations 8
.venv/bin/python -m evaluations.eval_defense_shadow --race-only --risk-penalty 105 --reference v_15 --finish --start 554000 --boards 120 --continuations 8
.venv/bin/python -m evaluations.eval_trade_defense --reference v_15 --candidate v_16 --start 558000 --boards 240 --repetitions 6
.venv/bin/python -m evaluations.eval_plan_pivots --reference v_15 --candidate v_16 --start 591300 --boards 96 --repeats 3
.venv/bin/python -m evaluations.eval_strategy --baseline v_15 --candidate v_16 --start 567000 --seeds 400
.venv/bin/python -m evaluations.eval_promotion --reference v_15 --candidate v_16 --start 568000 --boards 300
.venv/bin/python -m evaluations.eval_promotion --reference v_15 --candidate v_16 --start 575000 --boards 360
```

A local API game with three v_16 bots and a scripted human seat finished at ten points after 482 actions. It included a counteroffer, a confirmed trade, robber movement, and Knight, Monopoly and Year of Plenty plays. The existing practice game's 11 bookmarks were readable after restarting the local server.
