# Opening tempo and off-turn settlement races

## Opening decisions

The opening chooser values hands that can pay for an early build without a domestic trade. It samples the first three opportunities to spend, using the second settlement's payout, the seat's turn order, production on matching rolls and whole bank or port exchanges. On the return pick it checks the network and legal settlement sites to price the first expansion. This estimate includes the new free road and counts at most two additional paid roads. Later placements, discards and robber blocks can change the forecast.

On board 91, Red opens on wheat 6, wood 5 and ore 9. Two return sites both give it wood, sheep and wheat. Point its opening road from 15 to 17 and Red takes the sheep 4 site, which has a one-road expansion available. The alternative sheep 10 site needs at least two paid roads. Point the first road from 15 to 14 and both sites have a one-road expansion. Red now takes sheep 10. All other placements stay fixed.

A first run screened 160 boards and completed 532 games. A separate run screened 320 boards and completed 996 games. On each board the evaluator records the first opening settlement where the changed scorer disagrees with frozen v_12, then plays both alternatives through to a winner. All subsequent choices use v_12. The ordinary market permits domestic negotiation. The closed market declines every domestic offer. Both allow bank and port trades.

| On the 89 fresh boards with an opening disagreement | Old wins | New wins | Paired difference in win rate, 95% interval | First city or new settlement by own turn five, old / new |
| --- | ---: | ---: | ---: | ---: |
| Ordinary market | 21 | 24 | +3.4 points (−8.6 to +15.1) | 65 / 69 |
| Closed market | 18 | 22 | +4.5 points (−7.1 to +16.1) | 39 / 39 |

The first 160 boards gave mixed results: 22 old versus 17 new wins at ordinary tables and 12 old versus 16 new wins at closed tables, each on 53 disagreement boards. The strength of this opening change remains uncertain.

## How much does starting on all five resources help?

On the 320-board sample, we also played the unaltered opening of each frozen v_12 seat once in each market. The 95% intervals resample whole boards, preserving dependence between seats.

| Market | Five starting resources | Four starting resources | Difference in win rate, 95% interval |
| --- | ---: | ---: | ---: |
| Ordinary | 119/414 (28.7%) | 165/741 (22.3%) | +6.5 points (+1.4 to +11.6) |
| Closed | 135/414 (32.6%) | 159/741 (21.5%) | +11.2 points (+6.0 to +16.5) |

Among four-resource seats, 27/34 missing wheat made a city or third settlement by their fifth turn at ordinary tables, falling to 7/34 when domestic trade closed. For seats missing ore the figures were 136/182 and 113/182. For seats missing brick they were 138/235 and 92/235. These are the same starts in different markets. A seat missing one resource may have different ports, rolls, roads, initial cards and production quality from a seat missing another.

A separate 180-board comparison rotates the opening seat, keeps its actual first pick, and chooses the best legal return site in each coverage group using the frozen policy. Both options existed on 114 boards. Exactly 45 boards were assigned to each actual opening seat. The qualifying counts for seats 1–4 were 24, 31, 29 and 30. All 66 excluded seats lacked a legal five-resource return, including two that also lacked a four-resource return. The comparison therefore underrepresents first-pick seats and excludes starts whose original settlement or later rival picks ruled out full coverage. All 456 matched continuations finished.

| Best available return on the same board | Five-resource wins | Four-resource wins | Paired difference, 95% interval | First city or new settlement by own turn five, five / four |
| --- | ---: | ---: | ---: | ---: |
| Ordinary market | 36/114 | 21/114 | +13.2 points (+4.2 to +22.7) | 77 / 81 |
| Closed market | 29/114 | 15/114 | +12.3 points (+2.7 to +21.5) | 54 / 50 |

Five-resource returns helped this frozen policy win across the eligible positions, even though their first builds were not reliably faster. Changing the second settlement necessarily changes its numbers, ports, roads, and possibly subsequent rival picks. This measures the real choice between those two sites. The result does not isolate a bonus for possessing exactly five resources.

## Who gets to spend the brick first?

The responder checks whether giving the active player a resource would fund a rival settlement at, or adjacent to, one of its own reachable sites. It looks at both seats' legal roads and sites, available pieces, other expansion options, port rates and the public estimate of the active player's hand. It also prices alternate counteroffer terms.

On board 5 Orange offers one wheat for White's brick. With the road facing 18–40, White accepts. Move just that road to 18–17 and the same brick would let Orange build a road and settle before White on its only reachable wood 6 / ore 12 site. White counters by asking for two wheat. Paying both would leave Orange without the wheat needed for the settlement. The regression supplies the same public hand estimate for both variants.

We screened 21,204 replies on 180 frozen v_12 boards and selected the first changed response on 24 boards. For each we played four matched continuations for each response. The proposer eliminated a currently reachable responder site on that turn in 80/96 prior branches versus 48/96 revised branches (−33.3 percentage points, board-bootstrap 95% interval −54.2 to −16.7). The responder won 26/96 versus 22/96 (−4.2 points, −12.5 to +5.2). This metric counts cutoffs whether the responder had been about to occupy the site or only had a path to it.

An independent sample screened 17,256 replies on 144 further boards and found 15 first disagreements. The proposer cut off a site in 65/75 prior branches versus 30/75 revised branches (−46.7 points, −73.3 to −20.0). Within its next two turns the responder actually settled a contested site in 8/75 prior branches versus 14/75 revised (+8.0 points, 0.0 to +16.0). Its wins were 19/75 versus 22/75 (+4.0 points, −9.3 to +17.3). All 342 continuations of the two trade studies finished. The cutoff reduction replicated. The overall win-rate effect remains uncertain.

## Reproduce

From the checkout containing these studies:

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
.venv/bin/python -m unittest -v tests.test_opening_races
.venv/bin/python -m evaluations.eval_opening_builds --start 330000 --boards 160
.venv/bin/python -m evaluations.eval_opening_builds --start 331000 --boards 320
.venv/bin/python -m evaluations.eval_opening_builds --compare-coverage --start 335000 --boards 180
.venv/bin/python -m evaluations.eval_site_trades --start 333000 --boards 180 --repeats 4
.venv/bin/python -m evaluations.eval_site_trades --start 338000 --boards 144 --repeats 5
```

Opening comparisons isolate the working `opening_plan.py` on a frozen v_12 player. Trade comparisons use the working chooser in the replying seat for one decision, toggle the contested-site cost and then return every seat to v_12. Within each pair the starting private state and chance seed match. The policy sees its own information and public observations only.
