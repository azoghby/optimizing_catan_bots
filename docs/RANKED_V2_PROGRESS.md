# Auction V2 ranked research log

## 2026-12-24 07:34 UTC

Start at 63e9d1d. Frozen evaluations.goal_auctionv2.Candidate aliases the Sites class in f7f8a1f. CatanOfflineExpert started 44th at 1352.21 with standard error 110.73 and 2 wins over 24 historical games. The [four-player leaderboard](https://openhex.io/api/leaderboard/4p) showed daddy-o-0.8 first at 1759.67. No existing queue or active game. Use one locked client, sequentially schedule 24 new games, exclude none on results. Measure wins, progress, economic conversion, exposure and opening quality. Treat rating and opponent mix as time-varying. The first match is [48fa4adb44cb4c4c](https://openhex.io/games/48fa4adb44cb4c4c).

Start new local research at R30, matched seeds 3310000–3310511, alternating blocks of Normal and Mixed. Test a single two-for-two proposal to fund a complete build. Require evidence a single partner can fund both cards and would also benefit. Preserve the cap. Only evaluation policies may change during the baseline. Frozen actors and production files stay untouched.

## 08:26 UTC

R30, 512 matched boards at 65751c5. Swaps won 164 vs 160, with seven gains and three losses. Paired 95% bootstrap −0.39 to +1.95 percentage points, exact p = .344. Median game p95 decision time 35.33 vs 35.15 ms. No promotion. R31 at 0ec555a compares rmarket, rfinish and relite separately to frozen Auction V2 on 384 alternating normal/mixed boards starting 3410000. This is screening only.

1. [48fa4adb44cb4c4c](https://openhex.io/games/48fa4adb44cb4c4c) finished on six. Our 10 ore, five wheat and three sheep pips enabled cities by rolls 17 and 25 with no expansion. White obtained Army on 52 and Road on 68. A brick sale on eight financed White's road and the ore sale on 61 financed White's development card by 64. Neither funded our next purchase. Gross roll surprise −2.2 vs ten blocked and seven stolen. Review the return pick with a 3:1 port.
2. [1146ff3a3114422a](https://openhex.io/games/1146ff3a3114422a) finished on seven. Our favorable +8.4 gross cards and nine discards included three wood discarded ten rolls after selling wheat for two wood. The later two wood for ore on 43 did pay for a city. Nimbus won Army on 37, expanded twice and took Road on 54. It bought eight development cards to our four.

The 209 original one-for-two offers in these two games received zero direct acceptances. Two closed through a counter. Opponents repeated across both games. Reprice after persistent refusals and test with opponents who actually refuse premiums. Do not infer market-wide behavior from one table. Reproduce with python -m evaluations.ranked_cohort .local/ladder/live2/baseline.log after games complete. Trade dependencies hold later actions fixed until each party ends its next active turn. Gross surprise applies actual and fair dice to pre-roll buildings before blocks and shortages.

## 09:09 UTC

3. [843189652a1348ca](https://openhex.io/games/843189652a1348ca) finished on nine. A turn-12 Monopoly collected 11 cards and accelerated two cities, but our three-resource economy used 32 cards at the bank. A two-for-two trade for wood and brick on 56 helped fund our first expansion. The winner reclaimed Road on 71 and added two settlements on 75. Gross dice −5.1, six blocked. Test return-pick flexibility.
4. [7f327bb4b00c4b2d](https://openhex.io/games/7f327bb4b00c4b2d) finished on six. Despite favorable dice (+4.4), acquiring four sheep across rolls 15–20 preceded a five-sheep discard on 23. Nimbus took four cards from us by Monopoly on 50, took Army on 53 and took our Road on 58. Review retaining the award and the cost of speculative inventory.

Add a resistant stress field with two seats declining card deficits and one requiring substantial compensation, varying seller, bargaining and parity roles. Simulated behaviors only, no assumption that opponent engines match. Four seat smoke trials at 3959500 passed. Plan R32 on this field at 3510000 across 128 matches each for the frozen policy, return port, market resistance and double-award defense. Follow up with broad independent boards.

## 09:54 UTC

5. [951efdae4ab24319](https://openhex.io/games/951efdae4ab24319) reached eight. A three-for-two on four sold two ore and brick. More ore went to the player who built a city on 14. We expanded on 20, held Road briefly on 40–50 and first upgraded on 48. Nimbus produced 83 to our 55 and won with its second city after 11 draws. Gross −3.9, blocked two.
6. [5a1305c596994a72](https://openhex.io/games/5a1305c596994a72) reached four. We swapped wood for brick on 15, traded brick for two wood on 16, acquired brick on 22 and sold it again on 26. We never expanded. Despite +4 net cards, just two trades directly funded our purchases versus seven for partners. Blue captured both awards and settled to win. Gross +0.9. This match featured Nimbus-A1 instead of A2.

R31 (384 pairs each, 0ec555a) gave market 130 vs 118 wins (69 gains, 57 losses, p=.327), finish with reserve 119 (1/0), paired first pick 111 (13/20). No promotion. R32 (128 each, 46191f7) gave ports 68 against 67 (3/2), resistance 62 (12/17) and Guard 67 (0/0). Our 52% win rate against resistant surrogates poorly reflects the public games, so treat it only as a stress test.

R33 precommit. The strongest mechanical claim is Finisher alone, since active turns can end with a forced win in place of a negotiation, while sale refusals carry opportunity costs. Test rconvert against Auction V2 over 1,536 fresh rotating seats at 3610000 in alternating blocks of Normal/Mixed. Inspect every lost outcome. Require zero lost outcomes and at least six gained (exact two-sided p ≤ .03125), then confirm independently against other policies before ladder use. Unproven defensive and bargaining changes remain separate.

## 16:29 UTC, recovery

The Mac recorded Low Power Sleep at 10:39:48 UTC, battery 1%, duration 20,328 s. Exclude those 5h38m48s from productive time. AC power restored, temporary idle-sleep assertion set, added a guard before new queue entries on battery below 25% with active and queued matches exempt. It cannot prevent unplugging during a game. No gameplay change. The client resumed without a second instance.

7. [5044832907f342a4](https://openhex.io/games/5044832907f342a4) reached seven. Our 16 starting pips included nine ore. Despite +7 domestic trade cards and 18 deals, only three funded our near-term builds vs eight for partners. The winner's nine-card Monopoly funded a city on 34 before Army on 41. Our two-card Monopoly and first city waited until 65. Gross −2.4.
8. [cf012113a911409c](https://openhex.io/games/cf012113a911409c) reached eight. We expanded on 15, 31 and 47. Road changed hands repeatedly, with our last claim on 79 lost again on 82. Three late cities did not offset losing the award. Winner took Army on 60 and closed with a city. Gross −7.1 plus 11 blocked, eight stolen and seven removed in a single Monopoly on 74.
9. [7a90a76712434467](https://openhex.io/games/7a90a76712434467) counts as a ranked loss. Held Army on 39, upgraded on 48 and 60, discarded on 63, then our seat left on 64 during the power interruption. Departs invalidate strategic attribution of final score and award loss.

R33 promotion vetoed regardless of later trial outcomes. The independent [conversion audit](R_CONVERT_AUDIT.md) found a sequence in which a four-road payment authorized by Road Building leaks into a mutually exclusive Monopoly plan. A later prompt cannot find the continuation. Test a separately versioned correction.

## 17:25 UTC

10. [0a096a2245b64bb9](https://openhex.io/games/0a096a2245b64bb9) won. A ten-card Monopoly on 13 supported expansion and a hidden point. We recovered Road on 61, upgraded on 73 and closed with a settlement on 81. A coastal desert-only site in this replay exposed an income diagnostic bug, now covered by a zero-income test. Gross +3.9 and 37 bank payments. Twelve deals, four with a direct build dependency for us vs one for partners.
11. [d311262fb9cc49f1](https://openhex.io/games/d311262fb9cc49f1) won. No brick pips. Two early hidden points, an eight-card Monopoly and city on 32 and Army on 47 made a development path viable. Expansion waited until 72. Favorable +9.4 gross and nine discarded. Twelve development purchases, three together on 64.
12. [89aa9421916846ce](https://openhex.io/games/89aa9421916846ce) reached seven. No brick or sheep pips. Ten of 17 trades supported a near-term purchase, yet no new settlement. We reclaimed Road on 52 only to lose it on 54. White expanded on 10, 22 and 30, producing 72 vs 56 despite our +6.1 gross.

Game four counterfactual. Replaying 128 seat-consistent futures after production at roll 55 showed that city, Plenty and an extension could prevent the particular loss but lost too much optionality, 27 wins vs 46 (12 gained, 31 lost). Keep Shield experimental. In game eight a different road order could reach length 13 to retain against White's recorded tie. Verify against other futures.

## 18:19 UTC

R33, 1,536 pairs, 506 vs 511. Five gains and zero losses give exact p=.0625 and an inconclusive decision independently of the proof failure. The battery event contaminated latency for this run. Do not use it to estimate clock safety. The corrected Rproof passed the failed fixtures and replayed the five gains. Those examples are development data. R34 will test Rproof vs frozen Auction V2 on 2,048 unseen boards beginning 3710000, rotating seats against Normal and Mixed with matched streams. Keep the same six-gain, zero-loss requirement, audit any losses, require separate transfer validation and veto any confirmed failure of a winning sequence. No adaptive extra samples.

13. [3dcba6e072c14820](https://openhex.io/games/3dcba6e072c14820) reached five. Nine ore and two wheat pips. City on four but no settlement until 36. Our Road on 44 became the winner's second award on 51 after Army on 42. Gross −3.6.
14. [5e764f9d6fe5419b](https://openhex.io/games/5e764f9d6fe5419b) reached seven. Both cities by 21, +11.3 gross, +8 domestic cards. Nine discards and ten partner build dependencies versus five of ours. The winner combined Road and settlement on 46 and closed with a city. Check outgoing sales near that turn rather than assuming net cards predict value.
15. [3f0a72b899bf4f0f](https://openhex.io/games/3f0a72b899bf4f0f) won. No wood pips, ten sheep. Three city upgrades after a settlement on 23, no award needed. Four of seven draws yielded hidden points including the winning card on 51. Gross +3.4 but seven thefts, eight discards. Unusually favorable draws limit what this win establishes about card strategy.

## 20:41 UTC

16. [99020721c9bd4873](https://openhex.io/games/99020721c9bd4873) reached eight. Gross surprise +26.6 is misleading. Twelve cards came after our last action, and through roll 58 we had produced just one ore against 6.44 expected. Early development earned Army on 33, lost on 60. On 58 the hand could instead have paid three sheep for ore and upgraded immediately. In 60 matched futures choosing the two available city sites won six or seven versus 11 for the original policy. See R_HARVEST.
17. [da484cad97124985](https://openhex.io/games/da484cad97124985) reached nine from two cities, Army and three hidden points. We had 13 wheat pips but no wood. White took 11 and eight cards by Monopoly and finished with a settlement on 67. Gross +5.9, six blocked. With no expansion we needed another hidden point or an award.
18. [155ed361445f43cd](https://openhex.io/games/155ed361445f43cd) won. Five-card Monopoly and first city on seven, two more upgrades by 55. Despite −9.6 gross and 13 blocked, we drew four hidden points on 75–83. The client recovered from five stale cancelTrade refusals, with 852 timed moves at most 530 ms, no departure. There were 424 automatic allRejected cancellations across all seats. The replay cannot identify individual transient strikes.

A different road order in game eight won 32/96 matched continuations versus 10/96 with Sites, 26 gains and four losses. This is valuable for the observed position. No intervention occurred in the separate 200-game archive. Neither that result nor the strong effects of development card luck in games 15 and 18 justify general changes on their own.

## 22:17 UTC

19. [32f8577277b24aea](https://openhex.io/games/32f8577277b24aea) reached four. Eleven wood pips, no sheep. Two early development draws, a city on 24 and no expansion. Ten discards and seven partner purchase dependencies vs three for us despite +7 domestic cards. The winner acquired Army on 45 and Road on 54. Gross −1.5.
20. [a0fa59d89ca344f6](https://openhex.io/games/a0fa59d89ca344f6) won. Fifteen deals supplied +7 cards. Five directly funded our builds with none for partners. Settlement on 22, cities on 26 and 30, another settlement on 34, city on 38, three hidden points on five draws. Gross +7.4. This win illustrates both effective trading and favorable draws.

R34 at 75d2d34, 2,048 matched games per arm. Corrected Rproof won 701 vs 692, nine gains, zero losses, +0.439 percentage points, bootstrap 95% [+0.20,+0.73], exact two-sided p=.00390625. Normal 382 vs 377 and Mixed 319 vs 315. Median game p95 from 41.38 to 43.47 ms, maximum hero 777.32 ms. Independent five-field 480-board check 207 vs 204, three gains including Transfer and Ladder, no losses, p=.25. No failures in corrected reference sweeps. Rproof qualifies to be the incumbent for the next ranked batch after baseline completion and regression checks. It does not establish a large or live gain.

R35 learning protocol is in R_LEARNING.md. R36 tests the separate city-funding improvement under Rproof against Rproof alone, first 1,024 fresh boards 3910000 alternating Normal and Mixed. Use entire paired sample. Require a significant positive change, examination of failures and independent confirmation before promotion.

## 23:39 UTC

21. [90e8c7114f234fe1](https://openhex.io/games/90e8c7114f234fe1) reached eight despite +22 trade cards. We expanded on seven, took Road on 51 and again on 67, losing it for good on 81. Eighteen blocked cards, 13 stolen, 12 discarded and a delayed second city on 91. Gross +2.1. The winner combined Road with a final city on 93.
22. [557a78e951464037](https://openhex.io/games/557a78e951464037) won with no city. Expansion on five and 29, Army before roll 45 and Road on 45. Gross −3.4, no blocked cards, no discards and +24 trade cards. Eleven of 30 domestic trades directly funded our builds vs three for partners.
23. [97eeb4e0ea1b41f2](https://openhex.io/games/97eeb4e0ea1b41f2) won without ore pips. Road on four, expansion on eight and 24, Army on 39, fifth settlement on 44, winning hidden point on 48. Gross −3, six blocked. Ten of 23 exchanges supported our builds vs two for partners, +17 cards with no discards.
24. [ef9f1723c4f74b12](https://openhex.io/games/ef9f1723c4f74b12) won with 11 after Army. Monopoly and city on ten, another city on 22, settlements on 38 and 50. Gross +4.3, ten blocked and eight stolen. Thirty-four domestic deals and +25 cards offset 13 discards. Twelve direct dependencies vs three.

Frozen baseline complete. 8/24 including the power loss, 7.92 final points on average, 1436.42 ±68.07 rating standard error and rank 44. The first 18 yielded 36/1,860 direct premium closures (1.94%) vs 86/488 (17.62%) in the final six. The last four faced the same three hexlab bots and yielded +88 cards combined. A small set of repeat opponents can dominate aggregate results. Do not claim a policy effect from such shifts.

After an empty queue and active-game check and successful regression run, launched a fixed eight-game Auction V2.1 cohort at 23:38 UTC with the same account. No learner is used for ranked moves yet.

## 2026-12-25 00:38 UTC

R36. Funding under the new champion won 334/1,024 against 326. Gained 36, lost 28, paired difference +.78 percentage points [−.68,+2.34], exact p=.382. It stays experimental. R37 tests calibrated search leaves against Rproof on 1,024 fresh Normal/Mixed boards from 4310000. Require matched evidence and independent confirmation before promotion.

25. [8fb7e4ef10f947f1](https://openhex.io/games/8fb7e4ef10f947f1) won. No wheat pips. Expansion on nine and 21 alternated with upgrades on 13 and 25. Four cities by 41, one remaining settlement and a winning VP on 49. Gross +2.4. Fourteen of 23 deals funded near-term purchases vs three for partners.
26. [6e2931c9fabc4e0e](https://openhex.io/games/6e2931c9fabc4e0e) won with a rival departure on nine. Gross +13.2. Three settlements in seven rolls put us on Road by 26. Recovered it on 43 and closed with a city on 47. Opponent departure limits competitive interpretation.
27. [6e0e128f302f431c](https://openhex.io/games/6e0e128f302f431c) won. Road on 14, two development purchases, no discards. Eleven wheat pips supported a settlement and city together on 42. Gross +1.6, one blocked. The 23 domestic transactions added 15 cards.
28. [a807b0211d1d4d2e](https://openhex.io/games/a807b0211d1d4d2e) won. No wood pips. Monopolies of five and nine on seven and 35. Road on 23 and a city plus settlement on 43. Ten of 16 transactions supported a near-term purchase despite ten discards. Gross +1.2.

## 01:45 UTC

29. [0d7098473f5943e4](https://openhex.io/games/0d7098473f5943e4) won. Army on 43. Monopoly gained seven cards and supported settlement on 52. Cities on 60, 64 and 68. Eight of 19 deals funded a near-term build for us, none for partners. Gross +3.0. We won despite eight discards and six steals.
30. [3fb8f086e0b545d9](https://openhex.io/games/3fb8f086e0b545d9) won with 11. Army before roll 19, first three settlements by 27, city on 35, Road on 47. Gross −0.6 and nine blocked. Nineteen exchanges, ten build dependencies vs one, no discards.

Across the first 30 games, 370 hero prompts immediately following production before any departure yielded one different projected choice, in game 11 at roll 76. Year of Plenty took two ore under V2 and wheat plus ore under V2.1. V2 won there. This probe omits pre-roll decisions, robber rolls, later moves and confirmations, so it cannot identify the entire policy effect. In particular the early winning streak is not evidence of a comparable improvement from changing planners. Replay with PYTHONHASHSEED=0 python -m evaluations.r_ranked_audit on each cohort JSON.

31. [dc5a7fede2404b02](https://openhex.io/games/dc5a7fede2404b02) won. Four cities and one settlement still needed a point. Drew the winning point on 69. Despite 12 blocked, 17 discarded and seven thefts, trades gained 18 cards and ten immediate purchase dependencies vs two for rivals. Gross −2.1.

R38, 128 held-out pairs from 4410000, three other current champions in every game. Combine R36's city funding model with R37's calibrated leaf comparison against unchanged Rproof. Compare the same rotating hero responses on both arms. This is a transfer and self-play stress test. A separate effect needs independent evidence.

## 02:12 UTC

32. [50d9fb311a5e4e31](https://openhex.io/games/50d9fb311a5e4e31) won. Gross −4.9, no ore pips. Upgraded on eight and 32. At roll 44, the original policy would have proposed wood for wheat. V2.1 immediately banked three sheep for brick, three wheat for brick and built three roads to take Road at length eight. That exact sequence closed at ten. V2 might also have won after a negotiation. This was the only discrepancy across the 72 V2.1 post-production prompts before departures, and the second across 393 prompts in all 32 games.

The public eight-game batch finished 8/8, 1485.30 rating, standard error 59.82, rank 41, lifetime 18/56. Queue empty, no active matches. All eight games matched the same three hexlab players as the final five baseline games. One rival departure. No more entries in this batch. The [ranked ledger](auction_ranked_games.csv) includes all 32 games.

[theoryv2](https://openhex.io/bots/73505bf56a214db2) led at 1849.1 on the public four-player snapshot. Of 44 games, 43 completed without a departure. In those 43 the leader won 26. Its 411 original direct trades included 49 two-for-two, 36 two-for-three and 35 one-for-three sales. The same categories were absent in our directly executed original prices in clean games. The leader posted 481 originals per game and made 17.4 deals counting all sources. Both awards were acquired at some time by the same player in 14 of 26 wins and none of 17 losses. These are retrospective outcomes, not decision-time inputs.

In [a win](https://openhex.io/games/3bd57ae05b8e4051), 12 sheep pips with no wheat or ore still enabled a settlement by six, Road on 38 and a first city on 50. In [a loss](https://openhex.io/games/f7591eb755244a02), 26 deals and +12 cards could not hold Road. It changed hands five times and the winner took it on 72. [Another loss](https://openhex.io/games/0640d79be2894c54) captured Road on 63 but reached only eight before the game ended two rolls later.

R39 will compare the incumbent with a single extra package price at the third quote only, using prior public closure weights, joint affordability in one buyer's inferred hand, positive buyer utility, relative gain and an immediate complete build. Keep the same 12-offer limit. Screen 384 fresh matched pairs from 4510000 in Normal/Mixed. No automatic promotion.

## 03:46 UTC

R37 calibrated search cross-check. Two gains, six losses on 1,024 boards. Candidate 345 vs 349, −0.39 percentage points [−0.98,+0.10]. The pilot did not replicate. R39 broader packages, 136 vs 137 in 384 pairs, eight gains and nine losses. No promotional signal. An independent review found that a preceding special two-for-two quote at six points could be offered again because only distinct quotes count toward the cap. Added an exclusion for terms already offered, with a reproducing regression fixture. R40 checks the fix on 128 disjoint Normal/Mixed pairs starting at 4610000. Keep it isolated regardless of this smoke check.

[Leader analysis](R_LEADER.md) found that just 14 of 120 packages closed among the first three offers. One-for-three prices directly supported the buyer's purchases more often than the seller's. Two-for-two exchanges show a more balanced pattern. Estimate the actual next purchases on each side before assuming bigger bundles are better.

## 04:02 UTC · campaign close

R38 at d90a55a9, 128 rotating seats against three copies of V2.1 from 4410000. The combined city and calibrated search variant won 30 vs 25, six gains and one loss, +3.91 percentage points [0,+8.59], exact paired p=.125. Gains were concentrated in seats zero and one. Hold for fresh cross-field confirmation. R40 at bb9da647, 128 Normal/Mixed pairs from 4610000, tied 52–52 after the duplicate quote fix, two gains and two losses, [−3.12,+3.12]. Neither experiment replaces V2.1.

R30–40 used 15,908 full local games, excluding 878 R35 pairs skipped for identical decisions. Four sequential draft batches added 1,024 games. Independent reviews reproduced all nine R34 conversions and verified the 32 ranked results. All 392 observable next actions in the production audit matched, including ten roads with reversed endpoint order. The patched engine passed 1,026 Python tests and the offline UI passed 107 tests. The 03:56 UTC leaderboard recalculation moved the account to #40 at 1489.59 with no further games. See the [release report](AUCTION_V21.md) for evidence, limitations and next experiments.

## 04:04 UTC · transfer and ranked follow-up

At b2d1759, freeze the R38 combination and compare with Rproof on two disjoint panels. R41 uses 256 Resistant boards from 4710000. R42 uses 256 Transfer boards from 4810000. Each rotates seats, matches random streams and uses familiar opponent families on fresh boards. The primary comparison pools both panels equally. Report each field, require positive evidence across fields and rerun decisive pairs to check timing before considering promotion. Keep R38 separate as discovery data.

The public listings now show 13 different lineups among 15 completed games since our last one. The existing account was idle, off queue and on AC power. Run up to four sequential V2.1 games at b2d1759, stopping after consecutive identical opponent trios within this follow-up. Analyze independently from the original 32 games.

## 04:55 UTC

R41 produced 16 gains and five losses against Resistant, 122 vs 111 wins in 256 pairs. This promising single field was one of two planned tests. Recheck this effect against Resistant in isolation on another 384 boards from 4910000, using only the funding module stacked on the incumbent. R38 component replays identified funding as the common change. No change to the frozen pooled R41/R42 assessment.

## 04:59 UTC · two completed games

[Game 33](https://openhex.io/games/5d87a3ad9e454a46), win in seat 1, roll 50. 29 cards produced versus 50.39 expected before blocks, no missed production, six lost to theft. All 23 accepted originals completed. Sixteen were one-for-two. The 16 net cards included nine ore. Thirteen deals helped cover the next purchase for us against one for partners, subject to censoring. Trade 178 helped win Road on 30. On eight visible points four more premium deals funded two developments. Both were victory points. In hindsight two VPs remained in 16 cards, a 1/120 immediate double draw. Good trading created the lead and luck closed early.

The [follow-up ledger](auction_v21_followup.csv) records both games separately from the original learning data. The same three hexlab bots appeared twice, so stop further entries. No departures, no active game and no queue entry. The immediate account was #40, 1494.14 ±58.14, 20/58 lifetime, 18/34 this campaign, including 10/10 for V2.1 against one trio.

[Game 34](https://openhex.io/games/58dc1396d56a4d92), 10–9 win in seat 2. Gross 85 vs expected 95.75. Ten blocked sixes cost 25 wheat. We lost 12 cards to theft. With no wood production the 22 trades supplied +10 wood and +10 cards overall. Five helped fund our next purchases vs six for rivals. Road Building and two settlements on 55 brought us back into contention. Deals 496 and 526 helped buy Monopoly on 71. Of 28 eligible prompts in the follow-up, only roll 75 here differed. V2 would have taken nine sheep, V2.1 took two wood. Both paid six cards through a 3:1 port for two wheat and won with a city on their fourth action in the reference engine, including two compatible hidden histories. This is a recovery under pressure, with no incremental win attributable to V2.1.

## 05:10 UTC

R42 tied 105–105 on 256 Transfer boards with 11 gains and 11 losses. Across R41 and R42, 27 gains and 16 losses. Recheck all 43 flips. To test whether the city forecast transfers independently, add a second Rwealth panel R44 on 256 fresh Transfer boards from 5010000. Require transfer evidence before promotion. Avoid pooling this with the first discovery sample.

## 06:31 UTC · Auction V2.2

R43 on Resistant, 169 vs 165, 12 gains and eight losses, exact p=.503. R44 on Transfer, 121 vs 107, 16 gains and two losses, p=.00131. Freeze Rwealth as [Auction V2.2](AUCTION_V22.md) for a limited future ranked trial. Keep the combined version experimental. All 81 decisive pairs across R41–44 reproduced their recorded summaries, with no detected partial recorded searches on rerun. The original four panels ran 2,304 full games, plus 162 replay games. The [mechanism audit](R_COMBINED_AUDIT.md) found a missed road-to-settlement purchase. Test this separately from the frozen release.

The 06:26 UTC snapshot showed CatanOfflineExpert #40, 1499.47 ±57.80, 20/58, with theoryv2 first at 1847.33. No further entries after game 34. The separate launcher uses an explicit registration command and dedicated key, with a shared client lock. Only local tests ran for this identity. The final Python suite passed 1,037 tests. No user interface or offline policy code changed. See the [setup guide](OPENHEX.md#separate-auction-v22-benchmark) for the next public step once registration is approved.

## 07:07 UTC · connected purchases and end of research window

[Experimental revision 7e29567](https://github.com/azoghby/optimizing_catan_bots/commit/7e29567) checks if a trade makes a road and settlement newly affordable together on the player's own turn. Require a spare road, a spare settlement and a legal edge opening a new buildable site. Apply only when the city forecast would veto the trade. Four focused test cases cover legality, timing, resource use and the frozen default. Keep this on the research branch.

On the previously selected Resistant seed 4710156, the new rule confirmed the turn 41 ore sale for brick and sheep at action 871. The next two actions placed a road and a settlement. Red won on turn 61 instead of losing on 70. It fired just once across 353 hero prompts. The veto-only replay separately confirmed the same mechanism. This is a selected regression, excluded from the strength tests.

| Local panel | Start seed | Pairs | V2.2 wins | Experiment wins | Win flips | Experiment max hero ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R45 Resistant | 5110000 | 256 | 122 | 122 | 0 | 570 |
| R46 Transfer | 5210000 | 96 | 43 | 43 | 0 | 437 |

The three changed R45 summaries (5110025, 5110105, 5110132) differed in negotiation counts. All summary counts for construction and completed deals matched. No R46 summaries differed after excluding timing and identifiers. Exact sequences and activation frequencies are unavailable from these logs. No demonstrated strength improvement. Focus future sampling on public trade prompts with an adjacent legal expansion before spending more full games on this rare condition.

To repeat, use the patched environment at 7e29567 and run the commands below in fresh directories.

```sh
python -m evaluations.goal_arena auctionv22 rlink --matched --games 256 --field resistant --seed 5110000 --workers 8 --out .local/ladder/repeat45
python -m evaluations.goal_arena auctionv22 rlink --matched --games 96 --field transfer --seed 5210000 --workers 8 --out .local/ladder/repeat46
```

The last leaderboard snapshot (06:56 UTC) shows #40, 1498.40 ±57.96, 20/58, with theoryv2 first at 1847.82. No additional public games. The V2.2 research alias is now also refused by the existing-account launcher. A new public registration remains pending approval. The next benchmark should use the frozen auctionv22 alias and track the number of distinct opposing trios.

## 07:10 UTC · final verification

Reconciled 34 distinct game records, 580 transactions, wins and card balances with the public replays. Verified the original account was off queue and had no active game. A mock replacement of the game 34 identity in memory retained the correct win, 22 deals and +10 balance. No new registration. The [historical check](AUCTION_V22.md#historical-trade-check) recorded agreement on 421 first moves, then found ten warnings in 558 pre-departure transactions. Eight involved a direct opposing purchase dependency. Test alternatives on those ten decision points with different opponent responses and paired futures before treating these as causal mistakes. All 1,039 Python tests passed.
