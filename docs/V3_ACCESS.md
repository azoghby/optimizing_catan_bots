# Net card savings on trade refusals

[This isolated challenger](../evaluations/goal_v3access.py) asks whether both players can already finance the same purchase through the bank. In [the first panel](V3_TRADE_CASES.md), 27 of 65 first refusals never unlocked a measured rival build or draw in any affordable sample. In two loss examples a rival built the same city after rejection. An extra bank fee can matter, but the original comparison charged the entire avoided fee even when the rival surrendered two cards for one.

## Policy

Start with Auction V2.2. Keep the [v3trade](../evaluations/goal_v3trade.py) veto gate intact. Reconsider only a quote the gate would refuse. Preserve the original move whenever the proven finish, secure line, immediate win or playable Monopoly exception applies. Never manufacture a new trade, partner, price or fallback action.

For both players, use the same project menu, public bank stock, reachable sites and port rates. Score each project separately and keep the maximum. The hero uses its own resources. Weight rival results by observed sample multiplicity after excluding hands that cannot pay the quoted price.

- When the shortage falls to zero or one, keep the original project weight, halved for a remaining gap. A newly available road award still carries two points of weight.
- If the shortage remains zero, calculate the difference in cards left after paying for that project. This equals the net cards received plus the old bank fee minus the new fee. A fee is the number of cards paid in excess of one per import. A two-sheep payment for one wood saves two cards against a 4:1 bank, zero against a sheep port. An empty wood bank can turn the same exchange into a genuine unlock.
- Value a saved card at one sixth, capped at three cards. Halve this heuristic for projects still one short. The value of a saved card does not scale with the value of an already affordable award. Retain the original 0.06 per extra card as a floor, never an additive bonus. This avoids counting a surplus twice.
- Keep the original score multiplier for visible points and who spends first, and the 0.08 margin. A quote can only revert to the V2.2 choice. No new vetoes are possible at an identical prompt.

The one-card-short estimate assumes the missing input can arrive. The calculation covers one project at current prices, ignores the identities of leftover cards and does not solve multi-stage bank replenishment or reserve profitable later quotes. The second scoring pass adds work only at positive v3trade margins. This variant has no independent latency or strength result.

## Reproduction

With the [patched engine](OPENHEX.md) and completed panel1/v3trade archive, run the following commands.

```sh
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m unittest tests.test_goal_v3access tests.test_v3trade
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.goal_v3access
```

The audit [restores](V3_RESTORE.md) the common prefix and checks that both archived policies reproduce their choices. It then evaluates v3access in the same no-search mode and fails if it returns a third choice. The audit reads no outcome to determine a move and plays no continuation. It covers only the first changed prompt on each affected board. After a different decision, later positions and outcomes are unknown.

## Development exposure

All 65 first differences passed the checks. The candidate retained 59 refusals and restored six original trades, or 4.7% of the 128 boards. All six were in the 27-case group without any newly funded rival build or draw in the supported samples. It kept all 38 refusals where at least one sampled hand gained such access.

- Restored two of 27 off-turn acceptances, seeds 131003020 and 131003116. These are both city substitution examples that inspired the experiment.
- Restored three of 16 original confirmations, seeds 131003038, 131003067 and 131003080, and one of four returned counters, seed 131003050.
- Kept all 18 off-turn counter refusals.

In the six historical pairs, V2.2 alone won twice, v3trade alone won once, both won once and neither won twice. These are labels from the two original policies, not v3access wins. The examples were known during design. The result establishes narrow exposure and no evidence of higher winning strength. Use a fresh matched comparison before promotion.
