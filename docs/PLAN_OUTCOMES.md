# Do delayed purchases happen later in the turn?

On 60 frozen v_17 self-play boards starting at seed 925000, we counted the first time each seat could make each purchase during its own post-roll turn at three to eight actual points. An available purchase can count once per turn, even if multiple trades are proposed. Different purchase categories can overlap. An eventual purchase can be at any legal location in that family.

| Available purchase | First action | Turns | Purchased by turn end |
| --- | --- | ---: | ---: |
| City | Player offer | 108 | 100 |
| Settlement | Player offer | 97 | 92 |
| Settlement | Road | 26 | 8 |
| Development card | Player offer | 310 | 92 |
| Development card | Bank or port exchange | 121 | 14 |

A trade before an affordable city or settlement usually preserved the purchase. A road before a settlement often displaced it. Only two of the 26 road choices involved a settlement site also reachable by another seat's current road network. That measure omits adjacent blocks and future roads. It says nothing about the rival's ability to pay.

## Matched comparisons

We selected road versus settlement after looking at the first 60 games. We kept all matching turns, including eventual winners and turns where both purchases happened. Each replay forces the recorded road or the existing midgame evaluator's representative legal settlement, then continues with frozen v_17 and varied trading styles. Both actions share sampled hands, deck and dice. Eight paired futures per position are useful for comparing groups and give little precision for a single decision. Positions are averaged within each board, then boards receive equal weight. Intervals resample qualifying boards 10,000 times.

| Sample | Qualifying boards | Positions | Paired futures | Road wins | Settlement wins | Mean settlement advantage in percentage points (95% interval) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Discovery | 21 | 26 | 208 | 103 | 122 | +8.04 (+0.60 to +16.07) |
| Fresh 60 boards | 23 | 30 | 240 | 83 | 105 | +8.33 (−0.54 to +18.30) |

On fresh boards, 44 pairs favored settling alone and 22 favored the road alone. The interval includes zero. These are conditional results for a specific set of decisions. They cannot establish a full-game win gain. On board 926003 move 168, settlement at 39 won five futures versus two for the road. On board 926009 move 399, the road won seven versus five for settlement at 33. Reviewers can use these contrasting cases to investigate why players disagree. Neither is an independently established mistake.

The next study should distinguish immediate road awards, new site access and simple extensions before looking at winners. Reserve fresh boards for validation and assess whole-game impact separately. Keep v_17 as the baseline.

## Reproduce

From the configured repository root with the v_17 tag available, run

```sh
export PYTHONHASHSEED=0 PYTHONPATH=.upstream/catanatron
.venv/bin/python -m evaluations.eval_plan_outcomes
.venv/bin/python -m evaluations.eval_plan_outcomes --worlds 8
.venv/bin/python -m evaluations.eval_plan_outcomes --start 926000 --worlds 8
```

Move numbers start at one. The first command also reports how often a skipped purchase occurred on an eventual losing seat. That is a descriptive count, since three seats lose each game. The paired comparisons use all qualifying seats regardless of result.

## What the roads actually did

Across the two samples, 41 of the 56 roads immediately took Longest Road. Seven opened a new site and five simply extended the network. Three other hands could directly pay for both purchases. These groups are mutually exclusive in that priority order, with direct affordability checked after the award and before new access. The initial results therefore cannot be attributed mainly to wasteful extensions.

The [experimental policy](../bots/road_site_candidate.py) considers turns at three through seven actual points with no rival visibly at eight or more. It keeps the road when both purchases fit directly in hand. Otherwise it selects the representative settlement, except that deferring an immediate award requires at least a 15 percentage point advantage in the forecast chance of funding the second purchase within four rolls. This margin is a hypothesis. The forecast holds the board and robber fixed and assumes continued access to the necessary bank stock. A rival can interfere before the next turn.

On 100 additional boards starting at 927000, 17 first qualifying decisions changed. Across 204 paired futures the road won 92 and settlement won 93. In 31 pairs only the road won and in 32 only the settlement won. The mean difference was +0.49 percentage points (95% board interval −7.35 to +8.82). The selection rule did not reproduce the earlier advantage. This analysis only covers the first time a settlement was available each turn. The whole-game policy can also act on later decisions.

Try board 925056 at move 188 with `./practice-turn.sh --example road --seed 42`. A road from 45 to 47 claims the award. Settling at 47 first gives a 79.2% estimated chance to fund the road within a round, compared with 38.6% to fund the settlement after buying the road. One more brick lets the seat pay for both, so the challenger keeps the original road. Those probabilities concern affordability, not winning.

```sh
export PYTHONHASHSEED=0 PYTHONPATH=.upstream/catanatron
.venv/bin/python -m evaluations.eval_plan_outcomes --classify
.venv/bin/python -m evaluations.eval_plan_outcomes --classify --start 926000
.venv/bin/python -m evaluations.eval_plan_outcomes --start 927000 --games 100 --challenger --worlds 12
.venv/bin/python -m evaluations.eval_midgame_gate --candidate 28483a1 --module road_site_candidate --references v_16 v_17 --start 928000
```

## Whole games

All 1,080 games completed on the 360 rotated mixed-table boards starting at 928000. The experimental seat won 110, v_17 won 110 and v_16 won 105. The paired difference against v_17 was zero (95% interval −1.11 to +1.11 percentage points). Against v_16 it was +1.39 (−1.94 to +4.72). Across 38,525 experimental decisions the measured 95th percentile was at most 8.1 ms. Neither comparison cleared the positive lower bound, so v_17 remains the practice baseline.

Replaying the four changed outcomes reproduced all four. The following are decisions made by the challenger, with the corresponding v_17 road in the same position.

| Board / move | Road | Settlement | Road effect | Outcome versus v_17 |
| --- | --- | ---: | --- | --- |
| 928091 / 354 | 37–38 | 39 | Award | Lost a win |
| 928117 / 241 | 25–26 | 26 | Award | Gained a win |
| 928149 / 416 | 43–47 | 43 | New site | Gained a win |
| 928345 / 272 | 32–33 | 32 | Award | Lost a win |

On 928345, settling first raised estimated follow-up affordability from 31% to 67%, yet that line lost the game. The forecast cannot tell whether the award will still be available or whether another seat can finish first.
