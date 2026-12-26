# Auction V3 economic paths

**Research only.** `evaluations.goal_v3path.Candidate` compares multi-turn purchase sequences from the player's current view. It inherits Auction V2.2. This is a single-seat economic projection with opponents held fixed. Reaching ten in a projection does not imply winning a four-player game.

## Why test a path model?

The earlier [route-bid experiment](V2_PLAN.md) used complete prices at several horizons but held production constant. Two more recent observations motivate explicit sequencing. In [game 13](V3_RESERVE.md), bank conversion could pay for two upgrades on the same turn, so pricing either city in isolation missed an option. In [the territory experiment](V3_GROWTH.md), 58 bank-payment probes opened a development purchase. The alternative use of those resources can affect the next several purchases, income and port access.

The new challenger compares only purchases the acting seat can make immediately. It cannot replace a protected trade, tactical bank exchange or other action with a forecast. It returns the frozen decision at six or more actual points, throughout setup or trade resolution, with a playable development effect, on a free road, with a hand of ten or more, or outside standard four-player play. Those conditions keep the existing proof search in control. The alternatives include legal city upgrades, settlements and development purchases. For a targeted build it retains the incumbent and at most one other target of each type, chosen by raw production.

## Projection

- Use 16 shared scenarios. A scenario consists of 48 fair rolls and a sample without replacement from the public development pool after removing public plays and our own cards. Public remaining deck length limits draws. No simulator deck order, opposing card faces or replay suffix enters a decision.
- Make the specified purchase first. Reinvest for up to 12 further turns, with at most four purchases per turn. The continuation considers a productive city, an immediately reachable settlement, a legal connected road plus settlement and a development draw. Its deterministic site preference favors additional production of resources currently in short supply. It never chooses a continuation based on a future sampled roll or card.
- Update buildings, connectivity, occupied intersections, road ownership, production and ports after purchases. Respect 15 roads, five settlement pieces and four cities. Use whole bank lots after reserving building inputs. Return spent cards to stock. A seven discards half of an exposed hand, preferring abundant resources. The robber stays fixed.
- Keep existing awards unless the projected board transfers one. Award Army only after enough Knight plays to surpass the incumbent, with at most one Knight per later turn. A fresh Knight cannot be played on its purchase turn. Victory points count immediately.
- Score a finish in round t as `1 − t / 13`, from one for an immediate finish down to 1/13 on the twelfth later turn. Censored paths score zero. This is equivalent to the chance of finishing by a uniformly sampled deadline from zero through twelve, an explicit speed preference without any calibrated opponent model.

Compare each alternative with the incumbent on matched scenarios. Require mean gain above 0.04 and 1.5 paired standard errors, and at least three more favorable than adverse paths. Only the strongest qualifying alternative proceeds. Require another positive gain greater than one standard error on 32 fresh matched paths. A 90 ms cooperative budget covers both passes. Expired or incomplete batches retain the incumbent. These thresholds screen noisy recommendations. They are not hypothesis tests.

## Reproduce

Use the patched OpenHex environment, one worker and the 200 cached historical Sites stress boards.

```sh
python -m unittest tests.test_v3path
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.goal_v3path_audit
```

## Historical evidence before the stock correction

Across seeds 96230000–96230199, the audit reconstructed 1,751 historical Sites purchases. A second direct alternative and the safety conditions were present 212 times. Of 7,440 initial projected paths, 3,007 reached ten within the horizon. The first screen suggested six changes on six boards. On the same positions with a separate stream of 64 scenarios, only one improvement was clearly larger than its sampling error. These diagnostics informed the addition of a second stage. The 32-scenario repeat gate retained that single change. All archive results are development evidence.

| Seed and turn | Change | First screen | 64-scenario check ± paired SE | Repeat gate |
|---|---|---:|---:|---|
| 96230032 / 21 | Settlement 6 → 52 | +.0529 | +.0120 ± .0127 | Keep original |
| 96230054 / 11 | City 19 → draw | +.0481 | −.0132 ± .0106 | Keep original |
| 96230098 / 59 | Settlement 33 → 34 | +.0913 | .0000 ± .0117 | Keep original |
| 96230127 / 44 | Draw → city 21 | +.1058 | +.1274 ± .0265 | Change |
| 96230134 / 47 | City 19 → 15 | +.1010 | −.0060 ± .0245 | Keep original |
| 96230139 / 36 | City 7 → 22 | +.0625 | +.0060 ± .0188 | Keep original |

The added comparison took 15.28 / 34.85 / 47.26 / 84.92 ms p50 / p95 / p99 / maximum on this run, with no observed deadline fallback. This excludes baseline search, archived reconstruction and the separate diagnostic checks. The candidate returns the incumbent if either comparison is incomplete. Local timing can vary.

### Two examples

Run `python -m evaluations.goal_v3path_audit --examples` to reproject the first purchase in each selected turn, restore observer memory and verify the V2.2 decision with search disabled. This extra check compares all direct targets on 128 paths with seed 671989.

- On seed 96230127 turn 44, Orange had five actual points, one sheep, two wheat and three ore. V2.2 selected a development card. City 21 adds nine wood pips and one ore pip with a 2:1 wood port already available. That choice reached ten on 122/128 paths, scoring .456 versus 95/128 and .286 for the draw. City 11 reached ten once more than city 21 but was slower on average and scored .385. All four city options outscored drawing. The stronger hypothesis is that an upgrade can compound an existing export engine.
- On seed 96230054 turn 11, White could upgrade a three-sheep, five-wheat, two-brick pip site. The initial paths favored a development purchase. The larger probe favored the incumbent city, 64/128 finishes and .132 versus 58/128 and .115. This reversal illustrates how the first search can overstate the case for changing a move.

## Limitations

Projected opponents neither trade nor expand. Outside bank flows, award retakes and robber targeting are held fixed. Passive opponents leave more open land and deck stock than a real table would. Knight and VP draws have direct effects. Other draws consume cards without a simulated effect, potentially biasing comparisons against development. A continuation considers only linked roads, one draw per projected turn and a narrow set of productive targets. The 64- and 128-scenario probes use new dice and draw streams on the same boards, so they cannot measure generalization or playing strength.

Eight targeted tests cover projection isolation, hidden assignment and deck-order invariance, growth and connected-building transitions, stock and discard limits, Knight timing, protected proof windows, paired thresholds, fresh confirmation and deadline fallback. Keep the challenger isolated. The tiny number of verified switches makes a broad promotion claim especially weak. A more informative next test would sample eligible city-versus-draw positions prospectively and compare both actions with responding opponents.

## Linked payment correction

The initial archive numbers above predate this correction. No historical rerun or strength claim accompanies the fix. A road and settlement share wood and brick. If a combined upfront bank payment would fail for either resource, the planner now reserves the settlement inputs already held, pays for the road and returns its cost to the bank, then funds the settlement from the updated stock.

A regression uses real setup actions on a sheep port, one wood, two brick, three sheep and one wheat, with zero wood at the bank. The actor builds a connected road, trades two sheep for the returned wood, then settles at the newly reachable site. The engine validates each action, including the distance rule. The final hand is empty. Bank counts in wood, brick, sheep, wheat and ore order are 1, 19, 19, 19 and 19, matching the projection exactly. Further checks cover an unfundable first road, a required sheep that cannot also pay for an import, a brick shortage and an import before each purchase. All ten path tests passed.
