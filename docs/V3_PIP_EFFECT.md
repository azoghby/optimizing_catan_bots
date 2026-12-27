# Does higher turn-six production track wins?

**Extra production alone was an unreliable objective.** Among 161 paired comparisons increasing installed production, the challenger gained and lost 28 wins each. Lower production coincided with more losses than gains. Policies also changed trade partners, development draws, timing and opponents' choices. Selecting comparisons by their realized production change cannot identify the causal value of a pip.

Run `PYTHONHASHSEED=0 python -m evaluations.v3_pip_effect` in the patched research environment with the completed local archives. This reads the ten pinned trace-bearing screens from panel1 through strategy192. The two earlier 64-board screens lack action histories. No later comparisons enter the report. No games are played.

| Challenger minus control at own turn six | Lost win | Same hero result | Gained win |
| --- | ---: | ---: | ---: |
| Lower pips | 39 | 75 | 21 |
| Equal pips | 160 | 4,677 | 147 |
| Higher pips | 28 | 105 | 28 |

These are raw comparisons across 1,632 boards and 5,280 paired comparisons. Only 181 boards have any change in pips. Installed capacity counts a settlement once and a city twice at each adjacent number's fair-dice frequency per 36 rolls. It ignores actual rolls and robber placement. The control is V2.2 except for learning128, which uses the population pricing policy. Pressure96 uses a separate opponent field.

## Weighting and uncertainty

Each board receives weight one, divided equally over its challengers before conditioning on pip direction or win flips. Resample boards within each panel 5,000 times with seed 922, keeping all arms together. Output rates are fractions with the estimate followed by the lower and upper 95% percentile bounds. Undefined ratios stay null. Raw matrix rows and columns follow the table above.

- Across all boards mean pip change was +0.038 [−0.041, +0.118] and net wins −0.70 percentage points [−1.80, +0.41].
- For production increases, the weighted net win change was −0.6 pp [−13.0, +11.2]. For decreases it was −14.1 pp [−28.6, +0.9].
- Conditional on both pips and hero result changing, the higher-pip arm won 58.9% [44.8, 71.8]. Counting duplicate challenger action histories just once per board gave 60.5% [47.1, 72.8]. Excluding learning128 and pressure96 gave 57.4% [44.5, 70.5].

The other slices reproduce exploratory checks for unchanged starting pips, site policies, saving policies, absolute changes of at least five pips and fewer draws. For each slice, divide board weight among qualifying variants only. The higher-net metric signs the win difference toward the higher-production side and includes unchanged win indicators as zero. These dependent slices served diagnosis only. No tests or intervals adjust for choosing among many experimental policies.
