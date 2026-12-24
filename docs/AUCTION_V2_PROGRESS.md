# Auction V2 laboratory

## December 23 · 18:29 UTC

Started from 1c273f8 on research/openhex-ladder. Research stays outside the browser build. No queue entries or hosted games. Baseline is evaluations.goal_auction.Candidate, including its original trading and search logic. Use the [prior runtime](OPENHEX_RESULTS.md) and the corrected road engine for every arm. R20 follows the frozen [confirmation protocol](OPENHEX_PROGRESS.md) with seven workers. Keep outcomes sealed until complete.

```sh
python -m evaluations.goal_arena auction adaptive --games 768 --workers 7 --seed 2310000 --out .local/ladder/r20 --matched
```

Later screens are exploratory. Freeze a finalist before testing on fresh seeds. Use a paired difference in wins on identical board, seat, field and chance streams as the primary measure. Record gains and losses, paired uncertainty, offer count, execution count, latency, and any failures. Report opponent groups separately. The local engine serializes offers and cannot predict network latency or leaderboard rank.

## 19:19 UTC · R20 and R21

The public [leaderboard](https://openhex.io/api/leaderboard/4p) snapshot at 18:26 UTC places CatanOfflineExpert 42nd, 1356.59 ±111.03 standard error, still 2/24. Daddy-o-0.8 leads at 1759.66 ±25.07. The prior session reported 41st. No additional ranked games.

R20 completed all 768 pairs. Auction won 204 to Adaptive's 196. Adaptive gained 88 and lost 96 (−1.04 percentage points, paired 95% bootstrap −4.43 to +2.47). Auction → Adaptive per game, originals 130.32 → 112.80, own deals 13.13 → 12.31, other deals 3.72 → 3.84, net cards +3.91 → +3.44, draws 5.05 → 5.18, bank cards 4.77 → 4.74. Median game p95 was 25.99 → 24.81 ms and worst hero decision 521 → 516 ms. Neither had incomplete searches. Preserve Auction.

R21 at ea04732 isolates six changes. See [openings](V2_OPENING.md), [threats](V2_THREAT.md), [Monopoly](V2_DEV.md), [paths](V2_PLAN.md), [search](V2_VALUE.md). Bargain adds a small number of counters on refused prices. It models the other side's likely project gain conditional on their public hand distribution, asks only for feasible payment and reduces the per-turn limit for opponents who repeatedly leave counters unfilled. This tests the bilateral reasoning motivated by [the analysis of trading dialogues](https://homepages.inf.ed.ac.uk/alex/papers/cogsci2012.pdf). The cap does not infer why a proposal failed.

```sh
python -m evaluations.goal_arena auction v2opening v2threat v2dev v2plan v2bargain v2stratified --games 320 --workers 9 --seed 2410000 --out .local/ladder/r21 --matched
```

## 20:41 UTC · R21 screen and R22 design

All 2,240 requested games completed. A shell wrapper reported an error after the arena finished because zsh reserves the variable status. Checked every row count and the final arena report. Corrected the wrapper. On 320 boards Auction won 84. Opening won 79 (14 gains/19 losses), threat 87 (4/1), Monopoly 85 (3/2), plan 83 (31/32), bargaining 90 (32/26), stratified 87 (9/6). All paired intervals cross zero. Bargaining averaged 2.175 counters, off-turn deals rose from 3.68 to 4.26 and net cards rose only from 4.09 to 4.13. The [audit](V2_AUDIT.md) identified a winning cancellation and search choices overridden by downstream bid selection.

R22 (9de18e6) combines threat, Monopoly and bargaining. Independent arms test [growth](V2_GROWTH.md), [Army development](V2_ENGINE.md) and charging for supplier benefit when selecting a counterparty. The transfer field introduced afterward draws exactly one Auction, one wheat-premium trader and one moderate countering dealer, shuffled independently of the hero seat. It is a new stress test.

```sh
python -m evaluations.goal_arena auction v2growth v2engine v2margin v2package --games 384 --workers 9 --seed 2510000 --out .local/ladder/r22 --matched
```

## 21:42 UTC · R22 outcomes and R23

On 384 boards Auction won 103, growth 99 (9 gains and 13 losses), Army engine 109 (67/61), margin 110 (58/51) and tactical package 108 (40/35). All two-sided exact p values exceed .5. Engine raised draws 5.28 → 6.47 but cut net cards +4.11 → +3.05. Margin raised net cards to +6.08 while executing 12.15 own deals versus 13.56. Neither statistic establishes improved winning strength.

R23 at b0c9e96 tests [win verification](V2_WIN.md), [project disruption](V2_BLOCK.md), [routed search](V2_ROUTE.md), and a combination with the margin test, Monopoly, threat, counters and protected wins. Test the individual arms against Auction with the original cap. A turnover in search selection has value only when it changes what actually gets sent.

```sh
python -m evaluations.goal_arena auction v2win v2block v2route v2mix --games 448 --workers 9 --seed 2610000 --out .local/ladder/r23 --matched
python -m evaluations.v2report r23 2610000 448 vary auction v2win v2block v2route v2mix
```

## 22:54 UTC · R23 and integration review

Auction won 134/448. Protected win 135 (3 gains and 2 losses), block 134 (44/44), route 126 (3/11, exact p=.057), mix 149 (88/73, +3.35 pp, −2.23 to +8.93, p=.270). All fifteen net wins for mix came against Normal, with a tie against Mixed. Own-turn deals decreased 13.42 → 11.43, net cards increased 4.20 → 6.19, and median game p95 rose 30.53 → 35.49 ms. This is a selection result. Do not promote it from this sample.

An independent execution audit of 384 generated late positions converted all 185 claimed wins. A separate fixture identified a false victory when two other seats tied at three Knights after the holder left. Require a strict lead when claiming the vacant award. Independently reviewed interactions showed the risk layer could suppress a Monopoly sale that is immediately recovered, or fall back to a price rejected by Margin. Core puts exact recovery outside threat filtering and reapplies the same valuation to alternatives. Win remains the first check.

R24 at e59cf21 separately measures supplier-specific [refusal memory](V2_TRIM.md), revised Core, both together (Lean), and a larger price premium on scarce resources and port access. [Keizer et al.](https://www.semdial.org/anthology/Z15-Keizer_semdial_0015.pdf) trained against a learned market. Our transfer test instead varies response rules and includes another Auction to probe dependence on Normal. [POMCP with Human Preferences](https://sorinmd.github.io/files/papers/AIIDE-2018.pdf) motivates separating beliefs about holdings from willingness to deal. A public refusal without evidence of affordability is weak evidence.

```sh
python -m evaluations.goal_arena auction v2core v2lean v2trim v2scarcity --games 512 --workers 9 --seed 2710000 --out .local/ladder/r24 --matched
```

## December 24 · 00:08 UTC · R24 and R25

The R24 screen gave 117/512 Auction, 174 Core (104 gains and 47 losses, +11.13 pp, 95% bootstrap +6.64 to +15.82, exact paired p=.000004), 164 Lean (94/47), 122 Trim (30/25), 156 scarcity (92/53). Core gained 40 wins against Normal and 17 against Mixed. Auction scored just 22.85% in this sample, low compared with earlier sets. Treat all of these as selection estimates. Core's +6.18 net trade cards versus Auction's +3.89 is consistent with buying less often at a disadvantage. It still posted 133.51 originals to Auction's 129.88. Lean averaged 126.03. The separate [opening audit](V2_LAND.md) reconstructed all 1,920 prior paired starting boards, motivating a second-site intervention.

R25 at e2cdf47 compares Core on fresh boards with and without the new second placement (Sites) or scarcity pricing (Market). Land uses the same placement adjustment with Auction. The transfer crash on a wheat-premium counter was fixed by getting the color from the actual action. Nine smoke games completed across 14,246 actions after the fix. Two regression tests cover the unintended sale and repricing interactions.

```sh
python -m evaluations.goal_arena auction v2core v2market v2sites v2land --games 512 --workers 9 --seed 2810000 --out .local/ladder/r25 --matched
```

## 01:40 UTC · freeze for independent confirmation

R25 on 512 matched boards gave Auction 134, Core 166 (101 gains/69 losses), Core with scarcity 167 (96/63), Sites 176 (109/67) and Land alone 141 (23/16). The [disagreement study](V2_DISAGREEMENT.md) independently reproduced 32 R24 games. The [menu study](V2_MENU.md) highlights limitations of the current adapter. Neither study changes the trial player.

Freeze **evaluations.goal_v2sites.Candidate** at e2cdf47. R26 primary comparison uses 2,048 entirely new paired boards against the rotating Normal/Mixed field, two-sided exact McNemar at .05, paired bootstrap interval and seat/field splits. No tuning to R26. R27 separately uses 512 new transfer boards with one Auction and two contrasting partners. Report it separately regardless of outcome. Test additional research variants outside both of these samples. No change to the original ranked entry or browser.

```sh
python -m evaluations.goal_arena auction v2sites --games 2048 --workers 9 --seed 2910000 --out .local/ladder/r26 --matched
python -m evaluations.goal_arena auction v2sites --games 512 --workers 9 --field transfer --seed 3010000 --out .local/ladder/r27 --matched
```

## 04:09 UTC · R26 primary result

On all 2,048 fresh pairs at a3c179a, Sites won 671 and Auction 550. Sites gained 386, lost 265 and tied on 1,397 binary outcomes. The paired estimate is +5.91 percentage points (95% bootstrap +3.47 to +8.35), exact two-sided p=.000002405. Normal 352 vs 307, mixed 319 vs 243. Seats 190/169/168/144 vs 153/124/152/121. All eight groups of 256 boards were included. Median game p95 was 39.58 versus 34.00 ms, peak 977 versus 853 ms, with no search below two pairs. Per game Sites made 134.17 originals and 2.47 counters versus 131.50 and zero, closed 11.51 own deals versus 13.02, and netted +5.99 cards versus +3.87. This does not establish a rank. R27 is running unchanged.

The [privacy stress test](V2_PRIVACY.md) found no action or target changes in 3,875 paired decisions. [Incremental evidence](V2_MEMORY.md) reduced typical processing time but increased some latency peaks. [Clock stress](V2_CLOCK.md) revealed that network delays can dominate decision time. None of these experimental adapters is part of the primary comparison.

## 05:28 UTC · R27 transfer and R28 successor

On all 512 independent transfer pairs at 6a6c781, Sites won 224 vs 170, gaining 133 and losing 79. Difference +10.55 pp (+5.08 to +16.21), exact p=.000254. Seat counts 49/64/51/60 vs 48/38/39/45. The roster includes Auction in both arms. These are hero wins against identical lineups, not a direct two-player test. Sites made 120.96 offers and 4.89 counters per game versus 118.97 and zero, nets +6.60 vs +3.10, median game p95 58.08 vs 54.01 ms and maxima 547 vs 684 ms. No searches below two pairs. This is evidence of transfer within the simulator. Every rival still shares elements of our board policy.

R28 keeps Sites as control and tests the [Reserve](V2_RESERVE.md) challenger in isolation. The [integrated local seat](V2_DELIVERY.md), [retry experiment](V2_JITTER.md), [departure checks](V2_DEPARTURES.md) and [overlapping prices](V2_UNIQUE.md) are separate compatibility experiments. Neither confirmation uses these changes.

```sh
python -m evaluations.goal_arena v2sites v2reserve --games 1024 --workers 8 --seed 3110000 --out .local/ladder/r28 --matched
```

## 06:38 UTC · surplus risk and longer-horizon defense

R28 at 47ec595 on 1,024 matched boards gave 353 Sites wins and 366 Reserve wins (114 gains, 101 losses, +1.27 pp, −1.56 to +3.91, exact p=.413). Reserve increased draws from 5.07 to 5.67 per game and reduced net cards from 6.19 to 5.59. No promotion. The archived browser target passed 107 tests across 20 files with a single Vitest worker.

R29 at 5355bb6 evaluates one more change on fresh boards, separately from the primary validation. When a rival at six or more estimated points seeks a trade, compare how likely they are to afford a scoring project after four rolls before and after the deal. Price a road that opens a settlement corridor, using public holdings evidence and observed ports. Compare with our gain before declining. This forecast holds the board static and assumes port imports are available. It does not simulate each subsequent trade, change of award, seven or development draw. The example from R26 inspired the idea and is excluded from the fresh estimate.

```sh
python -m evaluations.goal_arena v2sites v2horizon --games 768 --workers 8 --seed 3210000 --out .local/ladder/r29 --matched
```

## 07:25 UTC · R29 and independent review

Horizon won 255/768 to Sites' 263. It gained eight, lost 16 and matched 744. The estimate was −1.04 points (−2.21 to +0.13, p=.152). Keep Sites. R29 used 5355bb6. Afterward an independent unit probe found a negative risk allowance could veto even a reduction in exposure. The experimental policy now has a floor of zero at c9f9c12. No win-rate estimate is claimed for that fix.

The ten numbered rounds sum to 21,760 full arena games. This excludes smoke tests, historical continuations, deliberate replays and separate stress experiments. Rechecked all four-seat grids and regenerated the two frozen [evidence tables](auction_v2_pairs.csv) with no changes. Independent stratification by seat and field left the primary interval unchanged and moved the transfer upper endpoint by one win. No rank or rating was inferred. The historical audits and research harness use local files outside version control. The report links descriptions and commands for each.

The changes after 1c273f8 are confined to evaluations, tests and documentation. Branch research/auction-v2 also inherits pre-existing local commits that are absent from origin/main. Publishing this branch does not merge those older changes into main or change the website. The validated player is the Sites class, imported directly by the auctionv2 alias. The local smoke command completed eight further pairs. No additional ranked game was requested or entered.

Final check at 07:25 UTC passed 835 Python tests and 4,454 road positions, along with the earlier 107 Vitest checks. The stricter report validation rejects mismatched seat identities. The 2,560 evidence rows match their original runs.

```sh
OPENHEX_ROAD_REPORT=.local/openhex/competition/report2.json python -m unittest discover -s tests -t .
(cd .local/web/ui && npm test -- --run --maxWorkers=1 --minWorkers=1)
git diff --check 1c273f8
```
