# V3 trade experiment

The local challenger `evaluations.goal_v3trade.Candidate` leaves V2.2 in place for bidding and non-trade actions. It checks the chosen confirmation, acceptance or counter against the recipient’s best newly funded purchase. With no current, compatible hand samples it keeps the original action. It also preserves immediate winning confirmations and Monopoly lines. A failed check uses an existing cancel or reject action. It does not discard other offers from the state or alter the adapter.

## What changes

For a rival showing at least six points, filter V2.2’s public hand samples to those that can supply the agreed payment. Price the best project separately in each world and average by sample frequency. Estimate each side’s improvement in reaching a city, open settlement, one-road expansion, one-road award or development purchase. Give extra weight to a Knight draw within two plays of taking Army. Count attainable bank imports at the cheapest rate that the actual surplus can pay. A saved import has less weight than newly funding a project. Include a premium for extra cards and spending first. All weights are hypotheses. The margin measures relative project progress in heuristic units.

The [ranked replay ledger](AUCTION_V22_RANKED.md) supplied three diagnostic examples. Before each execution V2.2’s estimated increase in immediate win probability was zero. A zero estimate can hide useful progress.

| Game and trade | Information available at execution | Margin and implication |
| --- | --- | --- |
| 3 / 217 | Our wood for brick and ore saved a settlement import and moved us within one card of a city. Half of the opposing samples saved an import to reach a new road endpoint. | −0.532, retain |
| 6 / 664 | Our sheep for two wood saved the eight-point rival a settlement import at an existing open site. We had no immediate expansion site. | +0.360, flag |
| 8 / 156 | We had nine actual points, including two hidden points. Our ore brought the recipient within one sheep of a draw while two Knight plays short of taking our Army. | +0.250, flag |

Across all 253 executions, 35 showed positive rival progress, 16 exceeded the threshold before proof exceptions and seven of those came from games we won. Margin-only p50/p95/p99/max on one local pass measured 0.001/0.531/0.937/1.231 ms. Execution can lag the decision. The replay probe uses fixed terms, filtered histories and no pending offer reconstruction. These flags measure exposure only.

## Historical confirmation decisions

Using all archived prompts from [the previous paired experiment](AUCTION_DEAL_LOOP.md), reproduce V2.2’s direct confirmation and features, then compare the challenger’s decision with the cached labels. Each root has two futures with V2.2 continuing after the intervention. These are overlapping historical panels, including the old fitting batches. Each row uses all eligible prompts separately.

| Panel | Changed | V2.2 wins | Challenger wins | Always cancel wins | Gained / lost |
| --- | --- | --- | --- | --- | --- |
| General | 0 / 199 | 135 / 398 | 135 / 398 | 130 / 398 | 0 / 0 |
| Late | 23 / 85 | 58 / 170 | 61 / 170 | 63 / 170 | 7 / 4 |

The late gain of 1.76 percentage points has a descriptive 95% board bootstrap interval of −2.35 to +5.88 points. Always canceling performed better there. **Keep this challenger experimental.** The test misses incoming offers, live counters and changes in later strategy. Next compare all live accepted prices with waiting, spending and a bank trade on fresh boards. Reconsider the six-point cutoff if too few decisions change.

## Reproduce

Use the [pinned local environment](OPENHEX.md) and repository root. The first command uses the 20 local V2.2 replays. The second requires the original local stress traces and checked-in labels. Neither starts new games.

```sh
python -m evaluations.goal_v3trade_audit
python -m evaluations.goal_v3trade_audit --panels
python -m unittest tests.test_v3trade tests.test_v2threat tests.test_v2win tests.test_rfinish
```
