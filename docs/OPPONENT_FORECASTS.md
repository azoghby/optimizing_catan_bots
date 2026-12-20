# Opponent forecasts

These experiments use public positions and action history from four-player
Normal games to ten points. The practice site still uses the incumbent bots.
The saved coefficients in `evaluations/opponent_models.json` contain no game
logs. Training used 240 games from seed 57900000. The next 80 were used for
development. A separate 160 games from seed 58000000 provided these checks.

## What a trade tells us

The first purchase after an offer can be a road, settlement, city, development
card or no purchase before the end of the turn. This includes free roads.
On 7,051 offers the board alone identified the next outcome 58.2% of the
time. Adding the price raised this to 60.7%. On the separate task of predicting
what happens after agreement, the model with history identified 65.1% of
3,754 next outcomes, compared with 64.3% using the position and final terms.
The largest class was no purchase (41.8% of agreements). The outcomes include
turns with further trades, so none of these measures identifies a trade's
causal effect.

The style label uses road builds and development purchases with 20% decay
per completed own turn. A two-to-one imbalance marks a specialization, with
hybrid and insufficient-evidence states. It is descriptive. A player who
just bought several development cards may now want to build roads.

The conversion history credits at most one trading turn when a later city
or settlement uses a type of card received. On a subsequent deal, players
with at least two prior conversions gained visible points that turn in
213/587 cases, versus 1,134/3,167 for everyone else. This difference is too
small to justify a blanket penalty. The fuller history reduced mean squared
error for predicting a score after agreement from 0.1301 to 0.1252. The
experimental bot applies a bounded warning to leaders and keeps the larger
of this warning and its existing trade-risk estimate.

## Short-term threats

At rolls where someone shows five points or more, predict whether each seat
wins before eight more turns end. The current turn counts. In 1,274 snapshots
where someone won in that window, the public ranking picked the winner 889
times. The new board model picked 895. The history model picked 907 but was
less accurate on the earlier development set. We used the board model for
the robber experiment. Overlapping snapshots from one game are correlated.

## Paired policy checks

Across two blocks of 128 boards, the focal seat won 56 times with the
baseline, 56 with the robber adjustment, 60 with the trade adjustment and
60 using both. The four added wins came on the same seeds for trade alone
and both. No baseline wins were lost. With only four changed results these
runs are preliminary. They do not measure performance against humans.

## Reproduce

Use the environment in [the v20 guide](V20.md#reproduce). Use unused paths
for the two trace files. The generator refuses to overwrite them.

```sh
.venv/bin/python -m evaluations.opponent_games .local/training.gz
.venv/bin/python -m evaluations.opponent_games .local/confirmation.gz --start 58000000 --games 160
.venv/bin/python -m evaluations.opponent_forecasts .local/training.gz .local/models.json --holdout .local/confirmation.gz
.venv/bin/python -m evaluations.opponent_policy --start 58100000
.venv/bin/python -m evaluations.opponent_policy --start 58200000
```

Use `--mode trade` or `--mode robber` for individual comparisons. Only the
focal seat changes. Each pair uses matching dice by roll index. Half the
boards include opponents with scripted trade preferences.

To inspect an open reply in a local practice save, run
`python -m evaluations.opponent_policy --save PATH --index ACTION_COUNT`.
Use the checkpoint just before the reply. This requires a full local save.
Keep it private. The output separates the general model from the responder's
sampled Longest Road and finish risks. A low statistical score can coexist
with a verified winning line on the board.

## Larger trade-only check

Run this from the repository with the same Python environment. Choose an
unused output prefix. The trial writes one public baseline trace per seed
and a separate results file containing the first changed action and both
win indicators.

```sh
.venv/bin/python -m evaluations.opponent_trial .local/paired --workers 8
.venv/bin/python -m evaluations.opponent_trial .local/paired --audit
.venv/bin/python -m evaluations.opponent_trial --inspect 58300008
.venv/bin/python -m evaluations.opponent_forecasts .local/paired.gz .local/expanded.json --train 768 --compare evaluations/opponent_models.json
```

The new trial fixes the original model and varies only the focal seat's
trade replies. Both policies follow the same moves up to the first changed
reply. When a reply differs, the candidate game runs independently from
the start. When every reply matches, the deterministic game is shared.
The audit counts only the first change per board. Its two-sided paired sign
test uses the wins gained and lost, excluding unchanged outcomes.

For example, on board 58300008 Orange offered two brick for wood and sheep.
Red originally asked for a third brick. The experiment dropped the counter
because Orange was still predicted to score. That estimate is conditional
on agreement. It does not tell us whether Orange could have scored anyway.

The expanded fit uses the first 768 public traces. The last 256 are held
out for a direct comparison against the saved 240-game model. These traces
come from the baseline bots only. The trade trial evaluates the original
coefficients, not the expanded fit.

On seeds 58300000–58301023, the original trade experiment won 248 times
versus 249 for the incumbent. It gained six wins and lost seven (two-sided
paired sign test p = 1). Against normal opponents it won 136 versus 135.
On the mixed tables it won 112 versus 114. Of 114 boards with different
replies, 67 first diverged when a counter became a refusal. Another 26
changed acceptance to a counter, 12 changed the price of a counter, six
changed acceptance to refusal and three changed refusal to a counter.
The earlier four-win gain did not repeat. Keep the existing practice policy.

The held-out comparison used 10,990 offers, including 5,698 agreements.
Accuracy for the next purchase after agreement went from 65.90% to 66.13%.
Mean squared error for scoring after agreement fell from 0.11748 to 0.11710.
Accuracy before agreement slipped from 62.59% to 62.50%. The new threat
ranking picked 1,495 of 2,040 near-term winners, one more than the earlier
fit. Its probability error increased from 0.03730 to 0.03769. These are
repeated observations from the same boards, not independent games.

A second matched trial used the expanded coefficients only on the final
256 boards. Reproduce it with

```sh
.venv/bin/python -m evaluations.opponent_trial .local/refit --models .local/expanded.json --start 58300768 --boards 256
```

The expanded fit won 59 games versus 60 for the incumbent on those boards.
The original fit won 58 on that same subset. The expanded policy changed
33 games' replies and lost one incumbent win. The difference does not
support enabling either experiment. In the White replay the expanded fit
still put no purchase first, while the tactical check correctly flagged
the two-road capture. The concrete board check remains important.
