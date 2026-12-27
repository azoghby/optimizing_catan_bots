# Can the opening deny a rival's first expansion?

**Park the candidate.** The second free road changed on only one of 384 archived control boards. That is too little exposure to justify a full challenge. No changed move was played out. The observations below describe projected capacity, with no estimate of a win-rate effect.

## Where Auction gives up production

The setup audit reconstructed V2.2's two settlement decisions on each of 128 completed panel1 controls. All 256 matched. Each comparator starts from the actual prefix before that choice. The alternatives that maximize each column can differ.

| Opportunity | Boards with a higher alternative | Mean gap in pips over all boards |
| --- | ---: | ---: |
| Projected second home when choosing the first | 110/128 | 1.58 |
| First plus projected second home | 69/128 | 0.68 |
| Second home given the actual first home and rivals' picks | 60/128 | 0.80 |
| First expansion accessible with zero or one paid roads after choosing the return site | 94/128 | 1.20 |
| Rival expansion production denied by a middle return pick | 52/64 | 0.42 |

For each legal first anchor, average the pips of the second home chosen by V2.2's own projected draft replies. The selected anchor averaged 11.25 pips and forecast 9.02 more on the return. Actual returns averaged 9.20. Optimizing the second home in isolation often gives up immediate income on the first. The remaining pair gap also ignores resource mix, port access and startup cards. The logs cannot reveal intent.

For the return pick, weight expansion capacity by V2.2's chance of funding the roads and settlement by roll 12, including its startup grant and port rates. This assumes the best free road and leaves later picks unresolved. Separately, when five or six homes are down, one or two rivals have a full economy and both roads visible. Measure the largest rival's marginal loss from closing the selected vertex and its neighbors, including replacement routes up to two paid roads away. Discount for later placements with independent probabilities proportional to exp(return score / 0.04). A half-weight denial bonus, restricted to losing at most one pip of own income and one of expansion capacity, changed zero of these 64 return choices in the initial probe. The last return already has explicit denial scoring in V2.2.

## Isolated experiment

`evaluations.goal_v3race.Candidate` changes only the second free road, after at least one rival finishes setup. The first anchor, second settlement, first road and subsequent spending remain V2.2's. This separates road direction from the snake forecast and the draw-versus-expansion experiments.

1. Include sites already reachable via the first road so the second receives no extra credit for duplicating access. Use legal, unoccupied intersections one paid road away. Discount probable closures by pending return picks.
2. Across the opening model's 28 common dice sequences, check each completed player's first four own turns for ability to pay for a road and settlement. Use the actual second settlement's resource grant, both sites' payouts on the same rolls and their best port rates. Never use archived future rolls.
3. If a rival can take its best site first and lose value by our taking the target or a neighbor, that target pays us zero in that sequence. If we arrive first, add half the largest single rival loss. Give the rival its best surviving alternative including a two-road detour when funded within the horizon.
4. Keep the incumbent on a tie. Require at least 0.5 expected pips of improvement, with at least 0.5 attributable to competition compared with the same calculation without rivals. Allow at most one pip of loss in that uncontested calculation. The additional computation has a cooperative 75 ms fallback.

This approximation ignores trades, robber changes, discards, alternate purchases, bank depletion, two-road races against us and strategic rerouting. A rival may prefer building a city or a lower-yield port. The policy does not force a future purchase.

| Archive | Eligible second roads | Race changed a score | Changed direction | Same final direction after 120° rotation |
| --- | ---: | ---: | ---: | ---: |
| panel1 | 96 | 23 | 0 | 92 |
| trade256 | 192 | 49 | 1 | 188 |

Seat three finishes both placements before any complete rival pair, leaving 288 eligible prompts in total. All free and contested scores matched after rotation within 1e-8. The trigger matched in all 288 cases. The eight final direction differences were inherited from the unmodified V2.2 decisions. No extra symmetry differences appeared. Mean total decision times, including V2.2 and both orientations, were 21.3 ms and 20.3 ms respectively on the local run.

On trade256 seed 131006240 Red already had access to node 49 via the first road. The alternate road (5,16) also opens node 0, White's only one-road expansion, in place of (16,21) toward 43. Estimated gain was 1.14 pips without competition and 1.95 with it. The change survives rotation and credit for White's possible detours. This single example is a regression fixture, not validation of strength.

## Reproduction

Run with the patched research engine and completed control archives. The base audit measures placement gaps and road direction. The extended audit checks only road direction on trade256.

```sh
PYTHONHASHSEED=0 python -m evaluations.goal_v3race
PYTHONHASHSEED=0 python -m evaluations.goal_v3race --extended
python -m unittest tests.test_v3race tests.test_v3open tests.test_v3draft
```
