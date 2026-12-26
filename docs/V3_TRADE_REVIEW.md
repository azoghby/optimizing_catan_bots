# Independent review of the first purchase-risk screen

**Keep v3trade frozen for replication.** It won 60 of 128 games against 49 for Auction V2.2, with 15 gains, four losses, 45 joint wins and 64 joint losses. The paired difference was +8.59 percentage points. The arena's stratified bootstrap interval was [+2.34, +14.84] and the unadjusted two-sided exact paired p was .01921. Seven challengers shared this control. A conservative seven-way adjustment gives .13448. This screen alone cannot justify promotion.

## Exposure and what changed

I checked the first different action against both complete prefixes. All 65 differences had the same actor and turn at the branch, always the hero. The other 63 pairs had identical traces. Median first change was table turn 55, range 27–79. No opening or unsolicited proposal changed first.

| First V2.2 choice → v3trade choice | Boards | Control quote executed with hero | Gains | Losses |
| --- | ---: | ---: | ---: | ---: |
| Accept → reject | 27 | 20 | 8 | 2 |
| Counter → reject | 18 | 7 | 2 | 1 |
| Confirm → cancel | 20 | 20 | 5 | 1 |
| All changes | 65 | 47 | 15 | 4 |

To reproduce exposure, index each proposal including counters from one in submission order. Resolve a counter to its original proposer, an acceptance to the quote owner and a confirmation to the named partner or counter author. Count only hero confirmations, acceptances and submitted counters in V2.2. Before each choice, count one point per initial settlement, paid settlement and city upgrade. Add two for the holder of each public award. For army, track played Knights from three onward. For road, recompute the longest non-repeating edge trail after each road and settlement, stopping at enemy buildings. Retain an incumbent tied for first at five or more, otherwise leave an unresolved tie vacant. Do not count hidden VP. This uses only the public action prefix.

The control made 480 such choices with a six-plus-point partner on 109 boards. On 44 of those boards all 142 qualifying choices were unchanged. On the 65 differing boards, 98 qualifying choices preceded the first change. Only 21 changed at their first opportunity. This gives 305 observable opportunities through the first difference or game end, including 65 changes. Later control choices occurred on divergent paths. None of these counts measures internal margin calls, suppressed proposals or feasible alternatives.

| Rival visible points at first difference | Boards | Gains | Losses |
| --- | ---: | ---: | ---: |
| 6 | 44 | 11 | 1 |
| 7 | 19 | 3 | 2 |
| 8 | 2 | 1 | 1 |

The observed gain concentrates at six, where exposure was highest. The tiny eight-point sample tells us little about near-winning threats. Conditioning on interventions or later execution is descriptive. Retain all 128 boards in the winning-strength estimate.

For each diverted quote, I looked for confirmation of that exact ID with the hero before the turn ended. Three executed with another supplier and 15 went unconfirmed. Two gains occurred without the control closing that quote. In five trial games the same two seats traded later that turn. Only six of the 15 gains displaced a control win by the refused rival. Changing negotiation order, future purchases and who draws each seeded card can change the result without directly blocking a win.

## Lost opportunities

The hero would have received more cards than it paid on 49 of the 65 first differences, including nine gains and all four losses. In all four losses, the refused rival won the trial. This is a small retrospective subset.

- **131003020, turn 75.** Red rejected two wood for one wheat. White played Monopoly on ore and built the same city using the bank for wheat. The control line also bought a development card. Denial increased White's costs but did not prevent growth.
- **131003116, turn 52.** Red rejected wood and brick for one ore. Orange imported ore at 3:1 and built the same city. Check whether the two cards Red forfeited had more value than forcing the additional import.
- **131003028, turn 49.** Red cancelled one wood for two sheep. The control bought two development cards and built a road. The trial took three other deals and built a city. The later loss cannot isolate the value of either plan.
- **131003029, turn 57.** Blue withheld a counter giving ore for wheat and sheep. Red accepted it in the control and ended the turn without a purchase. Red won the trial on turn 61. The terms could also have funded Blue.

For future experiments, separate a project that becomes possible from a project made cheaper. Compare both players' best substitute trades and purchases, especially when the hero receives two cards. Five of the 20 cancelled confirmations had replies from multiple suppliers on the same original. Check the next legal partner before cancelling. Multiple responses do not establish that another price was affordable or safe. Keep these hypotheses out of the frozen replication.

## Legality, scope and timing

[The candidate](../evaluations/goal_v3trade.py) delegates first to V2.2. It can only replace an existing confirmation, acceptance or counter with an available cancellation or rejection. Missing compatible posterior hands cause abstention. A responder pays the request and receives the offer. A confirming hero pays the first half of the normalized terms. The model uses public scores, the hero's own hand, a hand posterior restricted to affordable worlds, and unseen development counts after subtracting public plays and own cards. It prices one best project per hand. The six-point gate misses hidden threats below six and the army estimate does not model exact draw timing.

Confirmations retain the playable Monopoly exception, the immediate win check, and the same move returned by `finish` or `secure` at gaps one through four. These are bounded witnesses. They cannot establish completeness over all lines. The one changed confirmation where the control won that very turn, 131003065, also won that turn after cancellation with the same road, settlement and final development draw. A hidden draw is not a deterministic proof. The local executor raises on rejected actions and all recorded games completed. I did not replay policies, execute new games or independently validate every engine transition.

| Field | Boards | Changed | Gains | Losses |
| --- | ---: | ---: | ---: | ---: |
| Normal | 32 | 18 | 2 | 0 |
| Mixed | 32 | 19 | 6 | 2 |
| Resistant | 32 | 14 | 4 | 0 |
| Novel | 32 | 14 | 3 | 2 |

Seat net wins were +3, 0, +3 and +5. Consecutive 32-board blocks contributed +1, +3, +5 and +2. Neither proves transfer to other strategies. A new mixing rule, deployment under a different cache, or a combination with another policy changes the intervention distribution. Test each separately on fresh boards.

Each policy occupied each of eight run positions once per seat and field cell. Reconstructing the scheduled order from `v3_panel.assignments`, the trial ran before control on 46 boards (+4/−0) and after on 82 (+11/−4). Both rates were positive. This is scheduled order within a board. It does not measure chip temperature or concurrency. Hero p99 was 91.69 ms for control and 87.80 ms for trial, maxima 819.25 and 690.41 ms. At the 65 first differences, median hero latency was 13.07 and 13.78 ms respectively, based on the hero's submission index. Neither arm recorded partial moves, missing evaluations, fallback or over-budget responses across any seat. These checks do not reproduce live network deadlines.

## Audit trail

The completed panel used revision `6f09e2fcf06c62637a886b0dac6714b582ad9d6f`, manifest digest `a0bd88fd43228ea8f28d727c71d00b53e971df144e4ebd06d3a4d7057c4c4b92`, cached on both sides, seeds 131003000–131003127. The original panel has 1,024 unique games. This review covers only 256, including the shared control once. The integrity audit reproduced the report, board hashes, action and market ledgers, raw pair equality and first changes, with no failure journal. It compares stored lineage across artifacts and does not independently reconstruct the frozen source digest.

```sh
python -m evaluations.v3_integrity .local/v3/panel1/v3trade
python -m evaluations.v3_changes .local/v3/panel1/v3trade --cases
```

The second command supplies per-case IDs and divergence indices. The exposure and follow-up counts above require the additional prefix and quote joins described here. Before promotion, rerun discordant pairs under the frozen sources and preserve separate selection and final validation boards.
