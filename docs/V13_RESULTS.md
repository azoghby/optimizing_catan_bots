# v_13 evaluation

Frozen v_12 is the reference. The new chooser still runs locally, with each seat using its own hand and the public log. The browser version menu preserves both policies.

## Decisions to try

| Same starting position | Change one fact | v_13's choice |
| --- | --- | --- |
| City and settlement both affordable; one wheat short of paying for both | Add a rival road approaching site 33 | Upgrade site 14 with the site safe; settle 33 when contested |
| A fifth road would take Longest Road | Rival holdings estimate changes from no wood/brick to enough for a legal retake | Take the award in the first case; build a city in the second. At eight points take the winning road in either case |
| Last Knight in hand, valuable ore city exposed to future robber moves | Move the robber from the city's ore 9 to a settlement's wheat 12 | Unblock the city before rolling; hold the Knight on the minor block. A rival on two Knights with a development card makes playing it after the roll more attractive |
| Eight points, with enough sheep, wheat and ore for two development purchases | Rival goes from four points to nine with additional publicly estimated threat | Save for the city with time available; buy a card with an imminent threat |
| Offer of wheat for brick, with a rival able to settle a valued site after one road | Reorient the rival's road away from that site | Request a second wheat when the brick funds the cutoff; accept the original offer when it does not |

The isolated checks live in `test_midgame_choices.py` and `test_opening_races.py`. See [the midgame study](MIDGAME_LAB.md) for an actual game in which paying for a road and playing Year of Plenty secured a contested ore port. A second game showed why simply building a road toward a contested site can be premature.

The opening score forecasts purchasable builds over the seat's first three opportunities. It accounts for starting resources, required paid roads, and actual port rates. The build comparison follows up a legal city or settlement with a one-round production forecast when the hand cannot buy both. The award check looks for legal one- or two-road retakes based on public hand estimates. The late development-card comparison uses a probability from the unseen pool and how many purchases the seat can fund. Exact holdings, future blockades, long routes and opponents' willingness to spend remain uncertain.

## Reproduction

After setup, use a full Git clone with the version tags.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
.venv/bin/python -m unittest -q
.venv/bin/python -m evaluations.eval_promotion --candidate v_13 --reference v_12 --start 414000 --boards 600
.venv/bin/python -m evaluations.eval_promotion --candidate v_13 --reference v_12 --ordinary-opponents v_12 --start 415000 --boards 240
.venv/bin/python -m evaluations.eval_opening_builds --start 331000 --boards 320
.venv/bin/python -m evaluations.eval_opening_builds --compare-coverage --start 335000 --boards 180
.venv/bin/python -m evaluations.eval_site_trades --start 333000 --boards 180 --repeats 4
```

## Practice verification

An offline web API game with a scripted human seat and three v_13 opponents finished in 55 turns and 340 actions, including 14 confirmed trades and 37 counters. In Chrome at widths of 390 and 1,200 pixels, a saved move survived refresh, and both historical board links opened without advancing the match. In a second finished game, the command-line review reproduced the frozen actor's development purchase, displayed its seat-specific estimates, and simulated buying versus ending the turn. The review test also checks that the saved game is identical before and after alternate continuations.

## Findings on game decisions

* Across 114 eligible openings, the best available five-resource return won 36 games to 21 for the best four-resource return with ordinary trade. With every domestic offer refused, it won 29 to 15. The same seat and first settlement were used on both branches. The alternative return sites also changed numbers, ports and expansion access. First builds were not consistently faster. [Opening and trade study](OPENING_AND_TRADE_STUDY.md)
* Among 24 natural disagreements over trade responses, the proposed cutoff defense reduced the number of continuations in which the proposer blocked a reachable site that turn from 80/96 to 48/96. The responder won 22/96 versus 26/96 under the earlier trade evaluation. The board-paired win difference was −4.2 percentage points (95% interval −12.5 to +5.2). Preserving a site has a price when declining a productive trade. [Trade continuations](OPENING_AND_TRADE_STUDY.md)
* Of 96 fresh boards, 13 produced a late position with an imminent rival and enough purchases to reach ten on draws. Across 156 matched continuations, buying won 84 versus 72 for holding. The 95% board-bootstrap interval for buying's advantage was −2.6 to +18.6 points. Both versions bought in all 13 natural positions. The controlled case shows a changed decision; the game study did not establish an advantage for that change. Reproduce with `.venv/bin/python -m evaluations.eval_last_draw --candidate v_13`.

## Local decision speed

On 20 independent v_12 boards starting at seed 416500 we called both releases on every decision, measuring process CPU time. Median time for the 8,630 post-setup decisions was 0.72 milliseconds for both versions. The 95th percentile was 7.11 ms for v_13 and 6.30 ms for v_12. For 320 opening decisions, the 95th percentiles were 93.04 ms and 86.48 ms respectively. This excludes browser rendering and save time.

## Held-out playing strength

The release played twice on each board. One designated seat used v_12 in one game and v_13 in the other. The board, starting seat, opposing policies and initial chance seed were matched. The evaluated seat rotated through all four starting positions. Intervals resample paired boards within each table type.

| Opposing seats | Paired boards | v_12 acting-seat wins | v_13 acting-seat wins | v_13 minus v_12, 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Three benchmark tables, including two mixed trading tables | 600 | 144 (24.0%) | 147 (24.5%) | +0.50 percentage points (−1.33 to +2.33) |
| Three ordinary v_12 bots | 240 | 65 (27.1%) | 64 (26.7%) | −0.42 percentage points (−4.17 to +3.33) |

On the three benchmark tables v_13's win counts were 49, 52 and 46, versus 50, 50 and 44 for v_12. All 1,680 release games finished. A 144-board preliminary test before the final road and development-card sequence also gave an inconclusive result (45 versus 46 wins). The evidence supports the specific changes in the decision studies. An overall playing-strength improvement over v_12 remains unproven, so v_13 is selectable for practice and the browser's existing default is unchanged.
