# When did the deferred purchase actually happen?

The [mixed-table test](PLAN_OUTCOMES.md#whole-games) had four boards where the reviewed seat's win changed. Across those eight playthroughs, **the seat never made the exact deferred purchase on its next turn**. In the two challenger wins it could have built the original edge on the next turn, chose another road, and eventually won by taking Longest Road. This is a review of selected outcomes. The other 356 boards could also have changed decisions or award holders.

The target is the other policy's first choice on the identical board. A road requires the same edge, and a settlement requires the same intersection. This definition tests a forecast assumption. It does not establish that either player intended a fixed sequence. Turn +1 means the seat's next turn. Move numbers count every recorded action starting at one.

| Board / initial move | Seat | v_17 road first, then settlement | Challenger settlement first, then road | Winner, v_17 / challenger |
| --- | --- | --- | --- | --- |
| 928091 / 354 | White, 6 points | Site 39 on turn +2, move 413 | Edge 37–38 on turn +2, move 412 | White / Orange |
| 928117 / 241 | Orange, 6 points | Site 26 on turn +2, move 314 | Edge 25–26 on turn +3, move 354 | Red / Orange |
| 928149 / 416 | White, 7 points | Never settled site 43 | Never built edge 43–47 | Orange / White |
| 928345 / 272 | Blue, 5 points | Site 32 on turn +2, move 332 | Never built edge 32–33 | Blue / Red |

## What happened to Longest Road?

- **928091.** White took the vacant award immediately under v_17 and won with settlement 36 at move 510. After settling first, White watched Red take the award at 407. The original edge at 412 did not suffice. White took it with 36–37 at 413, but finished at nine when Orange settled at 515. Blue gained Largest Army in both games.
- **928117.** Orange took the award at 241 under v_17, lost it to White at 327 and ended at eight when Red upgraded at 375. After settling first, Orange could build the deferred road at 283 but chose 10–29. Blue had taken the award at 275 and Red took it at 332. Orange added 28–29 at 351, then built the original edge to take the award and win at 354.
- **928149.** Under v_17, White took the award from Red with a second road at 422 on the original turn. Red reclaimed it at 479. Orange won with a city at 520 while White had eight. After settling first, White had the original edge available at 438 but instead built 5–16 and 0–5 on turn +1, taking the award from Red and winning at 440. White held Largest Army throughout both lines.
- **928345.** Blue took the vacant award at 272, lost it to Red at 323, regained it at 381 and won with a city at 412. After settling first, the award passed through Orange, White, Red, White and Red. Blue built two cities but finished at eight when Red upgraded at 414. The original edge never appeared among Blue's legal choices on turn +1.

These examples suggest measuring time to the next scoring opportunity alongside affordability. A useful comparison would count whether an award can still be claimed, whether a different route can win sooner, and how often a rival finishes before the intended second build. Test those questions on unselected boards before drawing conclusions about strength.

## Reproduction

Run `PYTHONPATH=.upstream/catanatron .venv/bin/python -m evaluations.eval_flip_review` in the configured repository with full history. The script calls the existing gate using its original board indices, opponent rotations, frozen v_16 and v_17 references and challenger revision `28483a1`. It checks that both histories match through the move before the divergence, verifies the first actions and win direction, then replays each history to check the final winner and report award transfers, legal follow-ups and purchases.

## Check on new boards

The four flips were selected because the result changed. To check the same assumption independently, we ran 100 more frozen v_17 games on seeds 941000 through 941099, stopping at the first decision per board the challenger would change. Fourteen boards qualified. Seven roads opened a site, five extended the network and two took the award. We played eight matched futures per position using v_17 continuations and varied opponent trading styles.

| First purchase | Exact other purchase later this turn | Exact other purchase next turn | Any purchase in the other family by end of next turn | Wins |
| --- | ---: | ---: | ---: | ---: |
| Road | 8/112 | 26/112 | 41/112 settlements | 45/112 |
| Settlement | 0/112 | 38/112 | 64/112 roads | 58/112 |

After settling, 26 branches produced a road by the end of the following turn without building the originally proposed edge. An exact follow-up was more common than the four selected outcomes suggested, but still occurred in only about a third of branches. This makes it useful to measure a change of destination separately from a complete stall. There were only 14 independent starting boards and two award choices. These results cannot justify changing the award policy or overriding the full-game test.

Reproduce with `PYTHONPATH=.upstream/catanatron .venv/bin/python -m evaluations.eval_followthrough`. Branches ending early stay in the denominator. Each family count includes exact purchases.
