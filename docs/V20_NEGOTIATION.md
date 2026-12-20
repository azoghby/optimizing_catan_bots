# Fast 20.11 trade negotiation

Both **Normal** and **Expert** use this negotiation policy in [browser practice](https://azoghby.github.io/optimizing_catan_bots/practice.html). Fast is the historical name used in the experiments below.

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

## Practice update — trading with a leader

Normal and Expert now discount the value of stockpiling against a front-runner.
The discount increases with the partner's estimated lead and proximity to
victory. A bigger threat elsewhere at the table softens it. A premium of extra
cards softens it too. A newly affordable plan keeps its full value, including
when the bot needs a port exchange. Immediate wins still take priority.

When responding, countering or confirming, the bot considers hands compatible
with the partner's payment. It compares the points they can fund before and
after the exchange, respecting port ratios and bank stock. It uses the larger
of this warning and the existing production forecast. Expert also lets a
simulated player on six or seven points negotiate when one card short of a
city or settlement, where the quick simulation could previously pass.

### Decision replay

On 40 Normal games from commit `0cc0f52` (seeds 56500000–56500039), the
baseline reproduced the action types on all 3,050 recorded replies with a
legal direct acceptance. Of 662 offers where the proposer had at least five
visible points and more visible points than the responder, direct accepts
fell from 125 to 101. Of the 24 changed accepts, 22 became counters and two
became declines. Below five visible points all 1,890 reply types stayed the
same. These counts measure replies, not completed trades or identical prices.

For those 24 positions we compared accepting with the revised reply, using
eight paired dice sequences per position and the revised Normal policy for
all subsequent moves. The responder won 18 of 192 continuations after
accepting and 21 after revising. The proposer won 85 and 76 respectively.
The other seats gained six wins. These were selected positions with repeated
continuations, so the results do not establish an overall win-rate gain.

## Per-opponent resource preferences

Each observer replays public bids into a separate five-resource profile for
each seat. A player asking for wheat while offering wood signals demand for
wheat and willingness to sell wood. A counter is read from the responder's
perspective. Refusing an equal-size deal is weak evidence weighted by how
often that seat could pay in the observer's plausible hands. Purchases,
completed deals and the end of that player's turn reduce stale evidence.
Profiles are game-local and reconstructed on resume.

The narrow policy adjusts the learned acceptance estimate by at most 20%
in either direction when comparing alternative payments for the same request.
It keeps the build protections and final confirmation checks. The broad
experiment also changes the initial ranking of proposals.

To reproduce the checks in the project environment, run

```sh
python -m evaluations.trade_preferences --start 57310000 --boards 80
python -m evaluations.trade_preferences --paired --start 57500000 --boards 160
python -m evaluations.trade_preferences --paired --broad --start 57500000 --boards 160
```

On 80 fresh baseline boards, the adjustment reduced mean squared error
(Brier score) on 2,152 legal one-for-one replies from 0.15890 to 0.15762.
The score improved on 63 boards and worsened on 17. Predictions use only
information available before replies. This measures willingness when a
player could pay, not the probability of completing a trade.

The paired checks change one seat and keep dice matched by roll number.
Half the boards include opponents scripted to demand a wheat premium or
to refuse ordinary deals. The rest use baseline bots. There are no human
games in these checks. On the 160-board repeat, broad ranking closed 884
deals against 894 for baseline and won 31 games against 35. It stays
experimental.

The narrow payment adjustment matched baseline at 894 closed deals and
won 34 games against 35. One baseline win became a loss and none moved
the other way. Both adjustments are evaluation-only. Neither is enabled
for practice. A better acceptance forecast alone does not justify changing
what the bot gives away.
