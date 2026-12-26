# Forecasting the opening draft

The original first-settlement projection assumes each rival follows one of three ranking styles. The rivals whose settlement we already saw will return **after** our second settlement. The intervening rivals are still unknown. A model of the local table's actual site choices might therefore matter more than inferred styles during this first choice.

## Learning rule

Use the same historical split as the [response study](V3_REPLY.md). Fit separate conditional logistic regressions to first and return picks from 100 completed four-seat competition games. Each of the 400 public choices per fit contributes a log likelihood over its actual legal menu. Ridge penalty 16. Input features are in [v3_pick](../evaluations/v3_pick.py). Resource pips, diversity, free resources, ports, joint city, road and draw inputs, repeated hex exposure and immediately usable recipe cards come from the candidate site and the player's own first site when present. Opposing picks determine the legal menu. No names, order IDs, site IDs, results, dice or later picks are inputs. The fit models behavior. It cannot tell whether copying the chosen site would win.

Reproduce with `python -m evaluations.v3_pick` in the local patched environment with the replay archive. The [snapshot](../evaluations/deal_data/v3_pick.json) includes the digest of all training designs and choice indices. Changed examples fail the exact snapshot check.

## Test on later public games

Use the incumbent's three style scores with its prior probabilities .55, .25 and .20 and a softmax temperature of .045 as a probabilistic comparator. This approximates its seven discrete drafts. The comparison uses no posterior update from observed first picks. Group the four seats per game when bootstrapping the mean log loss gain. The later group has 153 games or 612 picks per stage.

| Pick | Prior loss | Learned loss | Gain, 95% interval | Prior top choice | Learned top choice |
| --- | ---: | ---: | ---: | ---: | ---: |
| First | 1.972 | 1.528 | +0.443 [0.352, 0.529] | 39.9% | 48.2% |
| Return | 1.465 | 1.192 | +0.274 [0.215, 0.334] | 51.5% | 57.7% |

On the separate 20 historical V2.2 tables, return accuracy fell from 57.5% to 51.25%. The loss improvement on those returns was uncertain [−0.064,+0.346]. Repeated players can make the game-level intervals optimistic.

## Candidate

The [snake experiment](../evaluations/goal_v3snake.py) uses 14 deterministic stratified Gumbel draws per rival turn and site, shared across all our alternative first picks. Use a sampled ranking to remove occupied sites and their neighbors as each rival takes its turn. Keep the champion's own utility and return policy. Only the first three seats can change a first pick. In fourth position the return is immediate. Abandon the entire comparison on a 450 ms cooperative deadline. Increased scenario count and changed preference distributions are tested together. Predictive improvement alone earns no promotion.
