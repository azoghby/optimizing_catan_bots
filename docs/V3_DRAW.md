# Does V2.2 miss chances to draw the last point?

**Occasionally, through the bank.** V2.2 missed three identified chances at nine actual points across two of 128 local control boards. There were no such misses in 20 archived V2.2 ranked games. No late draw in either sample displaced a deterministic finish found by the existing bounded search. Keep the [candidate](../evaluations/goal_v3draw.py) experimental. We tested whether it recovers legal opportunities, without estimating its effect on winning.

## Findings

| Acting-seat observations | Local panel1 control | V2.2 ranked |
|---|---:|---:|
| Completed games |128|20|
| Games with a qualifying purchase, bank exchange or pass |107|12|
| Own turns with at least one such decision at eight or nine |378|56|
| Late draws |74|10|
| Draws with an existing deterministic finish witness |0|0|
| Turns first presenting an unproven draw route at eight |15|1|
| Turns first presenting one at nine |26|3|
| First route estimated at 20% or higher |30|3|
| First route estimated at 50% or higher |5|1|
| Subsequent pass without a draw after an opportunity at eight |8|1|
| Subsequent pass without a draw after an opportunity at nine |3|0|

At eight all nine unattempted lines across both samples needed **two VP cards** and were passed over for cities. The largest estimated probability was 20%. In ranked game 20, roll 57, the estimate was 3.85%. A guaranteed ninth point and better production may be worth more than a small immediate chance. No direct road or city purchase was identified as the recurring problem. In ranked games 1, 8 and 14 the bot took all three nine-point chances at 50%, 27.3% and 25%.

### The three local cases

| Seed and table turn | V2.2 | Estimated one-draw VP chance | Experimental sequence |
|---|---|---:|---|
| 131003043, 56 | Four sheep for ore, then more bidding and a pass | 4/13 | Four sheep for wheat, buy |
| 131003043, 64 | Four brick for ore, then more bidding and a pass | 4/7 | Four brick for wheat, buy |
| 131003103, 56 | Ended with three wood, two brick and two ore | 1/3 | Two legal imports, buy |

The first two decisions already held ore and sheep. Buying another ore exhausted the only affordable import while leaving wheat missing. The same player eventually won on 72 by a road and settlement. These were real financing opportunities, not demonstrated lost games. The two decisions from that board are correlated and changing the first could remove the second. The last case needed two missing inputs, outside [the older one-input pass check](../bots/last_point.py).

## Guardrails

The candidate calls V2.2 first. Only a post-roll own-turn bank trade or pass at exactly nine actual points in a standard four-seat game can change. Require an unexhausted deck and at least one VP per four unseen cards. This is a provisional threshold above the initial 5/25 ratio. It was chosen during development and has no independent validation.

- On a destructive bank exchange, keep the same outgoing bundle and price. Change the import only if exactly one input is missing, the alternative immediately funds the draw, and the incumbent would leave no feasible bank route even after updating stock. Require the alternative in the current legal list.
- On a pass, check that the entire draw is funded at current rates and bank stock. Take the first legal import or buy directly. Replan at every prompt. No commitment is persisted.
- Leave bids, replies, purchases, development plays and other prompts untouched. Both [finish](../evaluations/goal_rproof.py) and [secure](../evaluations/goal_v2win.py) must abstain. These bounded searches cannot establish that no other winning line exists.

## Method and limitations

[The audit](../evaluations/goal_v3draw_audit.py) uses the completed panel1/v3trade archive's shared Auction V2.2 control once per board and all 20 [archived ranked games](AUCTION_V22_RANKED.md). Local actions replay with their original simulator streams, checked against the starting board and recorded winner. The acting seat's event stream is filtered before updating the ledger, including removal of other players' private purchases and uninvolved thefts. Public building points, awards, own hidden VPs, own hand, public imports, publicly played development cards and observed stock determine eligibility. A newly bought action card cannot be played immediately.

Evaluate the prefix before each post-roll paid road, settlement, city, development buy, bank exchange or turn end by this seat at eight or nine points. Check the existing [deterministic witness](../evaluations/goal_rfinish.py) before every observed draw or possible VP finish. Select the first positive-probability route without such a witness per turn. A missed attempt requires that the turn later ends with no buy since that decision. This avoids counting a preparatory import as a missed draw. A later draw counts as an attempt even if a stronger multiple-draw line was lost.

The probability model samples without replacement from all unseen development cards, including rivals' held cards. Cap buys by the public deck size. The estimate ignores inference about rival actions and holdings. It does not use a hidden deck order or assume a future Knight can be played this turn. Compare draw-only bundles and, at eight, one direct city, settlement or connected one-road expansion plus draws, financed at current rates. The check does not enumerate domestic confirmations, future trade opportunities, new port access, multi-stage bank replenishment or every possible title swing.

For the three flagged prompts, the archived V2.2 choice first reproduced in a filtered no-search replay. An independently reconstructed compatible simulator state validated the new choices. The test executed only deterministic imports, refreshing the acting seat's view and history each time. It stopped at a legal buy before drawing a card. All three reached that point. No policy game or ranked action was run.

## Reproduce

Use the [patched engine](OPENHEX.md), existing local panel1 and live22 archives.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1
python -m evaluations.goal_v3draw_audit
python -c 'from evaluations.goal_v3draw_audit import recheck; recheck()'
python -m unittest tests.test_v3draw tests.test_v2win
```
