# Predicting a response to an opening trade price

The [17 ranked games](../evaluations/goal_sample.py) contain 2,853 original offers. At least one rival explicitly accepted 374 of these. Only 288 were executed at the advertised price. Another 76 transactions executed at a counterprice and are excluded from both direct-deal counts. Prices are linked by trade ID. Several players accepting the same offer count once.

The model is best used to rank feasible prices for purchases of similar value. It overpredicted direct deals in the full ranked sample and slightly underpredicted them on Expert's offers. A highly acceptable price may still be costly or help an opponent win.

## Evidence

I split the [100-game public archive](OPENHEX_COMPETITION.md) by whole game. The 44 training games exclude all 11 bot IDs participating in the final 17 matches, including everyone who could respond. Another 56 archive games shared at least one ID with the final sample and supplied a separate diagnostic group. No game crosses groups. Bot versions with separate IDs may share strategies. The final 17 games had already informed the broader research program and are held out specifically from this fit.

| Original offers | Count | Direct deals | Mean prediction | Constant log loss | Model log loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training | 2,992 | 16.34% | 16.37% | 0.4453 | 0.3400 |
| Archive diagnostic group | 10,867 | 7.20% | 12.30% | 0.2960 | 0.2390 |
| Ranked sample | 2,853 | 10.09% | 12.70% | 0.3433 | 0.3088 |
| Ranked excluding theoryv1 as proposer | 967 | 16.55% | 19.09% | 0.4486 | 0.4157 |
| Expert as proposer | 165 | 23.64% | 21.68% | 0.5644 | 0.4302 |

The constant predicts the training rate on every offer. Restricting it to theoretically payable offers gave ranked log loss 0.3486. The learned reduction from the unfiltered constant was 0.0345, with a 95% percentile interval of 0.0190 to 0.0521 across 5,000 whole-game resamples. Explicit acceptance log loss fell from 0.4087 to 0.3472 with a reduction interval of 0.0399 to 0.0842. These intervals capture variation between games, with correlated offers kept together. Repeated opponents and different policies limit extrapolation.

## Method and limits

Two ridge logistic regressions model any acceptance, then confirmation given acceptance. Their product predicts execution. The model uses the proposed bundles, visible points, the acting player's hand size, the public bank less the player's own holdings to derive rival supply, and rival hand sizes. It approximates the chance of a single hand containing the whole request by sampling without replacement. This estimate ignores production history and preferences. The features omit player names, hidden identities and future actions. Replay bookkeeping reconstructs each proposer's own cards as of the offer and transfers the public totals separately. Shuffling rivals' cards while preserving public hand sizes and the bank has no effect.

A counteroffer has different pricing dynamics. This model scores original prices only. It does not predict whether a particular rival will respond, whether a different bid would have cleared, how simultaneous offers interact, or how much a transaction improves win probability. Test decision changes separately using paired games.

## Reproduce

Follow [the competition archive instructions](OPENHEX_COMPETITION.md#reproduce) with the pinned IDs and cutoff, then use the 17 cached games from the field report. The fit uses NumPy. Scoring loads only the small local weight file and Python routines.

```sh
python -m evaluations.goal_fieldreport
OPENBLAS_NUM_THREADS=1 python -m evaluations.goal_response
python -m unittest tests.test_goal_response
```

```python
from evaluations.goal_response import score

price = (1, 0, 0, 0, 0, 0, 1, 0, 0, 0)  # Give wood for brick
direct = score(game.state, hero, price)
accepted = score(game.state, hero, price, outcome="accepted")
```
