# V3 review of V2.2 trade timing

## Finding

**The main negotiation issue was price and counterpart response.** In the first 20 AuctionV22 matches, the client logged 20 explicit server refusals. Nineteen were attempts to decline or cancel an offer. The only refused acceptance was in game 5, a win. There were no logged refusals of proposals or confirmations. A missed response could still affect later play, and the cache cannot measure the value of an offer that disappeared before we answered.

Of 2,196 original one-for-two offers, 1,955 (89.0%) closed because all recipients declined, 163 were explicitly cancelled, 15 closed when the active player moved and 63 executed directly (2.9%). This accounting follows each original offer ID to its closing event. Counteroffers have separate IDs and can still execute after the original closes. An ordinary refusal by an opponent is evidence about their willingness or ability to trade. A failed submission to the server is a separate event.

## Timing and request accounting

The [20-game ledger](auction_v22_ranked.csv) covers the frozen client at `d0dbb83`. I joined each numbered local log to its replay by game ID, located the AuctionV22 player and checked that every logged successful move count equaled the replay's duration count. No departures were recorded. The client logged 8,490 successes and 20 explicit refusals, so refusals represented **0.235% of these 8,510 known outcomes**. Transport errors with no returned action result are outside this denominator.

| Player trade request | Successful | Refused | Share refused |
| --- | ---: | ---: | ---: |
| Propose, including counters | 2,986 | 0 | 0% |
| Reject | 3,537 | 9 | 0.25% |
| Accept | 144 | 1 | 0.69% |
| Cancel | 248 | 10 | 3.88% |
| Confirm | 164 | 0 | 0% |
| Total | 7,079 | 20 | 0.28% |

Count successful proposals, rejections and acceptances by the actor on their events. Count a cancellation only when its reason is `cancelled`. Automatic closure is a side effect. Count confirmations when our original executes or when we take a rival's counter as the current player. The other side can accept without the deal executing.

| Game | Result | Cancel refused | Reject refused | Accept refused | Maximum successful decision |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Win | 1 | 0 | 0 | 182 ms |
| 4 | Win | 1 | 0 | 0 | 341 ms |
| 5 | Win | 0 | 7 | 1 | 93 ms |
| 6 | Loss | 1 | 1 | 0 | 57 ms |
| 9 | Loss | 7 | 1 | 0 | 112 ms |

The other 15 games logged no refusals. Games 5 and 9 account for 16 of 20, split between a win and a loss. Nineteen errors say `Trade not found`. One game 5 rejection says `Must roll dice first`, consistent with a phase change. There is no request timestamp or trade ID on these log lines. A specific lost trade or exact race cannot be reconstructed.

The replay totals were 179,835 ms over 8,490 successful decisions, averaging 21.18 ms. The largest was 391 ms in game 3, which had no logged refusal. These totals cover the client decision after state and history reads. They exclude network waits, deliberate polling and failed submissions. The aggregate totals cannot recover p95 or p99, or establish whether the refused requests took longer.

## Where an offer can disappear

[The client](../evaluations/hexbridge/ladder.py) collects events and rechecks the state before acting on a trade. If it changed, the client restarts from the latest state. After that check, the server can still close the original on the last rejection or another action can end negotiations. A refused request triggers a one-second wait followed by a state refresh. Server rules keep the same action deadline through player trades. Repeated retries consume the time available for a compulsory move.

The current evidence favors keeping the refresh logic and investigating bid quality first. For a future authorized benchmark, record the trade ID, turn, event cursor, action type, decision time, network time, remaining deadline and refresh outcome locally. Exclude credentials and hidden cards. Measure how often a profitable response actually expires before changing the wait policy. The serialized local simulator cannot reproduce simultaneous replies on its own.

## Checks

The four tests in [test_v3_stale.py](../tests/test_v3_stale.py) use a scripted API and mocked clock waits. They cover an offer changing during event retrieval, a refused acceptance followed by a different offer, a live counter after the original vanished, and a refusal when the game has moved to the roll phase. They check request order and accounting. They do not assert that any one race occurred in a specific historical game.

Use the patched environment in [OPENHEX.md](OPENHEX.md). These checks require no account or public game.

```sh
.venv/bin/python -B -m unittest tests.test_v3_stale tests.test_hexbridge_counters tests.test_goal_clock
```

The private source material for the counts is the numbered client logs and completed replay cache under `.local/ladder/live22`. Only aggregate results are included here.
