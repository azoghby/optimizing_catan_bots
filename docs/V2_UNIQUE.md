# Sites follow-up — rejected counters

`evaluations.goal_v2unique.Candidate` is an isolated successor to Sites. The frozen policy and adapter remain unchanged. This is a negotiation correctness check with no demonstrated win-rate gain.

## Decision rule

Sites prices a counter using its normal public evidence. Only if that final choice is a counter, Unique checks the current turn of the filtered event log for an earlier counter from this seat with an identical payment and request, explicitly rejected under its own trade ID. It then chooses the legal decline for the pending original. A different original ID cannot disguise the same refused price. The check resets at the turn boundary. It adds no new restrictions on changed quantities, other players' quotes, original offers, acceptances, winning confirmations or automatic closures.

The distinction matters because an original can remain open after its counter closes. The bridge projects responses to only the most recent original. When an older original is still open, the projected record can omit our rejected price. Rechecking the raw public messages fixes that gap without modifying hand estimates, simulations, or per-turn allowances. The check reads no rival hands, draw identities, future events or server state.

## Reference-engine reproduction

A synthetic post-roll fixture gives the active player two sheep and two ore and the responder two wheat. All offers and replies then use the local OpenHex reference engine and filtered seat adapter.

1. The active player offers one ore for two wheat, then one sheep for two wheat, leaving both offers open.
2. Both policies counter the earlier price with one wheat for one sheep and one ore.
3. The active player rejects that counter. Both originals remain live.
4. Sites offers exactly the rejected price again. Unique declines the older original. The engine accepts that action, and Unique does not resend the same counter when prompted for the other original.

A second fixture includes opening placements, a single-original control and the two-counter cap. Tests compare all 4,900 ordered pairs of legal one-card payments for one or two requested cards. Only the 70 exact matches are suppressed after rejection.

## Historical scale

I reconstructed standing originals and counters from the public trade events of the [97 completed leader games](OPENHEX_COMPETITION.md#sample), excluding departures. All seats are included. A counter targets an older original if its parent and a more recently opened original are both live. A repeat uses the same seat, same turn and same two bundles regardless of parent. The refusal test uses only events before the proposal. Execution is scored separately afterward.

| Public event | Count | Interpretation |
| --- | ---: | --- |
| Originals posted while another was live | 6,934 / 13,424 | Observed in 78 games |
| Counters addressed to older live originals | 1,500 / 8,157 | Observed in 25 games, 14 executed |
| Repeated counter prices | 448 / 8,157 | All addressed to a different original, 6 executed |
| Repeated after an explicit rejection | 132 / 8,157 | Observed in 24 games, none executed |
| Repeated after rejection within two attempts | 18 / 8,157 | Before conditioning on the adaptive allowance |
| Repeated after rejection by the four sampled leaders | 1 / 1,965 | Rare among these seats |

All six executed repeats followed automatic closure of the earlier price when the current player moved. That is why the new check requires explicit refusal. A blanket ban on repeated terms would also eliminate those examples. The ordinary Sites policy can independently decline a repeated price through its existing projected history.

**No older-original counter in this sample was explicitly refused.** The ordinary bridge also retained the rejected price in all 18 cases within the two-counter cap, so the existing bargaining module already had that evidence. Overlap is common, but the exact retry window from the fixture never appeared. The 132 historical repeats measure behavior of other policies. They are neither an estimate of how often Sites would trigger this guard nor evidence that it would have won more games. A refusal can become stale after a significant change to inventory within the same turn. The guard deliberately waits until the next turn to retry that identical price.

## Validation

The added check scans backward only to the last turn boundary and allocates a set of rejected IDs. Timing the predicate once on each of 8,157 historical counter prefixes gave a 2.0 μs median, 12.9 μs p95 and 27.8 μs p99 on the shared host. The longest suffix contained 416 events. One wall-time outlier reached 79.7 ms. These measurements exclude the underlying policy, network and adapter.

With the project and reference engine on the Python path, run the following offline checks.

```sh
python -m unittest tests.test_v2unique tests.test_v2privacy tests.test_v2integration
python -c 'from tests.test_v2unique import historical_sample; print(historical_sample())'
python -c 'from tests.test_v2unique import serial_sample; print(serial_sample())'
```

The historical command expects the existing local competition cache and manifest. The serial command uses twelve fresh boards from 98420000 through 98420011, rotating the hero through each seat against Normal, Mixed and the transfer table. Sites shadows each filtered decision independently. The harness compares the complete outgoing move and saved theft victim. Serial play rarely creates overlapping originals, so these games check for unintended changes outside the targeted edge case.

**All 4,343 paired decisions matched** across the twelve games, including 782 responses to other seats' trades and 45 counteroffers. All 20 focused tests passed. The reference-engine overlap fixture deliberately differs after the first rejection. Keep this isolated as a guard against duplicate traffic, pending evidence from asynchronous play.
