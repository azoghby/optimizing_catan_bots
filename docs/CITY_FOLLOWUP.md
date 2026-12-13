# Where should the next city go?

Upgrading either settlement costs the same cards and earns one point. The choice changes which resources arrive together on future rolls. Guhe and Lascarides studied Catan agents that compare the time needed for each legal build and how building it changes later prospects. We tested a narrow application of that idea after v_17 has already chosen to build a city. [Game Strategies for The Settlers of Catan](https://www.pure.ed.ac.uk/ws/files/19351482/CIG2014_GS.pdf)

The candidate subtracts the city cost, upgrades each legal site on a copy of the board, and enumerates the dice outcomes until the seat’s next turn. It checks the resulting cards and port rates against another city, a settlement, a road followed by a settlement, or a development purchase. For each site it uses the largest funding probability among the feasible projects, weighting a development purchase at 0.65 of a point build. It switches sites when the score increases by more than 0.06. The forecast holds the robber and board fixed and assumes imports are available. The full-game tests allow rivals to trade, block, steal and build.

On the seed-one test board, Blue can upgrade wood-11/brick-4/ore-9 or ore-6/wheat-12/brick-9. With two brick, four wheat and four ore the candidate prefers the second site. Adding one ore changes its preference to the first. This test isolates city placement after Blue has decided to upgrade.

## Try a recorded turn

Run `./practice-turn.sh --example city-site --seed 42` and open its URL with `./play.sh` running. You hold one sheep, three wheat and three ore. On this board v_17 upgrades wheat-11/brick-5/wood-4. The candidate upgrades ore-10/sheep-5/sheep-8. The near-term funding score rises from 0.223 to 0.329. Both lines won some of their 12 simulated futures. That single turn illustrates the decision and is too small a sample to settle it.

## Reproduce

After setup, run these commands from the project root:

```sh
export PYTHONHASHSEED=0 PYTHONPATH=.upstream/catanatron
.venv/bin/python -m evaluations.eval_city_followup --start 856000 --boards 128 --worlds 12
.venv/bin/python -m evaluations.eval_city_followup --start 857000 --boards 128 --worlds 12
.venv/bin/python -m evaluations.eval_midgame_gate --candidate d05c9be --module city_followup --references v_16 v_17 --start 855000
```

Each replay batch takes a uniform sample of one changed city decision per board where the two policies disagreed. The old and new sites play to ten points on the same simulated hidden hands and future dice. The separate whole-game comparison rotates the tested seat and opponent mix across 360 untouched boards. [Candidate policy](../bots/city_followup.py) · [Replay evaluator](../evaluations/eval_city_followup.py)

## Results

| Comparison | v_17 | City candidate | Paired difference (95% board interval) |
| --- | ---: | ---: | ---: |
| Wins from sampled decisions, first 128 source boards | 268/864 | 265/864 | −0.35 points (−3.24 to +2.55) |
| Wins from sampled decisions, second 128 source boards | 247/876 | 256/876 | +1.03 points (−2.63 to +4.79) |
| Bought development, settled or upgraded again by end of next turn, second sample | 253/876 | 265/876 | +1.37 points (−2.05 to +4.79) |
| Wins in fresh whole games | 111/360 | 114/360 | +0.83 points (−1.11 to +2.78) |

The forecast changed 198 decisions on 145 of 256 source boards. Across both samples the candidate won 521 of 1,740 futures and v_17 won 515. On whole games it also outscored v_16, which won 103 of 360. All 1,080 whole games finished and the candidate’s 95th-percentile decision time was at most 8.2 ms. The whole-game and follow-up differences are inconclusive. v_17 remains the practice recommendation. Future experiments can use the same evaluator to measure whether a city helps pay for an actual follow-up and whether that follow-up contributes to winning.
