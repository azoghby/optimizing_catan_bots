# Why the seven R38 results changed

**The city funding check explains every initial switch.** The calibrated search added no observable win on the seven boards where R38 changed the hero's outcome. Keep the combination experimental.

R38 compared [Rproof](../evaluations/goal_rproof.py) with [the combined policy](../evaluations/goal_rcombined.py) on 128 rotating seats facing three copies of Rproof. Wins increased from 25 to 30, six gains and one loss, exact paired p = .125. Seats zero and one supplied all five net wins. Of the 128 pairs, 48 differed in winner, turn count, total actions, action counts, hero moves or market summaries. The seven below were selected for a change in hero win status. This selection cannot estimate the effect of either component over the full sample.

## First different action

I repeated all seven games from setup with each of four policies. For every seed the [funding-only policy](../evaluations/goal_rwealth.py) matched the combined result and [search alone](../evaluations/goal_rvaluelearn.py) matched Rproof. All 28 reruns reproduced their corresponding winner, turn, move counts, market and search summaries. At the first divergence the two primary arms had identical filtered hero states and histories. Fresh decisions with the two isolated policies confirmed the attribution.

The percentages below are the funding rule's estimated chance of affording a city over four rolls, first with the current hand and then after executing the original price. The estimate holds the board fixed, allows port trades and ignores future spending, thefts and discards. A separate evaluation measures winning chances.

| Seed | Turn | Action number | Rproof decision | Combined decision | City estimate | Full result |
| --- | ---: | ---: | --- | --- | ---: | --- |
| 4410009 | 6 | 236 | Offer ore for two wood | End turn | 73.90% → 31.45% | Gain |
| 4410033 | 5 | 238 | Accept wood and two brick for two ore | Reject | 37.82% → 0.55% | Gain |
| 4410036 | 9 | 198 | Offer ore for brick | Offer wheat for brick and ore | 30.05% → 4.90% | Gain |
| 4410052 | 56 | 1708 | Accept three sheep for wheat and ore | Reject | 62.35% → 38.46% | Gain |
| 4410103 | 24 | 766 | Offer wheat for wood and brick | Ask for wood and sheep instead | 37.61% → 14.28% | Loss |
| 4410111 | 26 | 958 | Accept three wheat for sheep and ore | Reject | 32.17% → 4.64% | Gain |
| 4410113 | 28 | 973 | Accept three brick for two ore | Reject | 84.07% → 40.83% | Gain |

All four original acceptances led to executed transfers. The three changed outbound proposals produced no domestic transfer for the hero during the remainder of the turn in either arm. These proposals could affect later pricing, opponents' observations and simulations keyed to the length of the public action history. They did not directly conserve city inputs on that turn.

## Did the first change explain the win?

I reran 14 additional games from setup under the original champion field and matched streams. At the action number above, evaluate both policies on the same filtered prompt. In one game substitute the combined move into Rproof and return to Rproof immediately. In the other substitute Rproof's move into the combination and restore the combination immediately.

| Seeds | Original Rproof | Change first move only | Change later decisions only | Full combination |
| --- | --- | --- | --- | --- |
| 4410052, 4410113 | Loss | Win | Loss | Win |
| 4410009, 4410033, 4410111 | Loss | Loss | Loss | Win |
| 4410036 | Loss | Loss | Win | Win |
| 4410103 | Win | Win | Loss | Loss |

Only two of the six gains followed from the first switch alone. Both blocked trades that Rproof had completed. Three gains required the first switch together with later changes under these matched streams. The last gain and the sole loss survived restoring Rproof's first action. Once two games diverge, each policy faces different later states. This test cannot isolate each subsequent trade or rule out effects of changed offer history.

## Sensitivity to different futures

For each decision, replay the original action prefix through the local engine and keep the realized hidden state fixed across both continuations. Supply each seat only its own filtered events and confirm that the original acting observation is reproduced. Force one of the two choices, then run all four seats as Rproof until the turn ends. Starting next turn, use Normal for the hero and alternate Normal and Mixed opponents across eight new matched dice, draw and theft streams. For board offset `i`, use seed `91500000 + 100*i + k` for `k` from zero through seven.

| First decision | Original wins | Funding wins | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| 4410033 | 2/8 | 5/8 | 4 | 1 |
| 4410052 | 4/8 | 4/8 | 1 | 1 |
| 4410111 | 2/8 | 2/8 | 1 | 1 |
| 4410113 | 7/8 | 4/8 | 1 | 4 |
| Three outbound decisions | 10/24 | 10/24 | 0 | 0 |
| **Total** | **25/56** | **25/56** | **7** | **7** |

The two decisions involving a sale of two ore went opposite ways. On 4410113, declining let the hero upgrade on the next turn in the original replay, yet accepting won more often in these alternate futures. A stronger city forecast alone cannot tell whether an immediate building opportunity or denying a rival a key resource is worth more. These checks reuse seven selected roots, preserve the original hidden allocations and simplify later policies. They test sensitivity to the continuation assumptions. An independent strength estimate requires new boards.

On separate Normal and Mixed boards, the full funding policy gained 36 games and lost 28 in 1,024 R36 pairs. The calibrated search gained two games and lost six in 1,024 R37 pairs. Those independent screens and the selected replays give a stronger reason to test funding alone than to add calibrated search. A new test should compare funding alone, the combination and Rproof on the same fresh boards against several opponent families, retaining all outcomes.

## Reproduction

Use the [pinned environment](OPENHEX_RESULTS.md#reproduce-and-resume) on the current checkout with `PYTHONHASHSEED=0` and `OPENBLAS_NUM_THREADS=1`. R38 was originally run at `d90a55a9`. For each listed seed, call `evaluations.goal_arena.play((policy, seed, (seed-4410000)%4, "champion", True))` with `rproof`, `rcombined`, `rwealth` and `rvaluelearn`. Action numbers are one-based across all seats from the first setup settlement. Record the move and pending theft target after each filtered `Seat.decide` call and compare ordered prefixes.

## Outcome-selected follow-up · six R41 and R42 losses

**No common decision replaced a road with a development card.** Across the full 512 paired boards, the combination bought more development cards and placed fewer roads on 12 boards, including six losses, two gains and four unchanged win outcomes. We selected the six losses after seeing the results. They are useful for diagnosing failure modes only.

Both original arms reproduced on every board. The table gives the first changed turn and the outcome of changing just that one move under Rproof. The last column identifies which narrower interventions also lost from setup. “Quotes” applies only the funding adjustment to outbound prices. “Veto” applies only its acceptance, counteroffer and confirmation checks. Both retain Rproof. Roads include free placements and exclude setup.

| Seed | Turn | First change | Single change | Isolated losses |
| --- | ---: | --- | --- | --- |
| 4710029 | 30 | Offer wood for brick and sheep instead of ore for wood | Win | Quotes, veto |
| 4710156 | 33 | Offer ore instead of wheat for wood and sheep | Win | Veto |
| 4710164 | 9 | Offer wood for sheep and wheat instead of wheat for wood and sheep | Win | Full funding only |
| 4810002 | 10 | Decline to sell wheat for ore | Loss | Veto |
| 4810074 | 3 | Offer brick for wheat instead of ore for wood | Win | Quotes, veto |
| 4810217 | 30 | Build a road instead of offering wood for wheat and ore | Loss | Calibrated search |

Restoring only the first move under the combination rescued exactly 4810002 and 4810217. The full funding policy alone lost every board except 4810217. Search alone lost only 4810217.

At every combined development purchase and road placement I also asked Rproof what it would do on the same filtered prompt. Rproof chose a development card on 38 of 39 draws and a road on 24 of 25 placements. Both exceptions were trade proposals. Only five of the 39 draws had a legal road available. Even ending both traces just before the earlier winning turn, Rproof bought 21 developments and built 29 roads against 31 and 19 for the combination. Earlier trades changed the available choices.

The funding check can miss connected purchases. On 4710156 turn 41, the hero had six points and no open settlement site. Selling one ore for brick and sheep paid for a road that opened a site and a settlement there immediately. The city forecast fell from 51.7% to 32.6%. In the veto-only replay, the bot canceled the original proposal at action 879 and then rejected the still-open counteroffer at 880. Canceling only at 879 left the follow-up available and preserved the win. On 4710029 and 4810002 the original deal made a road affordable through a 4:1 bank exchange. On 4810074, Rproof sold ore for two brick, bought a development card, then played Plenty and built a road and settlement next turn. On fresh boards, test whether recognizing newly affordable road-and-settlement sequences before applying the city penalty improves results. These selected losses do not justify a general penalty on development purchases.
