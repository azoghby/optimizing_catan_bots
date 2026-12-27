# Production lead and robber placement

**Experimental only.** One of 492 archived placements changed across 128 V2.2 control games. Skip a dedicated promotion panel at this exposure. No alternative was played out, so there is no estimate of win-rate impact.

## Question

[V3 production](V3_PRODUCTION.md) found an association between relative income by turn six and winning. Could an early robber redirect blunt an unusually strong economy without sacrificing a more important block? Existing scoring already accounts for resource dependencies and includes learned pressure as the game advances. The separate V3 block experiment considers Knight timing and same-victim alternatives. This experiment leaves the Knight decision intact and requires both a new victim and a new tile.

## Rule

Start with Auction V2.2's legal placement. Compare gross production from public buildings, counting cities twice and ignoring the outgoing robber. A rival must lead every other player, including us, by at least four pips, hold a resource, and show at least as many points as the original victim. Skip if the original hex already hits the leader. Require a legal theft against that leader on a hex denying at least three of their pips, no own production on the hex, and enough current bank stock for full claims on that number and resource.

Use only four-seat games to ten with forecasts and block planning enabled. Restrict the acting seat to two through five actual points, no held development cards and at most six resources before theft. These limits keep immediate winning sequences outside the intervention. Keep V2.2 when any rival has six visible points, four or more with a held development card, seven combining visible points and held cards, two played Knights, or a road length of four or more.

Recompute the incumbent robber score with its planning goal and pressure model. A scoring-only copy without theft isolates the hex value. Protect at least 90% of that value and allow at most 0.5 score units of theft loss. Require a combined score within the smaller of 12% or the production gap divided by 72 of the original. Abstain if the alternative scores higher, since that suggests a discrepancy with the original choice. Only real legal actions can be returned. A cooperative 20 ms budget applies to the added calculation.

## Dry audit

Run `PYTHONHASHSEED=0 nice -n 12 python -m evaluations.goal_v3pressureblock` in the research environment with the completed local panel archive. The script checks the panel1/v3trade manifest and reconstructs Auction V2.2 controls starting at seed 131003000 through table turn 48. It checks the original action against the trace using the acting seat's filtered state and prefix. A second candidate projection and engine legality check verify changes. Only recorded actions advance the game.

| Screen | Count |
| --- | ---: |
| Original Knight or robber placements reproduced | 492 |
| Passed the preliminary leader screen before filtering original targets, acting hand and alternatives | 56 |
| Changed placements | 1 |
| Boards affected | 1 |

The single change was a Knight placement by table turn 24. Added time across all 492 calls measured 0.021 ms median, 0.038 ms p95 and 1.814 ms maximum on this run. Most calls exit early. These are local timings for the added calculation only.

This audit measures overlap with the existing policy, not whether the incumbent target was wrong. Even a strong association between income and winning does not establish that switching theft victims is worthwhile. A more direct experiment would measure decisions that grow our own sustained income.

Run `python -m unittest tests.test_v3pressureblock tests.test_v3block tests.test_v2block tests.test_v2threat tests.test_v3_production` for the targeted regression suite. All 31 tests passed.
