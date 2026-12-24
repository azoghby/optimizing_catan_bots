# Auction V2 research report

**Keep [Sites](../evaluations/goal_v2sites.py) as the OpenHex challenger.** It won 121 more games than Auction on 2,048 new boards. Sites recorded more wins in every seat and on a second, independently seeded set against an opposing Auction and two different traders. No new ranked games were entered. Offline Normal and Expert, the website and the hosted default are unchanged.

## Independent comparisons

| Opponents | Pairs | Auction | Sites | Paired change, percentage points | 95% interval | Exact p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal and Mixed | 2,048 | 550 (26.86%) | 671 (32.76%) | +5.91 | +3.47 to +8.35 | .0000024 |
| Auction, Dealer and wheat-premium trader | 512 | 170 (33.20%) | 224 (43.75%) | +10.55 | +5.08 to +16.21 | .000254 |

[All 2,560 paired win indicators](auction_v2_pairs.csv) are included. In each pair the tested policy replaces the same seat in two separate games. The control in the second line therefore plays against another copy of itself. Each board has one rotating hero seat. Board generation, dice, thefts and draws use matched streams. Players see only their own filtered observations. Changing a move can change when a stream is consumed and what a theft can take.

Sites gained 386 outcomes, lost 265 and matched Auction in 1,397 on the primary set. On the transfer set the counts were 133, 79 and 300. The intervals resample complete pairs 2,000 times. The tests use two-sided exact McNemar probabilities conditional on the number of disagreements. The [protocol](AUCTION_V2_PROGRESS.md) froze Sites before either trial. All scheduled pairs finished. Screening and selected diagnostic replays are excluded from those estimates.

| Seat or field | Auction wins | Sites wins | Games per arm |
| --- | ---: | ---: | ---: |
| First | 153 | 190 | 512 |
| Second | 124 | 169 | 512 |
| Third | 152 | 168 | 512 |
| Fourth | 121 | 144 | 512 |
| Normal | 307 | 352 | 1,024 |
| Mixed | 243 | 319 | 1,024 |

The seat and field rows describe the same primary games. Transfer seat wins were 48/38/39/45 for Auction and 49/64/51/60 for Sites. The first transfer seat gained just one win. These subgroup comparisons are descriptive.

## How Sites plays

[Core](../evaluations/goal_v2core.py) combines five changes. Sites adds a return-placement adjustment. The evidence supports the combination. Only limited evidence separates its components.

1. **Preserve a win before bargaining.** At six or more actual points, [the finish planner](V2_WIN.md) checks purchases, legal road extensions, ports and an eligible Knight before applying a trade penalty. In a constructed regression test Auction could offer sheep for wood at eight, receive acceptance from a nine-point rival, then cancel a guaranteed Longest Road win. Sites confirms and builds. All 589 detected finishes in 250 archived games converted legally. This count measures positive predictions. The bounded search can still miss longer combinations.
2. **Price both sides of a trade.** [Margin](../evaluations/goal_v2margin.py) estimates what the buyer can build across plausible hands and charges more for helping a leader who can spend first. It gives extra value to spare cards that retain trading options. A favorable exchange with a leader remains possible. [Bargain](../evaluations/goal_v2bargain.py) counters selected refused prices when the same supplier can pay in a sampled hand, with up to two attempts per turn and fewer attempts after repeated failures.
3. **Look beyond public points.** [Threat](V2_THREAT.md) combines hidden point and playable card probabilities with possible Army, Road and building finishes. It compares the risk before and after the deal. Late robber decisions estimate harm from theft and missed production. A rival already able to finish is a different problem from a rival enabled by our trade.
4. **Sequence Monopoly.** [The development study](V2_DEV.md) tests whether selling a resource and immediately reclaiming it funds extra purchases. The exact sale must still match before the recovery takes priority. A different counteroffer does not inherit that exemption.
5. **Protect opening income.** [The return pick](V2_LAND.md) favors starting cards and avoids exposing both settlements to the same robber hex. Two different hexes that pay on the same roll are valued separately. In the 512-board selection round Sites beat Core by ten wins, with a paired interval of −0.20 to +4.10 points. This incremental effect remains uncertain.

## Where the extra resources went

| Primary measure per game | Auction | Sites |
| --- | ---: | ---: |
| Original proposals | 131.50 | 134.17 |
| Counters | 0 | 2.47 |
| Deals on own turns | 13.02 | 11.51 |
| Deals on opponents' turns | 3.70 | 4.14 |
| Net cards from domestic trades | +3.87 | +5.99 |
| Cards acquired from bank | 4.81 | 5.20 |
| Development purchases | 4.98 | 5.05 |
| Median of each game's 95th percentile decision time | 34.00 ms | 39.58 ms |
| Longest recorded hero decision | 853 ms | 977 ms |

Sites completed fewer deals while gaining 2.13 more net cards per game. In the full primary sample its added purchases cost one extra resource per game. Of the total 2,048 extra resources spent, roads accounted for 750, settlements 744, development cards 474 and cities 80. The [64-pair replay audit](V2_VALUE_AUDIT.md) found the first material divergence was a hero trade in 56 pairs and an opening pick in seven. The sample deliberately balances outcomes. Use the full population for effect sizes.

The replays exposed a limitation in immediate risk scoring. On seed 2911868, Orange showed eight points. Red had five public and three hidden. Orange stole wood, then offered sheep for brick and wheat. The sheep completed Red's development purchase. Orange spent the brick to reach a new site and settled there on its next turn. The immediate finish model assigned zero incremental danger. This motivated a separate forecast of what becomes reachable after four rolls. In the matched replay Red declined and reached nine points, but Orange still won on turn 52 by using the bank.

The result changed on seed 2910226. At nine points White traded ore for brick and sheep. Orange used its ore port and won on turn 72. Refusing preserved White’s three ore. Six sheep later bought two wheat for a winning city on turn 67. This is a single simulated alternative with matched chance streams. It illustrates the value of preserving a finish, with no guarantee of the same result on different rolls.

## What we left out

- **More search.** [Mixed-source training and paired rollouts](V2_VALUE.md) covered 2,637 archived games and 97 elite replays, split by game or board. The new fit had worse held-out archive log loss than V22 (1.0207 vs 1.0115). Separate studies with 1,360 test and 696 validation continuations found no reliable gain from deeper learned search. [Searching the exact outbound price](V2_ROUTE.md) lost eight net wins across 448 boards. Sites keeps Auction's four-world search. The [architecture audit](V2_AUDIT.md) found the inherited router replaced 68 of 112 selected search actions.
- **Broader strategic changes.** The [deep draft](V2_OPENING.md), [long-horizon paths](V2_PLAN.md), [growth reserve](V2_GROWTH.md) and [early block simulation](V2_BLOCK.md) did not establish a win improvement. [Faster Army development](V2_ENGINE.md) bought more cards but produced only six extra wins on 384 boards. It can delay cities. Separate scarcity pricing looked strong against Auction in R24 but added one win to Core on 512 new boards.
- **Negotiation cuts.** The frozen Adaptive check lost eight net wins in 768 pairs. [Supplier refusal memory](V2_TRIM.md) reduced offers but its combination with Core won ten fewer games than Core in R24. Sites still asks too often for a human interface. A separate [surplus risk policy](V2_RESERVE.md) won 366 vs 353 in 1,024 pairs (+1.27 points, −1.56 to +3.91, p=.413). It buys more development cards while collecting fewer net trade cards. Keep it experimental.

## How to reproduce

Use the research branch before setup. For a fresh checkout run `git clone --branch research/auction-v2 https://github.com/azoghby/optimizing_catan_bots.git` and enter that repository.

Start with the [pinned local setup](OPENHEX_RESULTS.md#reproduce-and-resume). The [progress log](AUCTION_V2_PROGRESS.md) gives seeds, revisions and commands. Use fresh output directories if files from an earlier revision exist.

```sh
python -m evaluations.goal_arena auction v2sites --games 2048 --workers 9 --seed 2910000 --out .local/ladder/repeat26 --matched
python -m evaluations.v2report repeat26 2910000 2048 vary auction v2sites
python -m evaluations.goal_arena auction v2sites --games 512 --workers 9 --seed 3010000 --field transfer --out .local/ladder/repeat27 --matched
python -m evaluations.v2report repeat27 3010000 512 transfer auction v2sites
python -m unittest tests.test_v2evidence
```

The baseline is evaluations.goal_auction.Candidate from 1c273f8. Sites was frozen at e2cdf47. The R26 runner recorded a3c179a and R27 recorded 6a6c781. No policy or reference-engine changes intervened. Timing and deadline-based choices can vary on other machines. The evidence export uses the original local r26 and r27 directories. Raw histories, credentials and private saves stay local.

## Readiness for competition

Use the `auctionv2` alias for the exact Sites class. A short local smoke test exercises all four seats and both standard fields. It requires the local setup above and no account.

```sh
python -m evaluations.goal_arena auction auctionv2 --matched --games 8 --workers 2 --seed 8815000 --out .local/ladder/v2-smoke
```

**Strategy is ready for a limited future ranked benchmark.** No public performance has been measured for Sites. A leaderboard forecast would require real opponents. The local driver fixes seat colors and serializes responses, letting the bidder collect every reply. Opponents share much of the same board code. Model uncertainty extends beyond the paired confidence intervals.

**Keep delivery changes opt-in.** The [integrated offline harness](V2_DELIVERY.md) and [stress audit](V2_STRESS.md) compared 74,823 prompts on 200 independent games with identical actions, pending theft targets and search counts. The cached version used about half the cumulative decision time. Timings vary under load and some earlier runs showed worse peak latency. A separate guard rejected incomplete city histories before they could produce duplicate upgrades. No intact snapshot was rejected. This was an artificial missing-event test, not evidence that a server dropped an event.

The [market adapter](V2_MENU.md) compares all simultaneous prices and can clear outstanding prices with one regular move when time runs low. [Unique](V2_UNIQUE.md) avoids repeating an explicitly rejected counter on overlapping originals. [Departure checks](V2_DEPARTURES.md) account for players who leave while keeping their physical pieces in place. These adapters address real edge cases, but the two primary win estimates were measured without them.

The [clock study](V2_CLOCKMATCH.md) uses [synthetic network delays](V2_JITTER.md) for both arms. In the first 64 pairs Sites won 19 vs 12 (p=.210). The separate 64-pair extension yielded 22 vs 14. On 48 other transfer boards it won 15 vs 8 (p=.092). Power is limited. One late Auction action and one late Sites action occurred across all 352 games. The simulator continued after those misses. Before scaling ranked volume, measure actual request, confirmation and retry timing. Preserve time to review competing offers while ensuring a late confirmation still leaves room for the next compulsory action.

## Final follow-up and recommendation

Across rounds R20–R29 the main arena completed **21,760 local games**. A final [next-turn trade filter](../evaluations/goal_v2horizon.py) won 255/768 vs 263 for Sites (−1.04 points, 95% interval −2.21 to +0.13). The trial used 5355bb6. A subsequent regression fix prevents the experimental filter from vetoing trades with zero increased exposure. That revision has no full-game strength estimate. Sites remains the preferred player.

The next useful decision test is whether a rival can replace a refused purchase through their port or another supplier, and whether our payment breaks a near-complete winning hand. Test those alternatives together. The recorded examples show why a risk charge on every late trade can cost wins. Keep the [clock-constrained comparisons](V2_CLOCKMATCH.md), [hidden-state checks](V2_PRIVACY.md) and [observed trade study](V2_VALUE_AUDIT.md) separate from the independent game estimates. The latter's extra 96 pairs were sealed retrospectively and provide supporting analysis only.

Final regression passed 835 Python tests, including all 4,454 reference road positions, and 107 tests in the existing browser test build. No browser source or packaged policy was changed in the V2 work.
