# Public winner forecasts at six and seven visible points

**Use V3 cautiously as a ranking signal.** It improved on raw visible scores, but its highest-rated seat won about nine percentage points less often than predicted at both crossings. A fixed softening of V22 produced nearly identical log loss. No evidence here supports using an absolute V3 probability as a trade veto or optimizing its trade activity term.

## Forecasts

Six was observed on all 128 control boards. Seven was observed on 124, with no nonterminal sample in the other four games. Eighteen boards exceeded six on the first crossing and 18 exceeded seven on its first crossing. At turn end, 23 and 20 exceeded the respective cutoffs. The points baseline is deliberately simple and uncalibrated.

| Observation | Model | Log loss | Brier | ECE | Mean favorite probability | Favorite won |
|---|---|---:|---:|---:|---:|---:|
| cross 6 | points | 1.65579 | 0.89476 | 0.18003 | 73.5% | 37.5% |
| cross 6 | v20 | 1.22557 | 0.66043 | 0.08848 | 59.0% | 41.4% |
| cross 6 | v22 | 1.21184 | 0.65380 | 0.08353 | 59.7% | 46.9% |
| cross 6 | scaled | 1.18418 | 0.63953 | 0.07339 | 55.9% | 46.9% |
| cross 6 | v3 | 1.17940 | 0.63359 | 0.06227 | 56.3% | 46.9% |
| end 6 | points | 1.67227 | 0.89871 | 0.18287 | 74.1% | 37.5% |
| end 6 | v20 | 1.21466 | 0.65387 | 0.07738 | 58.5% | 43.0% |
| end 6 | v22 | 1.19487 | 0.64402 | 0.06889 | 58.8% | 46.1% |
| end 6 | scaled | 1.17081 | 0.63190 | 0.05291 | 55.2% | 46.1% |
| end 6 | v3 | 1.16415 | 0.62541 | 0.05456 | 55.8% | 46.1% |
| cross 7 | points | 1.46713 | 0.74965 | 0.13685 | 77.0% | 51.6% |
| cross 7 | v20 | 1.10059 | 0.58336 | 0.06145 | 66.0% | 54.8% |
| cross 7 | v22 | 1.11386 | 0.58750 | 0.06798 | 66.4% | 52.4% |
| cross 7 | scaled | 1.08457 | 0.57605 | 0.05090 | 62.2% | 52.4% |
| cross 7 | v3 | 1.08495 | 0.57608 | 0.05115 | 62.6% | 53.2% |
| end 7 | points | 1.45988 | 0.74604 | 0.13701 | 77.6% | 51.6% |
| end 7 | v20 | 1.08537 | 0.57739 | 0.06853 | 65.0% | 54.8% |
| end 7 | v22 | 1.09115 | 0.57716 | 0.05841 | 64.9% | 54.0% |
| end 7 | scaled | 1.06884 | 0.56817 | 0.04760 | 60.8% | 54.0% |
| end 7 | v3 | 1.06698 | 0.56655 | 0.05244 | 61.5% | 54.8% |

At six the V3 favorite's excess confidence was +9.4 percentage points, with a board bootstrap interval of [+1.7, +17.3]. At seven the excess was +9.3 [+1.5, +17.0]. The turn-end intervals were [+2.0, +17.5] and [−1.1, +14.5]. At the first two crossings V3 assigned an average 5.8 and 3.6 percentage points less probability to the third seat than its observed win rate. With 128 or fewer boards these seat splits are descriptive.

V3's paired log-loss gain over V22 was .03244 [.0072, .0588] at six and .02891 [−.0027, .0622] at seven. Against scaled V22 it was .00478 [−.0159, .0254] and −.00038 [−.0222, .0224]. The turn-end gains over scaled V22 also crossed zero. The comparison does not establish that the added economic features transfer better than global scaling.

### V3 probabilities by seat at each crossing

| Predicted range | At six, seats | Mean forecast | Won | At seven, seats | Mean forecast | Won |
|---|---:|---:|---:|---:|---:|---:|
| Under 10% | 163 | 5.8% | 7.4% | 195 | 5.0% | 8.2% |
| 10 to under 30% | 188 | 18.7% | 22.9% | 151 | 18.4% | 21.9% |
| 30 to under 60% | 111 | 40.7% | 31.5% | 84 | 43.2% | 31.0% |
| At least 60% | 50 | 76.4% | 76.0% | 66 | 76.0% | 74.2% |

The largest gap is in the middle. At the first turn end at or above seven, the 84 forecasts in the 30–60% range averaged 42.9%, and those seats won 28.6%. A blanket reduction in every favorite's probability risks damaging the already close high-confidence group. Separate tests should evaluate phase and uncertainty before converting this pattern to a policy.

## Design

Use one completed Auction V2.2 control game per board in [panel1](V3_TRADE_CASES.md). All seven comparisons shared these same 128 control games. Read only one copy, after verifying the paired manifest, trace digests, reports, changes and complete grid. No challenger positions enter the estimates. Each forecast scores the actual eventual winner among all four seats. No new games, fitting, choice of calibration scale or outcome-based filtering are involved.

The spectator follows each recorded action from setup. The engine replays the matched action stream to recover the visible events and removes private purchase and theft identities before the feature ledger sees them. Check public hand counts, development counts and Knights against a spectator view at each sample. Public titles and road lengths come from that view. The V22 designer expects one observer. Anonymous card counts stand in for all four seats, and both observer-only feature blocks, including the observer indicator and phase interactions, are set to zero. The scorer rejects nonzero private blocks. This evaluates **public projections** of the models. A player's original V22 or V3 estimate can use its own cards.

Use the first nonterminal state at which the table leader reaches or exceeds the given visible score. A two-point award can skip a threshold. If a move reaches both, it appears in both separate summaries. Also evaluate the first nonterminal turn end at or above each threshold. Turn ends better match training. Stop before a terminal result, and never substitute a terminal prediction for a missing observation. Do not pool the overlapping samples.

Compare a simple softmax with one logit per visible point, frozen [V20](../bots/v20_public.py), [V22](../bots/v22_value.py), V22 with the historical [0.859619 scale](R_VALUELEARN.md), and the frozen [V3 correction](V3_VALUE.md). V3 falls back to V22 outside leader scores four through eight. The repeated-board guard checks exact terrain and token layouts by hex coordinate across panel games and the 396 historical V3 cache groups, ignoring ports. The original V20 and V22 weights came from older Catanatron data. The guard covers the OpenHex calibration cache, not every historical Catanatron map. The fixed control panel has already been analyzed for strategy. Treat this as a transfer diagnostic.

Multiclass log loss uses natural logs. Brier sums squared errors over the four seats. ECE pools all four probabilities per game in ten equal-width bins. Top credit splits ties evenly. Intervals resample whole boards 10,000 times within each phase, with the same index draws for paired differences. The intervals describe board sampling in this local population. They do not address a shift to competitive opponents, multiple comparisons or model uncertainty.

## Reproduction

Use the [patched environment](OPENHEX.md), completed local panel and R-value feature cache with its original public archive. The evaluator does not retrieve remote data or write a model.

```sh
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m evaluations.v3_phase_eval
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m unittest tests.test_v3_phase_eval tests.test_v3_value
```
