# OpenHex research log

## Starting point · 2026-12-23 00:47 UTC

The local research branch starts at b90b0bc, 32 commits ahead of the GitHub branch at 667ee8e. Preserve that checkout and keep candidate policies outside browser builds. The reference engine is ae15139add42f618cdf32b612b25602cb6470735. The current ranked policy is bots.practice.Expert, including the experimental robber and road changes. Its nearest published comparator lacks the hosted bridge. Use the complete current Expert as the control, without assuming its previous tactical revisions improved win rate.

[CatanOfflineExpert](https://openhex.io/bots/d56fa91c3e5d4678) started with 0 wins in 3 four-player games, provisional rating 1387.0, standard error 205.0, unranked. No game or queue entry was active. See [previous game reviews](OPENHEX.md). Only the primary process may use the hosted client. No public release is part of this experiment.

## Research and hypotheses

- [Szita et al. on Catan MCTS](https://spronck.net/pubs/ACG12Szita.pdf) and [Cowling et al. on information sets](https://eprints.whiterose.ac.uk/id/eprint/75048/1/CowlingPowleyWhitehouse2012.pdf) motivate measuring the quality of the decisions that reach search. Share root actions across sampled public histories. Do not let a policy select an action based on the real identities of hidden cards.
- [Deep Catan](https://www.lamsade.dauphine.fr/~cazenave/papers/DeepCatan.pdf) uses expert iteration. Before imitating a policy, test a simpler predictor on whole unseen games and measure the actual decisions it changes.
- [Keizer et al. on negotiation](https://www.semdial.org/anthology/Z15-Keizer_semdial_0015.pdf) train against learned trading partners. Vary counterparties here and distinguish proposing a deal, receiving agreement, executing it and spending the proceeds.
- The archive includes 2,637 complete simulator histories, 162,785 indexed decisions including practice/fixtures, 2,048 paired labels and 352 later self-play samples. Counts describe overlapping sources. In 224 labeled positions with both a city and development purchase the average simulated win difference was about 0.1 percentage point. A blanket preference for cities has little support here.
- A conditional winner model uses the two starting settlements, starting resources, ports and number mix. The features exclude later rolls and decisions. Whole simulator seeds split into 2,126 training, 250 validation and 261 test games. The model predicted 33.0% of test winners versus 29.9% from total pips. Validation log loss was slightly worse than pips (1.386 vs 1.383). Port weights may reflect weak coastal sites in this corpus. Evaluate through play before considering adoption.

## Reproduction and gates

Use the environment in [OPENHEX.md](OPENHEX.md) and set OPENBLAS_NUM_THREADS=1. Keep local results under the ignored .local/ladder directory. The following commands resume completed rows by seat, field and seed. Always choose a fresh output directory or policy name after changing the policy.

```sh
python -m evaluations.goal_draft
python -m evaluations.goal_arena expert --workers 6
python -m evaluations.goal_arena opening draft tactics --games 128 --workers 3
python -m evaluations.goal_arena expert opening draft tactics --report
```

Screen seeds start at 310000. The target rotates seats each board. Blocks of four alternate between three Normal rivals and a table with varying negotiation rules. Board-seeded random streams may diverge as action counts change. Timed decisions can also vary. Reserve seeds 410000 onward for independent validation and 510000 onward for subsequent revisions. Report paired win differences, bootstrap intervals and individual mismatches. Use the strongest credible candidate on the hosted ladder only after checking local legal moves, latency, targeted positions and held-out results. Keep exploratory candidates isolated.

## 01:21 UTC · screening

The [public benchmark](OPENHEX_COMPETITION.md) found early expansion worth testing. The [Longest Road audit](LONGEST_ROAD_PATCH.md) found a scoring discrepancy. Use the corrected simulation for both arms in later runs. This leaves the existing offline installation unchanged.

On 128 initial OpenHex reference boards Expert won 29, opening 29, draft 27, tactics 32. These are exploratory timed runs on the original simulator. Expert won 67 of all 256 baseline games. The other three were only evaluated on the first 128. The maximum measured decision across the entire table was 1.719 seconds. Small results can depend on timed search.

The no-search native study used seeds 320000–320511 and shared dice indexed by roll. Across 512 seeds the control won 129, access 135, trade 129, opening 128, draft 123 and tactics 123. None separated reliably. Access settled by roll 24 on 348 boards versus 331 for control. Tactics changed the winner indicator on only 14 boards, losing 10 and gaining four. Restrict the next test to winning Monopoly sequences and separate pass-only road defense. Do not infer that early expansion wins more from these counts.

```sh
python -m evaluations.goal_native .local/ladder/native.jsonl access trade opening draft tactics --boards 512 --workers 5
sh evaluations/goal_engine.sh
export PYTHONPATH="$PWD/.local/ladder/engine/catanatron:$PYTHONPATH"
python -m evaluations.goal_arena expert access tactics mix --games 256 --workers 6 --seed 410000 --out .local/ladder/confirm --matched
```

The confirmation batch started on b936f41. Matched trials give each seed independent streams for dice, development cards and thefts, holding dice fixed across choices. The first full test suite on the patched runtime passed 447 tests including an exact check of all 4,454 public road positions.

## 02:01 UTC · first confirmation and ranked diagnosis

On seeds 410000–410255 the control won 77, access 68, tactics 78 and mix 70. Paired 95% intervals for all three differences included zero. The tactical version won six boards the control lost and lost five the control won. The full portfolio remains experimental. The separate native study on 768 boards confirmed that expansion speed is a poor sole objective. Tempo settled by roll 24 on 528 versus 470 control boards but won 201 versus 204. Race protection won 204, and combined with conservative Monopoly finishes won 205.

A second batch stopped on seed 510004 when the simulator proposed a disconnected road. The bridge now checks that at least one endpoint has our building or an unblocked connection to our existing road. The seed completed on rerun. All rows of the interrupted batch are excluded. The rerun uses e98cd52 plus the inference module committed at b330fd5 (blob ccc64ef9b6f32c4c55c587f62b832af08eaa05c1).

[Ranked game 8b326fc091684644](https://openhex.io/games/8b326fc091684644) used goal_tactics at e98cd52 with the patched engine. Expert scored 6 behind Blue 10 and Orange 8, ahead of White 5. All seats finished. Expert and Blue made six deals each. Red had 16 starting pips on only four numbers. Blue received 66 cards from the dice and Red received 31, losing three more to theft and missing two from blocks. Blue won with a settlement and victory point draw on roll 63. Red never drew Monopoly. This match did not test the changed card choice.

On roll 19 Red sold Blue three ore over three trades. The second deal gave Red sheep for a settlement. Blue could have funded its city after those first two by converting three sheep at its general port, and Orange also accepted the final deal. Red spent the two brick received in that last trade to recover an ore from Orange on roll 21 and built a settlement and city on roll 22. Do not assume that refusing the third trade would have stopped Blue.

```sh
python -m evaluations.goal_native .local/ladder/tempo.jsonl tempo defense race --boards 768 --start 330000 --workers 2
python -m evaluations.goal_arena expert defense tempo trade inference --games 256 --workers 6 --seed 510000 --out .local/ladder/r2 --matched
python -m evaluations.goal_replay .local/openhex/{first,2d9e289ca7a14601,6dd4fcb6c7034aea,8b326fc091684644}.json --futures 48 --workers 2
```

The last command uses downloaded public replay JSON files. Only the initial map and placements made before Expert's first pick are fixed. The other seats then play Normal and all random events are resampled on common streams. These are synthetic alternatives to the draft, with different counterparties from the actual games. Keep them separate from fresh validation boards.

## 02:34 UTC · second validation and replay findings

The 1,280-game rerun completed without a refused move. On 256 boards, Expert won 66, defense 66, tempo 57, trade 60 and inference 68. The inference arm gained 25 and lost 23 compared to the baseline, paired difference +0.78 percentage points (95% bootstrap −4.30 to +6.25). No claim of overall superiority. Defense changed no winner flags. No policy has met a statistically convincing release threshold.

In the 48 simulated futures per prior ranked opening, baseline / access / tempo / opening won 6/9/13/13, 6/6/7/6, 5/11/11/5 and 11/8/8/8 respectively. The control actually won more futures on the fourth board despite the historical low-income loss. The small conditional samples do not support replacing an entire opening policy based on one result.

[Ranked game c1b2d9ccbd9c4f0a](https://openhex.io/games/c1b2d9ccbd9c4f0a) used inference at a080649. Blue won with ten. Red finished tied with Orange at seven behind White at eight. All seats finished. Two stale rejection attempts recovered on refresh. Red completed seven trades and produced 73 cards to Blue's 65, lost seven to theft and missed seven from blocks. Blue lost 14 to theft and still won. On roll 64 Red could have used its general port for two wheat and one ore to upgrade, but purchased two development cards. Before roll 68 it spent a Knight that could not take Army (three against five), forgoing a possible Monopoly on five ore. No forced win was established.

```sh
python -m evaluations.goal_arena expert output field search --games 320 --workers 5 --seed 610000 --out .local/ladder/r3 --matched
```

R3 tests a high-production opening, a package of public hand reconstruction, repeat trade evaluation and defense, and a search variant carrying the public hand posterior into root sampling and using the archived V22 win model at leaves. The reference history is always filtered to the acting seat.

## 04:00 UTC · broader search and ladder checks

Seed 610232 exposed a case where an opponent had ten public points after a road cut outside their turn. OpenHex recognizes the win on the active turn. The rollout requires a nonterminal allocation, so it could never satisfy that position. The bridge now keeps the tactical decision where a below-target deal is impossible. Replaying the failing seed completed. R3 used the first 232 completed pairs and a separate 88-pair rerun starting from the failing seed with the guard (4cda935). No failed board was dropped. Expert won 90/320, output 71, field 85, search 79. All three remain experimental.

R4 on 384 new boards (6b1a720) found 99 control wins, 106 fastsearch, 92 short and 100 secure. Fastsearch gained 39 boards and lost 32 (paired +1.82 percentage points, 95% bootstrap −2.34 to +5.99). It completed all 4,368 planned one-round comparisons across 1,092 decisions. The control had fewer than two completed samples at 220 of its 1,113 decisions. The slowest observed move of any seat took 0.50 s in fastsearch games and 1.44 s in control games. Fastsearch combines public hand tracking with a cheaper rollout. Short removes that hand tracking. Secure combines payment continuity and Knight timing with conservative closing tactics. R5 on 352 fresh boards (6c4ad56) gave control 85, floor 85 and controlled 84. A rule overriding only very weak opening pairs rarely changed outcomes.

```sh
python -m evaluations.goal_arena expert output field search --games 88 --workers 4 --seed 610232 --out .local/ladder/r3tail --matched
python -m evaluations.goal_arena expert fastsearch short secure --games 384 --workers 3 --seed 710000 --out .local/ladder/r4 --matched
python -m evaluations.goal_arena expert controlled floor --games 352 --workers 4 --seed 810000 --out .local/ladder/r5 --matched
python -m evaluations.goal_arena expert space settle expand --games 480 --workers 5 --seed 910000 --out .local/ladder/r6 --matched
python -m evaluations.goal_arena expert fastsearch finals --games 640 --workers 3 --seed 1010000 --out .local/ladder/r7 --matched
```

[Game 9660a6cbf218496a](https://openhex.io/games/9660a6cbf218496a) used defense at 88b6d73. Expert finished with five. It took Longest Road on roll 44 but Orange passed it on 53, later taking it back from Red with four roads on 69. White made 16 trades and 44 counters, exporting 11 ore and ten wood net. Its opening lacked sheep and brick and it expanded only on 52. Trade volume could not offset the delayed third income source.

[Game 5453c2fea56e41d7](https://openhex.io/games/5453c2fea56e41d7) used control at 70595d7. Expert scored four. Six paid roads and 14 exchanges never yielded a third settlement. The return pick consumed an uncontested expansion, and Orange reached the contested ore port ahead of White. Orange finished by taking Road on roll 63. The space challenger takes the ore port at setup and retains another site. The settle challenger offers two wheat for wood and brick on 30 and 50. In the reconstructed positions, a simulated acceptance funds immediate settlement. No assumption about real acceptance is justified.

[Game 5d11e0d29c1b4ecd](https://openhex.io/games/5d11e0d29c1b4ecd) used secure at 70595d7. First ranked win, 10–8–8–7. Expert had 78 cards from rolls, including 13 sixes on the board in 65 rolls. Four cities, two last-round wood-for-brick trades and three bank exchanges set up a four-road winning turn. No development purchase was needed, so this win gives little evidence about the revised card logic.

[Game 6017857e1dda475e](https://openhex.io/games/6017857e1dda475e) used secure at 70595d7. Despite initially producing only wheat and sheep, Expert used 19 trades and a wheat port, and took eight cards with Monopoly. It built a city for nine on roll 73. Orange rolled twelve for two wood, exchanged three wood for brick, and built its ninth road for ten points on 74. The only offer Expert made on 73 asked for wood and was declined by all three. An extra wood alone does not prove a forced win.

## 05:16 UTC · closing turns and paired search

R6 at 1c0aafe produced 103 wins for Expert, 102 for space and 104 each for settle and expand on 480 boards. R7 at afc06d0 gave Expert 156, fastsearch 163 and finals 164 on 640 boards. Finals gained 69 boards and lost 61 for +1.25 percentage points (paired bootstrap 95% interval −2.19 to +4.53). Across the independent R4 and R7 samples, fastsearch won 269/1,024 against Expert's 255. The 107 gains and 93 losses yield +1.37 points (−1.46 to +4.00). Selection after R4 makes this descriptive. Run python -m evaluations.goal_report to reproduce the pooled calculation. Fastsearch completed all four pairs on 2,958 searches. Expert had fewer than two on 447 of 2,934 searches. Maximum observed decision time fell from 1,465 to 446 ms. Median game p95 was similar at 18.03 and 18.70 ms. This buys reliable comparisons within budget. The win-rate evidence is inconclusive.

[Game 10](https://openhex.io/games/b8bc2dbd0f064cc2) ended on four. Of 33 cards from production, 23 were wood, two wheat and none sheep. Expert took Road on 24 and lost it on 38. Expansion came on 32 while White added settlements on 10, 18 and 26 and finished with both awards. [Game 11](https://openhex.io/games/449bc8e38fdd4d5a) ended 10–9–9–9 despite 96 cards from rolls and 13 deals. Both fastsearch games recovered from a stale trade rejection. An expired offer cannot be executed by retrying it.

On 76 in game 11, the fourth city left no cities or development cards available. Expert held two ore, nothing and four ore on its final turns. The better opportunity was before upgrading. With one wood, nine brick, five sheep and nine wheat, two wheat for wood and sheep could fund a city and a four-road join via five bank exchanges. Red could pay but was free to refuse. If refused, three conversions plus the same roads take two points from Blue while keeping two city sites for the last point. The [endings study](OPENHEX_ENDINGS.md) found 26 of 100 winners took Road on their last turn. Test the actual capture instead of unconditionally preferring road purchases.

[Game 12](https://openhex.io/games/47648e42196a4056) finished on seven. Expert expanded three times before its first city on 45. White had two cities by 18 and Army by 34. Blue produced no ore. It gave White two sheep it could have exchanged at the port it settled that same turn. [Game 13](https://openhex.io/games/d59a0f00d5b743ed) finished on five. Red sold six ore then recovered 13 with Monopoly on 21, building a city and buying three cards that turn. Expert's acceptance of offer 94 never executed. See the [reference engine reconstruction](OPENHEX_CONVERSION.md).

[Game 14](https://openhex.io/games/e254e1de9dfb44bd) finished on eight. Expert rolled into 25 wood and 23 ore but only three wheat and three brick. Despite 16 deals and two cities by 41 it did not expand until 65. Orange took four cards from Expert with Monopoly on 66, held Army at the end and built cities on 74 and 78. Expert's city on 77 was too late. Evaluate conversion into the next point before counting a large hand as progress.

R8 launched at 501d747. The running processes retained that revision. Independent review found two confirmation failures, subsequently fixed at 6a2f33d. Replay tests now check that a one-for-one can fund the missing fourth road and a two-for-one can raise the maximum possible number of roads. The next trial should include these changes and the port alternative at a1fb14f.

```sh
python -m evaluations.goal_arena expert finalpoint block finishline --games 640 --workers 7 --seed 1110000 --out .local/ladder/r8 --matched
```

## 06:46 UTC · first twenty ranked games

R8 on 640 boards had 164 control wins, 165 finalpoint, 168 block and 176 finishline. Finishline gained 86 and lost 74, a +1.88 percentage point estimate (−1.88 to +5.62). R9 at 0e72a85 on 640 new boards had 163 control, 160 port, 164 revised finishline and 164 portfolio. The combined policy and revised finishline each gained 79 and lost 78 (+0.16, −3.75 to +4.22). Keep the independent port approach experimental. The complete patched suite passed 509 tests before the dependency and liquidity trials.

[Game 15](https://openhex.io/games/de95b456750f4062) ended on five with 23 wheat, six ore and one wood from rolls. Thirteen trades could not offset the slow city. Red added two settlements and took Road on 35, then used two bank conversions, a settlement and a point draw to finish on 43.

[Game 16](https://openhex.io/games/d1798422754d4cd3) also ended on five. Expert received no ore from rolls and first expanded on 36. Orange expanded on seven, earned both awards and took three ore from Red with Monopoly before a bank exchange and the winning city on 63. Expert's third Knight was still new at 60.

[Game 17](https://openhex.io/games/8d93e0a0ad9147ac) ended on six. Two early Knights and Road on 20 did not create new income until 32. White expanded on 14, took eight cards with Monopoly including three from Expert, and added both a city and a settlement on 50. Expert imported twelve wood net to compensate for zero rolled.

[Game 18](https://openhex.io/games/b8c01bdde14444ae) shows why a premium is insufficient protection. Expert produced 34 wheat in 46 cards, settled on 50 and regained Road on 62. On 68 it countered White's offer 306 with 307, giving one ore for wood, brick and sheep. White used that ore to draw a victory point and then took Road for ten. Expert fell from six to four. The development draw was a risk at decision time, not known. Test whether the rival can afford both actions after a counter, even when it pays three cards for one.

[Game 19](https://openhex.io/games/469116af2d8c4108) ended on six. A ten-card Monopoly on 18 took five from Expert and enabled Orange's first city. Orange took Army on 38 and Road on 54, one turn after Expert's first city. One counter had already expired on submission and the bridge refreshed.

[Game 20](https://openhex.io/games/e295316234b045aa) ended 10–8–8–8. Expert had no rolled wheat and traded for twelve net, still building three cities by 46. Blue took seven cards with Monopoly on 65, bought a Knight and built a city. Blue claimed Army before rolling and settled for the win on 69. Threat tracking must consider the pre-roll card and the post-roll point together.

With no departures in Expert's 17 new matches, focus on strength before another public batch. The trade audit removes one completed exchange at a time, holding subsequent actions and transfers fixed through each player's turn end. Out of 201 deals with observable outcomes for both sides, 56 directly funded only the partner's recorded purchase, 36 only ours, 35 both and 74 neither. Another five were censored for at least one seat. With all observable individual sides included, 44 partner development purchases and 18 of ours depended on those deals. One purchase may depend on several exchanges. No causal win estimate follows from this audit. The R10 trial at e70c091 tests a narrowly targeted acceptance filter against three Experts. A separate counteroffer experiment is needed for game 18.

```sh
python -m evaluations.goal_arena expert port finishline portfolio --games 640 --workers 7 --seed 1210000 --out .local/ladder/r9 --matched
python -m evaluations.goal_dependencies
python -m evaluations.goal_arena expert liquidity finishline selective --games 384 --workers 8 --seed 1310000 --field expert --out .local/ladder/r10 --matched
```

## 09:12 UTC · opponent strength and trade price

OpenHex listed Expert at 42nd after the first twenty games. The 07:41 UTC snapshot was 1323.87 with standard error 133.63. The 09:11 UTC refresh with no additional entries showed 1320.50 with standard error 133.37. Ratings can move after the last game. Pause ranked sampling until a challenger demonstrates stronger play. There is no open game.

R10 at e70c091 used three Expert opponents on 384 boards. Control won 94, liquidity and finishline each won 95, selective won 100 (+1.56 percentage points, −3.91 to +6.25). The selective policy combines the extra-draw filter with finishline. R11 at df3465b on 640 independent boards against the usual alternating field gave 166 wins each to Expert, swing, selective and guarded. The latter two each gained 78 and lost 78 relative to Expert. Swing alone changed no winner indicator. The game 18 replay showed the risk of the draw-plus-road finish was about 1.5% under the simple random-card prior and available hand samples. A winning draw was unlucky even though this specific danger was recognizable. A policy calibrated to that single counteroffer may not generalize.

In the same 17 ranked games, Expert began on 20.24 pips against 19.98 for the other 51 seats. Realized cards per 36 rolls averaged 28.80 and 28.84. Expert began with 6.76 wood and brick pips against 8.22, reached an expansion by 24 in 7/17 against 30/51, and bought 3.12 development cards per match against 4.82. Completed deals averaged 3.59 on Expert's own turns and 8.53 on rival turns, compared with 5.94 and 4.29 for the field. The [pricing study](OPENHEX_PRICING.md) found 29 cards of net outflow. The sample contains repeated opponents and versions. These are observational clues.

R12 at 7f9d1c9 used 768 new boards. Expert won 189, premium 179, payment 179 and market 190. Trying cheaper speculative exchanges and offering a final even price both trailed by 1.30 percentage points individually. The package of both changes and guarded showed +0.13 (−3.39 to +3.65). Do not change the release. Full regression on 60b172c passed 545 tests and 4,454 reference road positions. R13 preselects the simpler fastsearch policy for 2,048 new paired boards. The primary outcome is the paired win difference. Secondary measures are search completion, worst decision latency and field splits. Report this trial separately from exploratory selection.

```sh
python -m evaluations.goal_arena expert swing selective guarded --games 640 --workers 8 --seed 1410000 --out .local/ladder/r11 --matched
python -m evaluations.goal_arena expert premium payment market --games 768 --workers 8 --seed 1510000 --out .local/ladder/r12 --matched
python -m evaluations.goal_arena expert fastsearch --games 2048 --workers 8 --seed 1610000 --out .local/ladder/r13 --matched
OPENHEX_ROAD_REPORT=.local/openhex/competition/report2.json python -m unittest discover -s tests -t .
```

## 10:05 UTC · independent confirmation

At 60b172c fastsearch won 514/2,048 to Expert's 504. It gained 216 seeds, lost 206 and matched 1,626. Paired delta +0.49 percentage points with 95% bootstrap interval −1.51 to +2.54. Against Normal it won 263 versus 259, and against mixed counterparties 251 versus 245. Seat wins in order were 136/125/123/130 against 153/120/113/118, with 512 games per seat. Do not tune to the seat split. Fastsearch completed all four pairs on 5,847 searches while Expert had fewer than two pairs on 707 of 5,905. The maximum observed hero decision was 384.52 ms versus 1,568.99 ms. Across R4, R7 and R13 combined, fastsearch won 783 to Expert's 759 on 3,072 boards (+0.78, −0.81 to +2.31). Read the [session report](OPENHEX_RESULTS.md) for the restart plan. No open game or queue entry remained at the final check.

## 10:55 UTC · matched opponent and trading experiments

[Sequencing audit](OPENHEX_SEQUENCING.md) revises the aggregate interpretation. The other 39 opponent seats excluding theoryv1 averaged 3.72 completed own-turn exchanges, close to Expert's 3.59. A single opponent was responsible for 862 of 863 overlapping originals and all the off-turn net loss. Expert responded to 99.3% of rival originals. The [response model](OPENHEX_RESPONSE.md) trained on 44 separate games, excluding every ranked participant by bot ID. Direct execution log loss on 2,853 ranked original offers was 0.309 versus 0.343 for constant probability. Do not treat the resulting probabilities as calibrated odds of winning.

Calibration at c863151 on 128 boards per policy used the preexisting varied field. Expert won 25 and fastsearch 38. Across the 384 opponent seats against Expert, original bids averaged 10.88, counters 9.13 and own-turn deals 5.66. R14 at f0fe93f uses one aggressive and three moderate seat styles with each hero seat replacing one of the four. Around Expert the remaining simulated seats averaged 50.35 originals, 4.41 counters and 9.26 own-turn deals. The corresponding live numbers are 52.71, 10.49 and 5.94. This stress test captures bid volume but overstates executions and serializes responses. On 256 boards Expert won 75, fastsearch 69 and savings 71. Trying a model-priced exchange before a bank conversion rarely changed outcomes.

R15 compared fastsearch, patience and auction in the simulated ladder field. Seed 1810111 crossed the 2,500 local action ceiling. Retain only the first 108 full sets at e43e95f. Restart from seed 1810108 at de39248 with a 6,000 action limit for this field. The longest game ended in 2,804 actions. Across all 256 pairs fastsearch won 80, patience 82 and auction 106. Auction gained 63 boards and lost 37, +10.16 percentage points (paired 95% bootstrap +2.34 to +17.58). By seat it won 30, 21, 25, 30 against 21, 20, 14, 25. Auction made 124.46 original offers on average, had no counters, executed 12.73 own-turn deals, netted 2.73 cards and drew 4.84 development cards. Fastsearch netted −2.06 cards and drew 3.81. This is exploratory evidence against a permissive simulated field. R16 at 6fd382c returns to the normal and mixed field, with cap and learned pricing as separate ablations.

```sh
python -m evaluations.goal_arena expert fastsearch --games 128 --workers 6 --seed 1700000 --out .local/ladder/cal --matched
python -m evaluations.goal_arena expert fastsearch savings --games 256 --workers 8 --seed 1710000 --field ladder --out .local/ladder/r14 --matched
python -m evaluations.goal_arena fastsearch patience auction --games 256 --workers 8 --seed 1810000 --field ladder --out .local/ladder/r15 --matched
python -m evaluations.goal_arena fastsearch patience auction --games 148 --workers 8 --seed 1810108 --field ladder --out .local/ladder/r15tail --matched
python -m evaluations.goal_arena expert fastsearch auction six priced --games 384 --workers 8 --seed 1910000 --out .local/ladder/r16 --matched
python -m evaluations.goal_calibrate .local/ladder/cal/*.jsonl .local/ladder/r14/*.jsonl
```

## 12:19 UTC · validation across opponents

R16 against Normal and mixed fields gave 97 wins for Expert, 93 fastsearch, 118 auction, 86 six and 76 priced in 384 games per arm. Auction improved on fastsearch by 6.51 percentage points (1.04 to 12.24). Six limited the number of distinct proposals to six per turn. Priced also reranked offers using the fitted response model. Both trailed. Predicting which deals clear does not tell us which deals improve the probability of winning.

R17 at dcc2de8 used 768 independent boards and the same rotating varied field. Auction won 243 and Expert 214. The paired estimate was +3.78 (−0.39 to +7.68), gaining 147 boards and losing 118. Across R16 and R17 together Auction won 361/1,152 versus 311/1,152, +4.34 (0.87 to 7.73). The pooled result includes the selection round. Against Normal it won 194 versus 167, against mixed 167 versus 144. Seat counts 86/86/92/97 versus 80/88/66/77. The maximum hero decision fell from 1,567 to 412 ms while the median game p95 rose from 17.15 to 23.00 ms. Auctions averaged 132.04 original offers in R17, netted 3.97 cards and executed 13.11 own-turn deals. This policy needs automatic negotiation on the bot ladder. Presenting all those messages to a human would be a poor experience.

The [OpenHex guide](https://openhex.io/guide) specifies that trade actions share the next compulsory move's 60-second clock. The hosted bridge suppresses new Auction bids with fewer than 15 seconds remaining so it can still spend resources. A queue read timed out before game 21. After verifying the queue was still active and the earlier process had exited, the single client resumed without rejoining. The client now retries transient reads in place. Regression passed 573 tests on 1cd4385. The reference patch still matched all 4,454 positions.

```sh
python -m evaluations.goal_arena expert auction --games 768 --workers 7 --seed 2010000 --out .local/ladder/r17 --matched
python -c 'from evaluations.goal_report import paired; paired(("r15","r15tail"),("fastsearch","patience","auction")); paired(("r16","r17"),("expert","auction"))'
```

[Game 21](https://openhex.io/games/e94fbf6db5cc42be) was Auction's first public win. Blue built a city on eight, picked up two victory points from four draws and took Road on 52. Of 149 original proposals, four closed directly and three deals used a rival counter. Four off-turn deals brought the total to 11 with four net cards gained. On 60 two bank exchanges funded the winning city after the last offer failed. The draws helped and the event order does not prove the offer policy caused this win.

[Game 22](https://openhex.io/games/748a56c8ec264b2e) finished on nine. White produced no wood yet closed 13 own-turn deals from 68 original prices and four off-turn deals. A trade of two ore for sheep, followed by four brick for wheat, funded a settlement on 60, leaving no cards. Orange stole a wheat on 62. White had only one wheat through its last turn on 64. Orange then built two roads and a settlement on 66. Review the cost of converting all eight cards on 60 before blaming a missed finish.

[Game 23](https://openhex.io/games/bb3132e5be404f5f) finished on eight. Red took Army and drew two victory points but produced no brick and only one wood among 47 cards. Ten own-turn trades from 157 proposals and one off-turn deal still left zero net brick and one net wood exported. The first additional settlement came on 73. White produced 70 cards. It traded with Blue on 86, then used two bank exchanges to finance a city, road and settlement. Red rejected the final offer.

[Game 24](https://openhex.io/games/b2758fa9e9094621) ended on eight. White had a city and four settlements plus two hidden points. Orange had already taken Road and captured eight brick with Monopoly on 57. On 60 Expert took Orange's counter 185, sending two wood for brick to build a road. Reconstructing the public replay shows Orange already had two wood, three brick, five wheat, one sheep and one ore. The winner could pay for a settlement either way. On the next turn Orange took Army before rolling, stole a wood, rolled a five and settled. Check whether a rival can combine a development play with a funded point when evaluating the previous turn's defense.

The four hosted Auction games finished with 35 combined points, one win, 501 original prices, 43 deals on Expert's turns and 12 on other turns. Of its 43 own-turn deals, 30 closed at the original price and 13 took another bot's counter. Net cards +4. Repeating a high number of bids made sense for an automated benchmark but may also slow games considerably. The next research stage should measure gain per second against more varied ranked opponents before spending heavily on further public games.

```sh
python -m evaluations.goal_arena expert auction --games 48 --workers 8 --seed 2110000 --field expert --out .local/ladder/r18 --matched
```

## 12:41 UTC · checkpoint

R18 at 1cd4385 gave Auction ten wins and Expert six in a small 48-board transfer check against three Expert opponents. The paired interval of −2.08 to +20.83 percentage points is wide. The verified local count including all completed trials and calibration is 39,296. The 12:41 UTC ladder snapshot shows rank 41 with 1350.88 ± 111.35 standard error, two wins in 24 games. The leader has 1761.17 ± 25.02. No remaining queue entry or active game was found. Use the [research report](OPENHEX_RESULTS.md) for the R19 restart. Keep Auction isolated from offline play. Its volume and lack of off-turn counteroffers make it a poor fit for a human-facing release without further work.

## 12:45 UTC · late prices

Across games 21–24, group each original by its ordinal on that player's turn and attribute executed counters to the parent. Only two of 88 proposals after the eighth closed, versus 41 of 413 earlier ones. The R19 pilot at f2ac780 preserves eight bids, late-game hands at eight points or higher and particularly valuable later bids. The direct-execution predictor screens the remainder. Across 64 matched boards, original offers fell from 133.20 to 112.45 per game and own-turn deals from 13.17 to 12.94. Net cards fell from +3.92 to +3.09. Adaptive won 20 versus Auction's 18, gaining nine and losing seven (+3.12 percentage points, paired 95% interval −9.38 to +15.62). The sample was extended from 32 after inspecting results. Keep Auction as the ranked policy. Start a new confirmation at seed 2310000 with no interim selection. No further ranked game entered.

```sh
python -m evaluations.goal_arena auction adaptive --games 64 --workers 8 --seed 2210000 --out .local/ladder/r19 --matched
python -m evaluations.goal_calibrate .local/ladder/r19/*.jsonl
```

## R20 confirmation protocol

R20 has not been run. The R19 report-only replay reproduced the 18 and 20 wins and the 64 matched boards. Use 768 new paired boards, seeds 2310000 through 2310767, rotating through all four seats against the existing alternating Normal and mixed fields. Compare unchanged Auction against the frozen adaptive policy at f2ac780. Complete all pairs before reviewing outcomes. Exclude no seed on the basis of results. Record any engine failure and rerun the affected seat block after repair.

The primary outcome is paired win-rate change. Report the interval even if the estimate is favorable. Separately report offer volume, completed own-turn trades, net cards, development buys, bank purchases and latency. Fewer offers alone cannot establish stronger play. The local engine processes offers sequentially, so confirm any claimed wall-clock savings separately.

After the environment setup in [the results report](OPENHEX_RESULTS.md), run the following from the repository root.

```sh
python -m evaluations.goal_arena auction adaptive --games 768 --workers 8 --seed 2310000 --out .local/ladder/r20 --matched
python -m evaluations.goal_calibrate .local/ladder/r20/auction.jsonl .local/ladder/r20/adaptive.jsonl
python -c 'from evaluations.goal_report import paired; paired(("r20",), ("auction","adaptive"))'
```
