# Why Auction and Core diverged in R24

**Core improved the terms of trade and built more cities. It bought almost exactly as many development cards as Auction.** The paired result reproduced locally. The advantage was uneven by seat, and collecting more cards sometimes cost Core a chance to build or exposed it to discards. Keep fresh-board and opponent-transfer tests separate from this discovery result.

## Audit of all 512 matched boards

At revision `e59cf21`, Auction won 117 games and Core won 174. Core gained 104 wins, lost 47 and matched Auction's win or loss on 361 boards. The paired difference was +11.13 percentage points. The [arena's](../evaluations/goal_arena.py) 95% paired bootstrap interval was +6.64 to +15.82 points. The exact two-sided paired p-value was 0.0000040. This is an exploratory comparison among several candidates. The interval describes sampling across these boards and excludes model selection and transfer uncertainty.

The [audit script](../evaluations/v2disagreement.py) checked one row per seed and arm, a common revision, matching seat, hero and field, matched randomness requested, eight initial roads and settlements, action totals, zero-sum card transfers, agreement between active and passive deal counts, and consistency of proposal and development purchase counts. All 1,024 rows passed. Auction completed 5,456 sampled worlds over 1,364 search comparisons. Core completed 5,344 over 1,336. Both used four worlds per comparison. Both hero decisions over 800 ms occurred on boards where both policies lost. The longest action sequence used 2,060 of the 2,500 permitted actions.

These are per-game averages. Intervals below use the mean difference plus or minus 1.96 paired standard errors across boards. The metrics overlap, so treat them as descriptive.

| Hero metric | Auction | Core | Core change and approximate 95% interval |
| --- | ---: | ---: | ---: |
| Originals proposed | 129.88 | 133.51 | +3.63 [0.76, 6.50] |
| Counters proposed | 0 | 2.42 | +2.42 [2.27, 2.57] |
| Deals on own turn | 13.11 | 11.57 | −1.54 [−1.88, −1.19] |
| Deals on other turns | 3.66 | 4.34 | +0.68 [0.46, 0.89] |
| Net resource cards from player trades | +3.89 | +6.18 | +2.29 [1.94, 2.65] |
| Cards received from the bank in exchanges | 4.59 | 5.18 | +0.60 [0.34, 0.85] |
| Cards spent on paid construction and development | 38.94 | 39.90 | +0.97 [0.13, 1.80] |
| Cities built | 1.12 | 1.28 | +0.16 [0.06, 0.26] |
| New settlements | 2.30 | 2.31 | +0.02 [−0.07, 0.10] |
| Paid roads | 4.60 | 4.66 | +0.05 [−0.16, 0.27] |
| Development cards bought | 4.99 | 4.98 | −0.002 [−0.23, 0.22] |
| Hero dice rolls | 15.74 | 15.82 | +0.07 [−0.18, 0.32] |

Core completed 439 fewer player trades and earned 1,173 more net cards. It spent 495 additional cards at standard build prices, of which 410 went toward 82 extra city upgrades. Port costs, card mix, rolls after an upgrade and what an opponent could build with the payment matter. These totals cannot establish how each additional resource was spent.

### Where the result is fragile

| Starting seat | Auction wins | Core wins | Extra net trade cards | Extra cities |
| --- | ---: | ---: | ---: | ---: |
| First | 30 | 54 | 212 | 43 |
| Second | 26 | 36 | 288 | 17 |
| Third | 24 | 49 | 382 | 29 |
| Fourth | 37 | 35 | 291 | −7 |

Core gained wins in seven of eight consecutive 64-board blocks. It gained 40 against Normal and 17 against Mixed, although the extra cards per game were greater against Mixed. In fourth seat it gained 291 cards and lost two net wins. [Mixed](../evaluations/goal_arena.py) assigns each style to a fixed seat, so changing the hero position also changes which opponent style is absent. Each pair shares the same board and seat. The experiment cycles seats across seeds. Each board has a single starting position for the hero.

A similar warning applies to interpreting outcomes. On the 104 gains Core earned 215 extra trade cards and built 74 more cities. On the 47 losses it still earned 93 extra trade cards, yet built 23 fewer cities. On the other 361 boards it gained 865 cards and built 31 more cities. Finishing the game can itself add a city. These are associations after play.

## Sixteen disagreements replayed

Before examining the event logs, I sampled four gains and four losses from each field using Python's `Random(281219)` over seed-sorted pairs. The resulting seats were six first, six second, zero third and four fourth. The missing third seat, deliberate balance of gains and losses, and exclusion of all unchanged outcomes make this a diagnostic sample only.

All 32 games reproduced the recorded winner, action totals, market and search counts exactly over 31,331 actions. All 922 common dice positions matched. On the 48 global development draw positions held by the hero in both arms, every card matched. The logs contained the hero's own cards and no rival draw identities. Terminal points reconstructed from the hero's settlements, city upgrades, awards and private victory cards agreed with the outcomes. The logs were taken from the [local adapter](../evaluations/hexbridge/local.py) after victory and never passed back to a policy.

**All 16 first differences involved negotiation.** Core countered eight prices Auction rejected and one Auction accepted. Only one of those nine first counters executed. In the other seven pairs, the first differing message was which offer closed or why. Ignoring pending messages and trade IDs, the first changed game event involved a completed trade in all 16 pairs, including the hero in 15. The number of messages can also change the random seed of a [later policy comparison](../evaluations/goal_fastsearch.py), which uses action-record length. Matching dice and deck order does not hold subsequent policy choices fixed.

After 32 completed turns in every game, Auction and Core had received 350 and 349 cards from roll production respectively. Each had bought 42 development cards. Core had 45 net cards from trades against Auction's 27 and had spent 54 net cards at the bank against 64. Counting the full games, Core earned 69 extra net cards in player transfers. Of these, 30 came from its own original prices, 17 from taking other players' counters on its turn, 14 from accepting their original prices and eight from its own off-turn counters.

| Full-game totals over eight pairs each | Auction on gains | Core on gains | Auction on losses | Core on losses |
| --- | ---: | ---: | ---: | ---: |
| Net cards from player trades | 19 | 42 | 33 | 79 |
| Cards discarded | 42 | 36 | 31 | 76 |
| Net cards from Monopoly, including losses | +7 | +27 | +23 | −10 |
| Cities | 9 | 12 | 18 | 14 |
| Development purchases | 41 | 42 | 51 | 42 |
| Hidden victory cards | 3 | 5 | 9 | 8 |
| Held Longest Road at game end | 1 | 7 | 4 | 2 |
| Held Largest Army at game end | 5 | 7 | 5 | 3 |

The extra 46 net trade cards in the losses coincided with 45 additional discards and a 33-card deterioration in net Monopoly transfers. Core also played through 47 more dice rolls across those eight losses, so the totals include more exposure. In the gains Longest Road accounted for 12 of the 23 additional terminal points. Across all 16 pairs Auction drew 12 private points in 92 purchases and Core drew 13 in 84. The full 512-pair summaries record purchase counts only. This sample cannot rule out a broader draw advantage or separate luck from purchase timing.

### Three decisions worth keeping as fixtures

- **2710320, turn 17.** Auction paid Blue wood and sheep for ore, then built a settlement. Core refused the counter, built the same settlement, later exchanged wood and sheep for wheat and ore, and bought a Knight on that turn. Core eventually won with a city. Neither hero drew a victory point.
- **2710161, turn 8.** Core sold Orange an ore for two sheep. Orange exchanged four wheat for another ore and immediately upgraded to a city. In the Auction branch Orange bought a development card. Core ended with nine points and Red won with Longest Road. A positive card margin can accelerate an active buyer's larger plan.
- **2710096, turn 45.** Auction sold wheat for wood, banked four wood for ore and bought a Knight. Core passed on the wood, sold wheat for two sheep, banked four wood for brick, sold another wheat for sheep and ended without a development purchase. Auction finished with Largest Army. Core drew three hidden points to Auction's two and still lost.

## Next tests

1. Compare the full price against a lower-margin alternative using the best funded build sequence for each seat, including available ports. Prioritize an immediate upgrade or award when the better card count leaves no follow-through.
2. Measure expected discard and Monopoly exposure on leftover cards. Log bank inputs, opponent follow-up builds, first-city turn, development draw positions and award timing in a fresh sample independent of who wins.
3. Replay every starting seat on a common set of new boards, randomize market styles independently of seating, and test a field containing another Auction. Include a comparison whose search seed depends on material actions only. This would help separate bargaining from changes caused by extra records.

### Reproduction

Use the [research environment](OPENHEX_RESULTS.md#reproduce-and-resume) and R24 logs. The first command checks the full summaries and analyzes available replays. The second generates and validates missing sample replays locally. To regenerate from scratch, choose an empty output directory with `--out`.

```sh
python -m evaluations.v2disagreement
python -m evaluations.v2disagreement --replay
```
