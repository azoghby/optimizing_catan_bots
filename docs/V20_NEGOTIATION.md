# Fast 20.11 trade negotiation

Choose **Fast** at [Play the game](https://azoghby.github.io/optimizing_catan_bots/practice.html). New browser games now default to Fast. Saved Fast games use the new policy on their next decision. Advanced and Expert are unchanged.

## What changed

- Before posting an offer, Fast tests whether it would confirm a direct acceptance by at least one opponent whose public card count is sufficient. If none qualify, it takes a non-offer action. It can still decline a specific partner to avoid helping a leader win.
- When comparing prices, Fast protects immediate purchases and checks bank or port conversions and road-plus-settlement plans. It remembers the final terms of a counteroffer and suppresses the earlier rejected price.
- When responding, Fast checks that the proposer could hold both the originally advertised cards and the revised payment in the same hand. It uses public supply and hand sizes. It ranks beneficial counters using an estimate of how often the proposer would select them, and drops the selected counter if that estimate is below 12%.

The model uses the two public bundles and their differences. A positive label means the proposer actually selected that responder. A cancellation or another responder winning the deal counts as a negative. A regularized logistic regression trained on 92,148 archived simulator counteroffers (24,253 selected), with 10,618 validation and 11,180 test examples split by board seed. Test Brier score was 0.1778 versus 0.1932 for the constant training frequency. This measures prediction against historical bots. Human preferences remain untested.

## Paired self-play

Each pair uses the same board, focal seat, opponents and dice by roll index. Seats rotate. Only the focal bot changes. Counts below include its offers and its replies to other players. A closed counter means the proposer chose that specific player. Cancellations after a yes count offers with at least one direct acceptance.

| Opponents | Fast | Wins | Own deals closed / offered | Canceled after yes | Counters closed / sent |
| --- | --- | ---: | ---: | ---: | ---: |
| Mixed, 384 boards | 20.7 | 112 | 2,153 / 3,896 | 34 | 919 / 3,662 |
| Mixed, 384 boards | 20.11 | 114 | 2,101 / 3,727 | 18 | 875 / 3,235 |
| Three 20.7 bots, 192 boards | 20.7 | 56 | 1,186 / 2,070 | 25 | 541 / 2,205 |
| Three 20.7 bots, 192 boards | 20.11 | 54 | 1,205 / 2,045 | 12 | 501 / 1,900 |

Both won 168 of 576. The new policy gained 39 wins and lost 39. The reason for shipping is fewer interruptions and fewer cancellations after a direct yes (59 down to 30). The counter completion rate rose from 24.9% to 26.8%, but 84 fewer counters closed. Total own offers that closed fell by 33. No win-rate gain is established. The next test should measure whether human players want the bot to bargain more often.

Earlier screens used separate seed blocks starting at 28000000 through 28600000 in steps of 100000. They tested a retry after unanimous rejection, leader-aware responses, feasibility filters, public hand estimates, counter ranking, a stricter 18% cutoff, partner selection and checking offers before posting. None established a win-rate gain. The stricter cutoff closed 469 counters against 567 for the baseline on 240 boards.

## Reproduce

With the repository simulator environment active, use the following commands. The fitting step requires the local simulator trace cache under `.local/midgame-study/cache`. The game and paired evaluations use the checked-in weights. The runner reserves seed blocks and refuses overlaps, so use fresh starts on a machine that has run these blocks already.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron:$PWD/.local/v18/deps"
.venv/bin/python -m evaluations.fit_counter_value
.venv/bin/python -m evaluations.v20_cycle --start 28700000 --boards 384 --workers 5 pressure negotiation
.venv/bin/python -m evaluations.v20_cycle --start 28800000 --boards 192 --workers 5 --live-table pressure negotiation
.venv/bin/python -m evaluations.v20_report 28700000 28800000
```
