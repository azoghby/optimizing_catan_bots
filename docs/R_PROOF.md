# Testing separated road budgets

The [R33 execution audit](R_CONVERT_AUDIT.md) found that a four-edge line could depend on two mutually exclusive development choices across successive prompts. The [Rproof candidate](../evaluations/goal_rproof.py) keeps the Sites fallback and leaves all off-turn behavior intact. Its source SHA-256 is `7d3e0c95e32dd43df660acdbe1c9351fd2641e3dbe16d326ec5ca771a3284c83`.

When Road Building is playable, the first search masks that single card in a copy of the hero's development flags. It can use at most three paid roads, including after Monopoly or Year of Plenty. If it fails, a second search starts from the free-road prompt that would follow Road Building. It cannot spend a different development card or borrow its resources. Only that second route can depend on a fourth edge. The same check applies to the stock after an offered price, and a funded route from current stock takes precedence over accepting a price.

A second change handles an opponent holding Road while our four roads can become five with one paid connection. A six-card hand may pay for that road and a settlement cutting the holder. This opportunity was missed after playing a development card because the original cheap gate assumed five roads had to be on the board already.

## Execution checks

Use the [research environment](AUCTION_V2.md). The focused tests cover both offer settings, free and paid placements, the four-road cut and the turn on which a development card can first be played.

```sh
python -m unittest tests.test_rproof tests.test_rconvert_review tests.test_rfinish
python -u -m evaluations.r_convert_audit --rproof
python -u -m evaluations.r_convert_audit --rproof --variants 32
```

All 22 focused tests passed. The no-archive fixture converted eight of eight checks across four hands and two offer settings. All actions were freshly selected. None needed ordinary fallback. On the same 20,256 natural late prompts in 200 local OpenHex archives, 171 triggered and all 171 won under reference execution. The 15 extra constrained-clock checks also converted. The original and corrected versions both differed from Sites on 57 initial actions. These figures measure execution on selected decision points. A separate matched game trial is required to measure net winning strength.

The full stress rerun covered the same 17,024 modified inventories on 532 late positions as the R33 audit. Rproof found 3,320 starts and completed **3,320 of 3,320** through fresh seat projections. The longest route needed 13 actions. No invalid move, ordinary fallback or unresolved position was observed. R33 had 3,313 direct wins in 3,317 attempted routes. The stress set served both discovery and correction, so these counts establish regression coverage only.

## Fresh boards and multiple playable cards

A fresh synthetic reference test generated 512 boards from seeds 90910000 through 90910511 and 16 late holdings per board. Normal placed the opening pieces, then the test upgraded both hero settlements and added up to six random legal roads. Injected inventory preserved stock. The hero needed one through four points, held 4–17 random resources and could play one card from each of four sets. The sets were Monopoly and Road Building, Plenty and Road Building, Plenty and Monopoly, and all three. The next seat held 2–8 random resources. Some high-resource and high-point combinations are deliberately extreme.

On 8,192 starts, the previous short finish detector alone found 2,714 routes. Together with Rproof, 5,450 starts had a route and **all 5,450 won** through the reference engine with fresh actors. The 2,736 extra starts began with Monopoly 1,342 times, Plenty 913, Road Building 423, a road 24, a maritime exchange 22 and a settlement 12. The longest continuation was nine actions. Timing for the isolated Rproof detector was 1.09 ms median, 35.09 ms p95, 65.87 ms p99 and 412.45 ms maximum. This excludes projection and fallback policy cost.

## Reproducing an actual loss on the constructed branch

Run `python -m evaluations.r_convert_audit --counterexample` with the archived traces. The helper reconstructs the [legal altered rolls](R_CONVERT_AUDIT.md#counterexample) in the reference engine and filters every seat's history before its policy acts. It disables additional offers only for Orange's initial turn to model the constrained-clock setting. All future actions use the regular policy. With Transfer opponents and continuation seed 98395014, both Sites and Rproof win immediately in nine actions. R33 plays Monopoly, ends its turn and loses to Blue on turn 78. All 32 sampled unrestricted continuations still won on turn 60 with negotiations. The constrained example was selected after 14 other constrained seeds also won. Its purpose is to disprove an unconditional safety claim. It provides no estimate of the rate of losses in ordinary play.

## Independent multi-field screen

Before starting, the sample size was fixed at 480 new boards. The sample used seeds 90930000 through 90930479 and five opponent fields. For zero-based offset `i`, call `evaluations.goal_arena.play((name, 90930000+i, i%4, ("normal","mixed","transfer","ladder","resistant")[i//4%5], True))` for `rproof` and `v2sites`. Each field has 24 boards per seat. A wall-time checkpoint after 322 boards was followed by the exact remaining suffix. No other ongoing evaluation was needed to choose or score these boards.

The pilot used the [shared-prefix procedure](R_FINISH.md#fresh-four-player-games). A shadow Sites decision checked the filtered prompt and theft target whenever Rproof found a finish, up to the first divergence. Each of the 40 changed boards was independently rerun from setup with Sites. The 22 additional unchanged boards with `i % 19 == 0` matched on rerun, excluding timing, search counters and candidate identity. Candidate games executed 590,701 reference actions without invalid moves. The median per-game hero p95 was 49.46 ms. The maximum was 654.30 ms including the shadow checks.

| Field | Boards | Sites wins | Rproof wins | First move differed |
| --- | ---: | ---: | ---: | ---: |
| Normal | 96 | 31 | 32 | 5 |
| Mixed | 96 | 30 | 30 | 8 |
| Transfer | 96 | 45 | 46 | 14 |
| Ladder | 96 | 58 | 59 | 7 |
| Resistant | 96 | 40 | 40 | 6 |
| Total | 480 | 204 | 207 | 40 |

Rproof won all 40 boards with a changed decision. Three were new wins and there were no losses, a gain of 0.625 percentage points. The exact paired two-sided p-value is .25. This check supports the execution repair but is underpowered for a net win-rate claim. On 90930303, turn 48, Orange played Road Building instead of buying a card. On 90930311, turn 44, Orange bought brick with two sheep instead of offering wood for two brick. On 90930472, turn 85, Red confirmed price 272 instead of cancelling offer 271.

## Independent replay of the nine R34 gains

Both 2,048-row R34 logs matched the [paired win indicators](auction_v21_pairs.csv) by seed, seat and field. For all nine changed outcomes, I replayed both release aliases from setup using `evaluations.goal_arena.play((alias, seed, seat, field, True))` with `PYTHONHASHSEED=0` and `OPENBLAS_NUM_THREADS=1`. All 18 games reproduced the recorded winner, turn, action counts, market and search summaries across 20,302 reference actions.

| Seed | First differing turn | V2 choice | V2.1 sequence to ten |
| --- | ---: | --- | --- |
| 3710215 | 84 | Propose trade | Plenty for two brick, bank exchange, three roads |
| 3710533 | 62 | Buy development card | Three roads, two settlements |
| 3711409 | 74 | Propose trade | Two bank exchanges for brick, three roads |
| 3711679 | 64 | Buy development card | Bank exchange for wheat, three roads, city, settlement |
| 3711721 | 70 | Cancel trade 285 | Confirm 286, bank exchange, road, settlement, bank exchange, city |
| 3711723 | 60 | Build road | Plenty for wood and ore, two bank exchanges, two roads, city |
| 3711726 | 47 | Cancel trade 244 | Confirm 245, two free roads, two bank exchanges, road, settlement |
| 3711970 | 51 | Propose trade | Monopoly on brick, two bank exchanges, three roads |
| 3712034 | 51 | Cancel trade 209 | Confirm 210, two free roads, two paid roads |

In all nine games, the first differing action came from the new finish search on an identical filtered prompt. V2.1 won on that same turn without another player's move or a random draw. Rechecking every subsequent prompt with the finish detectors classified 44 of the 53 actions from divergence through victory under Rproof and nine under the inherited finish search. All nine sequences included roads. Three began by confirming an available trade, while three avoided starting another negotiation. These are selected replays of the original gains and add no new independent boards to the strength estimate.
