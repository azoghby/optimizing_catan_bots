# Sites under variable request delays

The [fixed-cost exercise](V2_CLOCK.md) knew the request cost in advance. This [opt-in local exercise](../evaluations/v2jitter.py) estimates it from completed requests. It uses the unchanged Sites policy and the [live price adapter](V2_MENU.md). No hosted games, API calls or production integrations were involved.

## What the controller knows

At the start of an offer decision, take the nearest-rank 90th percentile of the last 24 completed request durations, including timeouts. Use at least 650 ms. Compute the earlier handoff allowance for one complete polling interval, eight requests, three 350 ms decisions and five seconds of headroom, with a 15-second floor. Add the candidate safety margin. A new bid is permitted only if the reported time remaining covers that total. An existing profitable confirmation remains available. Otherwise the seat can clear rejected prices with one regular action.

Only completed request times influence this estimate. The guard receives neither the next request cost nor the simulated connection state, seed or board. A test feeds two identical prefixes followed by different delays and checks that the guards agree until those delays have been observed.

### Synthetic conditions

- Each regular decision window has an independent base request time drawn uniformly from 250, 600, 900 and 1,400 ms. Each request multiplies the base by a uniform factor from 0.55 to 1.45. Outside a burst, each request has a 2.5% chance of starting a burst of two to six requests. During a burst each request adds 1,250 to 2,700 ms.
- Each read independently has a 0.5% chance of a seven-second timeout. Charge one second of backoff before retrying that read, with five consecutive failures aborting the run. Writes are never repeated. For a live price list the simulated state recheck has an 8% chance of a stale snapshot. Charge another complete state, events and recheck sequence until a stable snapshot. The harness charges for those reads without fabricating changes in opponents' cards or prices.
- Allow 250 to 3,900 ms for direct replies. An incomplete original with outstanding counters uses the four-second cap. Poll ticks cost 700 ms plus a state request and stop when twelve seconds or less remain. Each decision takes a synthetic 40 to 350 ms. Only decisions on the active Sites seat's own clock incur these charges.
- The model assumes the server receives the final POST halfway through its round trip. A **miss** means the server receives that move at or after the deadline. A **late response** includes all misses and also replies that return too late despite timely receipt. A **thin window** leaves under five seconds after the response. The return half of a successful final request is charged against the next window.
- The test counts windows with at least one active player trade. It continues after a simulated miss without enforcing server strikes or automatic moves. Delays are stress inputs. They are not estimates fitted to actual service traffic.

## Calibration

I collected unrestricted Sites decisions against Normal on seeds 8375000 through 8375003, one board per seat. Each margin saw 128 independent synthetic timing streams on each of those four fixed boards. A stream restarts at each window using the same seed across margins, so an earlier cut cannot shift every later delay. The rolling estimate retains its own observed history. Replaying a trace truncates the current negotiation at its first displaced bid or rejection and charges a regular move instead. The next window starts from the original recorded board sequence. This lets the exercise test thousands of timing paths, with no claim that later decisions are the ones the new policy would have taken.

| Extra reserve | Windows | Misses | Late responses | Thin | Retained deals |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 s | 10,751 | 5 | 6 | 53 | 4,532 |
| 3 s | 10,751 | 1 | 1 | 21 | 4,412 |
| 6 s | 10,751 | 0 | 0 | 3 | 4,246 |
| 9 s | 10,747 | 0 | 0 | 0 | 4,096 |
| 12 s | 10,721 | 0 | 0 | 0 | 3,919 |
| 15 s | 10,658 | 0 | 0 | 0 | 3,739 |

Before calibration I chose limits of 0.1% missed receipts, 0.25% late responses and 1.25% thin windows. These are experimental criteria. Among eligible candidates the rule retains the most deals, breaking ties toward less reserve. All six qualified, so the primary choice was **zero extra seconds**. After seeing calibration I added a separate sensitivity check using the smallest reserve with zero observed calibration misses, **six extra seconds**. Both choices were frozen before testing them on the held-out traces.

## Independent timing traces

The validation set used different seeds, 8376000 through 8376007, four Normal and four [transfer-field](../evaluations/v2field.py) boards. Each policy faced 128 new timing streams per board. These are 1,024 simulated timing paths per arm on eight boards, not 1,024 independently played games.

| Extra reserve | Windows | Misses | Late responses | Thin | Retained offers | Retained deals | Read timeouts | Stale refreshes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 s | 18,940 | 9 | 16 | 115 | 61,739 | 6,683 | 2,701 | 3,474 |
| 6 s | 18,934 | 0 | 0 | 5 | 54,569 | 6,169 | 2,461 | 2,992 |

Nine distinct timing paths had a modeled miss with no additional reserve. That is 0.048% per negotiation window and 0.88% of timing paths. The six-second setting had no observed misses and retained 514 fewer deals, a 7.7% reduction. It generated fewer requests, reducing its exposure to retries. Windows share boards, opponents and recent latency history, so treating them as independent player games would give misleading precision.

A second diagnostic replay tracked the requests inside each missed window. Four contained read timeouts, six contained extra state refreshes, and two contained both. Eight of the nine had at least one of these complications. This is co-occurrence evidence. It does not show that removing a particular retry would have avoided the miss.

## Closed-loop verification

A separate 16-game run used eight further matched boards, 8376100 through 8376107. The first four had transfer opponents and the last four had Normal opponents. Unlike trace truncation, the engine executed each selected move and allowed all later choices to change. Each policy used one deterministic timing stream per board. The reference engine accepted all moves. The active offer and deal totals were checked against the engine's public trade log.

| Extra reserve | Active offers | Active deals | Windows | Misses | Late responses | Thin | Minimum response headroom |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 s | 661 | 75 | 195 | 0 | 0 | 2 | 3.550 s |
| 6 s | 526 | 73 | 193 | 0 | 0 | 0 | 10.215 s |

Both settings survived these particular closed-loop games. A difference of two trades on eight boards cannot establish a reliable cost in wins. The trace results show how achievable deals and risk vary under repeated changes to timing, while the smaller closed-loop check confirms that the resulting moves are executable.

**Recommendation.** Keep the six-second setting as the conservative option for a future instrumented trial. The leaner setting met the original criteria and retained more opportunities. A future trial should measure actual request and retry durations and transaction receipts before choosing between them. This exercise does not reproduce a write with uncertain success, a changing response list, opponent deadlines, server strikes, or client/server clock skew. It never posts to OpenHex.

## Reproduction

Use the [pinned ladder environment](OPENHEX_RESULTS.md). The first command after the unit tests regenerates 12 Sites games and sweeps the timing traces. The second runs the 16 independent verification games. No saved games or API credentials are needed.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest tests.test_v2jitter
python -m evaluations.v2jitter --repetitions 128
python -m evaluations.v2jitter --closed 6000
```
