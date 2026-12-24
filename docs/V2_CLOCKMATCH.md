# Sites and Auction with variable trade deadlines

## Locked design

The primary comparison is 64 paired boards, seeds 8450000–8450063. Any subsequent complete 16-board blocks up to seed 8450127 are reported separately as an extension. The reserve, decision rules, opponents and primary win statistic stay fixed. No tuning uses these outcomes. The harness runs in one process with the local reference engine. It has no registration, queue or hosted API calls.

Each board is played twice. Sites and Auction occupy the same seat in separate games with identical board seed, rival policies and independent matched random streams for dice, thefts and development draws. They do not play directly against each other. The measured seat rotates from zero to three, with opponents alternating four-game blocks of Normal and [Mixed](../evaluations/goal_arena.py). Normal here uses the reference driver's default `browser.engine.Normal`, which adds the road guard to `bots.practice.Normal`. The standard arena's Normal field explicitly uses the base practice policy. Mixed retains the arena's seat-dependent trading styles. Each combination of seat and field appears eight times in the primary set. Auction runs first on even indices and Sites first on odd indices. Even with common randomness, different moves consume streams at different times.

Both policies get the [same live trade adapter](V2_MENU.md) and [same causal delay model](V2_JITTER.md). I fixed the extra six seconds before these games. On offer decisions the clock takes the observed 90th percentile of the last 24 request times with a 650 ms floor, budgets a final negotiation and regular move, then adds that reserve. Both bots can still confirm an existing useful price or close rejected prices with one regular move. No bot reads the upcoming delay. This isolates the policy comparison within the wider adapter. The existing production Auction client does not automatically get this behavior.

A stream is keyed by board and active decision window. The simulation samples 250–1,400 ms base request times, random variation, temporary latency spikes, read timeouts, extra state reads and reply polling. Timing draws are synthetic. They were not fitted to hosted latency logs. Only the measured seat's own active clock incurs these charges. Whenever the policies make different numbers of decisions, the same timing stream can reach different board positions. The local driver serializes rival replies, which cannot fully reproduce changes of price in transit. A simulated miss records the deadline failure and play continues without server penalties. Failed read retries never repeat a write. The local engine rejects illegal submissions and the harness stops if that happens.

## Measures

- The primary estimate is the paired difference in wins, Sites minus Auction. A gain means only Sites won that board. A loss means only Auction won it. The exact two-sided sign test uses the discordant pairs. A 95% percentile interval uses 10,000 paired resamples of whole boards with random seed 8450000. Field splits are descriptive.
- A trading window contains at least one active player trade and ends with a regular move. A late response reaches the client at or beyond the simulated deadline. A missed receipt reaches the server at or beyond that deadline, estimated at half the POST round trip. The audit separately counts all active submissions, including intermediate trades. A thin window has under five seconds of response time left.
- An active deal is a domestic exchange executed on the measured seat's turn, including a counter the seat confirms. A passive deal is an exchange executed on a rival's turn. Net cards equal total received minus total paid across both directions, excluding bank trades. Deals per original offer count active completions, including counters. The number can change with the willingness to ask.
- A conversion is an active deal followed by a paid build or development purchase before another exchange, production, hand-changing card event or turn end. Only the first such purchase counts. A directly enabled purchase also lacks at least one required input in the hand immediately before that trade. No alternative bank payments or follow-up trades are considered. This is a narrow test of card usefulness and cannot prove that a trade caused a win.
- The audit reconstructs the measured hand from that seat's own filtered event log after each game. It checks the active and passive deal counts, net movement, offer count, active confirmations and hero submissions against the reference driver. Uninvolved thefts need no card identity. The engine can omit the collected field on an empty Monopoly. I corrected the audit for this case before restarting the primary queue and excluded the initial instrumentation checks.

## Reproduction

Use the [pinned ladder environment](OPENHEX_RESULTS.md) with OpenHex reference commit `ae15139add42f618cdf32b612b25602cb6470735`. The research checkout started at `47ec595210a288a25060b31301b6b483ea48a296` with the new harness in the working tree. The primary run's source fingerprint is `d25073e3ab2f90114d539e93db615e0da58b27f9b1fb2e03f8347fe0895b7df2`. Each game writes one local JSON record atomically. The report rejects duplicate, incomplete or mismatched pairs.

### Legacy results and new runs

The original 128 pairs and the independent 48 transfer pairs used two **legacy** fingerprints. Those checks did not include the field module, the style helper, the midgame sampler or engine revisions. The two recorded identifiers describe the code coverage at collection time. They do not attest to those omitted files.

The current runner uses a second-generation fingerprint for **future runs only**. It hashes logical file names and contents, including those three modules, the browser policy wrapper, bot model files, the actual imported Catanatron and OpenHex Python trees and OpenHex's seat filter. It also records the OpenHex checkout revision and the Catanatron upstream revision in each game record. The generated Catanatron ladder runtime is a patched copy with no separate Git history, so the imported tree digest covers its modifications. The runner checks prior blocks before writing. Legacy results remain readable via `--report` and cannot be resumed or mixed with a new block.

The commands below create a separate run. For existing local evidence omit `--out` and use `--report` only. The original directory is `.local/ladder/clockmatch/`.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest tests.test_v2clockmatch
python -m evaluations.v2clockmatch --out .local/ladder/clockmatch-new --count 64
python -m evaluations.v2clockmatch --out .local/ladder/clockmatch-new --count 64 --report
```

## Primary results

Sites won 19 of 64 games (29.69%), and Auction won 12 (18.75%). The difference was **+10.94 percentage points**. The paired 95% interval ranged from −3.13 to +25.00 points. Sites gained 15 boards and lost eight, with an exact paired p-value of 0.210. Both won four boards, and neither won 37. The result is compatible with a gain, no effect or some loss.

| Opponents | Boards | Auction wins | Sites wins | Sites gains | Sites losses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal | 32 | 6 | 10 | 7 | 3 |
| Mixed | 32 | 6 | 9 | 8 | 5 |

All 92,558 actions submitted by the four players passed the local reference engine. The two measured seats made 25,826 of those decisions, including responses on other turns. Both retained every active deadline in the simulation despite 391 read timeouts and 446 extra state refreshes.

| Timing and volume across 64 games per policy | Auction | Sites |
| --- | ---: | ---: |
| Active submissions | 10,916 | 11,103 |
| Player trade submissions during own turn | 6,610 | 6,712 |
| Trading windows | 1,530 | 1,564 |
| Missed active submissions | 0 | 0 |
| Thin windows | 0 | 1 |
| Minimum response headroom | 5.48 s | 4.47 s |
| One-action clearances | 401 | 436 |
| Confirmations after new bids disabled | 99 | 91 |
| Median of per-game local decision p95 | 35.04 ms | 44.36 ms |
| Slowest local decision | 451.32 ms | 330.08 ms |

| Domestic trade outcomes | Auction | Sites |
| --- | ---: | ---: |
| Original offers | 4,460 | 4,494 |
| Active deals | 617 | 527 |
| Active deals per original offer | 13.83% | 11.73% |
| Active deals taken from a counter | 334 | 272 |
| Active deals followed by a direct purchase | 174 | 148 |
| Active deals enabling that purchase | 139 (22.53%) | 129 (24.48%) |
| Passive counters sent | 0 | 189 |
| Passive deals | 278 | 319 |
| Passive deals from own counter | 0 | 67 |
| Net cards on own turn | +71 | +99 |
| Net cards on other turns | +157 | +201 |
| Total net cards per game | +3.56 | +4.69 |

Sites proposed almost as often and closed fewer deals on its turn. Its directly enabled purchase rate per active exchange was slightly higher, but ten fewer purchases met that criterion in total. On opponents' turns it completed 67 counters and improved its net receipts by 44 cards. That difference could reflect timing, scarcity and changed board positions. Gross card balance gives no credit for receiving the exact resource needed and cannot establish which decisions produced the win difference.

## Independent extension

I launched the full 64-board extension before opening the primary outcome report. The source fingerprint, clock parameters and policies remained fixed. This block covers seeds 8450064–8450127. The engine accepted all 87,085 actions.

| Sample | Auction wins | Sites wins | Gains / losses | Difference | Paired 95% interval | Exact p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Primary, 64 boards | 12 | 19 | 15 / 8 | +10.94 pp | −3.13 to +25.00 | 0.2100 |
| Extension, 64 boards | 14 | 22 | 13 / 5 | +12.50 pp | 0.00 to +25.00 | 0.0963 |
| Combined, 128 boards | 26 | 41 | 28 / 13 | +11.72 pp | +2.34 to +21.09 | 0.0275 |

Sites won 32.03% of the combined games and Auction won 20.31%. The combined statistic is a secondary summary. The primary test remains inconclusive. The sign of the difference held in each field in each block, but the result does not establish performance against a different population or imply a particular ladder rating.

| Across 128 boards per policy | Auction | Sites |
| --- | ---: | ---: |
| Wins against Normal | 13 / 64 | 20 / 64 |
| Wins against Mixed | 13 / 64 | 21 / 64 |
| Trading windows | 3,001 | 3,030 |
| Missed active submissions | 1 / 21,104 | 0 / 21,485 |
| Simulated read timeouts | 387 | 351 |
| Extra state refreshes | 415 | 469 |
| Minimum response headroom | −0.62 s | 4.47 s |
| Fifth percentile headroom | 16.99 s | 17.18 s |
| Median of per-game local decision p95 | 35.43 ms | 43.65 ms |
| Original offers | 8,479 | 8,549 |
| Active deals | 1,223 | 1,067 |
| Converted immediately | 372 | 326 |
| Directly enabled a purchase | 315 | 287 |
| Passive deals | 545 | 632 |
| Passive counters sent / completed | 0 / 0 | 346 / 119 |
| Net cards on own turn | +133 | +201 |
| Net cards on other turns | +294 | +433 |
| Net cards per game | +3.34 | +4.95 |

The one miss occurred on Auction's turn 56 bank exchange on seed 8450091. The window included a read timeout and the response ended 618 ms late. Auction went on to win that simulation. Sites lost the same board. Both results remain in the comparison. Removing that entire pair as a sensitivity check gives +12.60 percentage points over 127 boards. This does not simulate what a timeout intervention would have done.

The collection of 6,031 response margins allows a simple check on the remaining risk. An additional eight seconds immediately before the final response would have exhausted headroom in five Auction windows and six Sites windows. With twelve extra seconds the counts rise to 28 and 33. These are counts of recorded margins at or below the given delay. They do not model repricing or the server receipt time. The controller still needs tolerance for sudden failures.

```sh
python -m evaluations.v2clockmatch --out .local/ladder/clockmatch-new --start 64 --count 64
python -m evaluations.v2clockmatch --out .local/ladder/clockmatch-new --start 64 --count 64 --report
python -m evaluations.v2clockmatch --out .local/ladder/clockmatch-new --count 128 --report
```

## Transfer protocol

After the original 128 pairs I added an independent `--transfer` schedule on seeds 8460000–8460047. Each seat occurs 12 times. [The transfer field](../evaluations/v2field.py) places one Auction, one wheat-premium trader and one countering dealer in a reproducibly shuffled order among the other seats. The measured seat is the only one subject to clock pressure in both arms. In particular, the opposing Auction uses the ordinary unthrottled adapter. This tests a different market rather than symmetric competition.

The extra command-line option changed the harness fingerprint to `8f07578e20cefcc5b38fe5b711099d9c5e0fa399ec46d08e4f6d94684aae96f0`. Neither the player code nor the guard changed. I compared the 128-board report before and after adding this option and obtained byte-identical results. The transfer schedule writes under `.local/ladder/clockmatch/transfer/`, with separate validation and reporting. Do not pool those outcomes with the first two blocks.

```sh
python -m evaluations.v2clockmatch --out .local/ladder/clockmatch-new --transfer --count 48
python -m evaluations.v2clockmatch --out .local/ladder/clockmatch-new --transfer --count 48 --report
```

## Transfer results

Across 48 new boards, Sites won 15 times (31.25%) and Auction won eight (16.67%). Sites alone won ten boards, Auction alone won three and both won five. The difference was **+14.58 percentage points**, with a paired 95% interval of 0.00 to +29.17 and exact two-sided p = 0.0923. The interval endpoint at zero reflects a discrete bootstrap. This is encouraging evidence of transfer with substantial uncertainty. The wheat-premium rival still won 17 games in the Sites arm.

| Independent transfer sample | Auction | Sites |
| --- | ---: | ---: |
| Legal actions, all seats | 58,712 | 58,092 |
| Active submissions, measured seat | 7,476 | 7,831 |
| Trading windows | 1,074 | 1,117 |
| Simulated missed submissions | 0 | 1 |
| Read timeouts | 122 | 137 |
| Minimum response headroom | 2.60 s | −3.40 s |
| Fifth percentile headroom | 17.75 s | 17.14 s |
| Median of per-game local decision p95 | 36.13 ms | 40.07 ms |
| Original offers | 3,048 | 3,125 |
| Active deals | 494 | 397 |
| Converted immediately | 153 (30.97%) | 130 (32.75%) |
| Directly enabled a purchase | 134 (27.13%) | 115 (28.97%) |
| Passive deals | 325 | 310 |
| Passive counters sent / completed | 0 / 0 | 265 / 127 |
| Net cards on own turn | +89 | +100 |
| Net cards on other turns | +27 | +170 |
| Net cards per game | +2.42 | +5.62 |

Sites received **143 of its 154 extra net cards on rivals' turns**, while completing 15 fewer passive deals. It bought 245 development cards to Auction's 200. In the first 128 pairs both bought the same number, so the increase in purchases appears sensitive to the trading population. Sites still made slightly more original offers and converted fewer deals in absolute terms.

For reference, I separately computed the following SHA-256 digests after the legacy transfer run. They were `f2de0caa6ef25e2bd4d8906432cdc8cd01812dab93c25222fe82911c4ee58c3a` for `evaluations/v2field.py` and `f3b15621310d844b13e16e8c4b416e37f92e27c7ef7249cdea7cd9664070a0bc` for `evaluations/eval_trade_styles.py`.

## Economic sensitivity

These are exploratory Sites minus Auction differences per game. For each metric I subtracted the two totals within each board before taking the mean. The intervals use the same procedure as the win comparison, resampling those differences in ascending seed order with the random generator reset for each column. They have no multiple-testing adjustment.

| Sample | Net cards (95% interval) | Net cards on other turns (95% interval) | Own-turn deals (95% interval) |
| --- | ---: | ---: | ---: |
| Primary | +1.13 (+0.34 to +1.92) | +0.69 (+0.08 to +1.28) | −1.41 (−2.31 to −0.50) |
| Extension | +2.11 (+1.23 to +3.03) | +1.48 (+0.80 to +2.22) | −1.03 (−1.92 to −0.16) |
| Transfer | +3.21 (+2.25 to +4.21) | +2.98 (+2.27 to +3.69) | −2.02 (−3.40 to −0.67) |

## Deadline audit

I replayed the two games with missed receipts under request tracing. Each reproduced the original winner, action counts, trade statistics, clock counts and full sequence of margins. Diagnostic replays are excluded from all sample sizes. The [two window regressions](../tests/test_v2clockmatch.py) reproduce the critical reserves and timing draws independently.

- Auction on seed 8450091, window 67, made its sixth offer with 26,361 ms left against a reserve of 26,272 ms. A latency burst and one read timeout left 401 ms for the bank action. Its estimated receipt was 262 ms late.
- Sites on seed 8460046, window 61, was already barred from making new offers after a read timeout. It confirmed an existing deal with 6,277 ms remaining. Two reads consumed the remaining time before the regular end-turn action, whose receipt was 2,415 ms late. A regular action at the confirmation decision would have left 3,517 ms on that same simulated wire. This is a timing counterfactual only. We cannot infer the winner after abandoning the trade.

Sites won that transfer board and Auction lost. Removing this pair only for sensitivity leaves a difference of +12.77 percentage points on 47 boards, interval −2.13 to +27.66, exact p = 0.146. All 352 original game records passed seat, winner, active submission, window, deadline and card-balance cross-checks. Neither miss affected an actual hosted game.

A separate guard for confirming prices is worth testing before enabling the experimental adapter online. An acceptable price can still be too late to execute safely if it forces another round of reads and a final action. The bid reserve alone does not cover this case. No threshold or policy was changed after examining these games.

## Timing-only follow-up

This exploratory check replays negotiation patterns under fresh synthetic delays. It adds no boards, engine wins or hosted observations to the comparison. A decision to stop the negotiation submits a regular action immediately, with the same simulated think time and POST duration the displaced action would have used. The controller sees only elapsed time and completed requests. If a price cannot be confirmed in time, the follow-up build it would have funded may become unavailable. The timing exercise cannot quantify that gameplay cost.

In an initial screen I replayed four traces under 100,000 independent streams per pattern, starting the controller with an empty latency history. On the three-bid pattern, a 12-second minimum time requirement for confirmations erased five missed receipts while giving up 31 of 85,302 confirmations. Increasing the general reserve from six to nine seconds instead gave up 2,984 and left all five misses. On the long Sites pattern the 12-second requirement reduced 19 misses to 13, giving up 306 of 6,469 confirmations. The nine-second general reserve left eight misses and gave up 1,584 confirmations. I kept the original bid reserve for the next diagnostic.

For that follow-up I used 200,000 fresh streams per pattern and three alternatives to always confirming a selected price.

- **Floor** requires 12 seconds before confirming.
- **Adaptive** requires 5,700 ms plus four times the largest of 650 ms, the guard's observed p90 and the slowest of the last four requests capped at 4,000 ms. This budgets two decisions, a confirmation, two reads and a regular submission.
- **Retry** adds eight seconds to Adaptive whenever any of those last four calls timed out.

Each replay uses `Controller(f"clockmatch:validate:{name}:{i}", 6000)` with zero-based stream index `i`. The pattern names are the lower-case identifiers in the table. All begin at 59,500 ms except `sites`, which begins at 59,593 ms. The first screen used `clockmatch:tail` in place of `clockmatch:validate`.

Use `P` for a proposal with no live offer, `C` for a cancellation with an incomplete offer, and `R` for a rejection with only a live counter. The patterns respectively use one, three and six proposals, two cycles of `PCR` plus one proposal for `counter`, and `PP` plus three cycles of `PCR` and one proposal for `sites`. Each then attempts a confirmation with a live incomplete price list and ends with a regular move on an empty list. The ordinary bid guard can end a trace earlier at any proposal, cancellation or rejection. The first screen also included the six-proposal Auction attempt starting at 59,372 ms with a bank exchange on a live incomplete list in place of the confirmation sequence.

Each cell reports missed receipts followed by confirmation attempts. Attempts can include prices that failed to arrive by the deadline.

| Pattern | Original | Floor | Adaptive | Retry |
| --- | ---: | ---: | ---: | ---: |
| one | 0 / 197,940 | 0 / 197,940 | 0 / 197,755 | 0 / 196,765 |
| three | 9 / 170,534 | 4 / 170,478 | 1 / 169,208 | 1 / 167,972 |
| six | 55 / 80,080 | 12 / 79,463 | 8 / 75,640 | 8 / 74,855 |
| counter | 59 / 65,343 | 16 / 64,804 | 13 / 62,316 | 13 / 61,629 |
| sites | 38 / 12,498 | 23 / 11,918 | 23 / 10,731 | 23 / 10,730 |

Across the equally weighted patterns, Floor reduced misses from 161 to 55 and gave up 1,792 of 526,395 confirmations (0.34%). Adaptive left 45 misses but gave up 10,745 confirmations (2.04%). Retry left 45 and gave up 14,444 (2.74%). Real games need not use these five patterns equally often. The simpler floor merits a closed-loop test. It cannot prevent a read sequence from exhausting the clock before a confirmation decision is available.

### Replay frequency of a second guard

I traced all 96 transfer games again without applying the floor. Every game reproduced the original winner, trade statistics, deadline counts, margins and engine action counts. Before each active confirmation I recorded the remaining time and the reserve estimates. I then matched those 891 decisions in order to active trades in each measured seat's event history. The traces reconciled exactly with the original conversion and net-card totals.

| Existing transfer confirmations flagged for closure | Auction (494) | Sites (397) | Direct purchases following flagged deals |
| --- | ---: | ---: | ---: |
| Below full bid reserve | 74 | 73 | 36 |
| Below 12 seconds | 2 | 1 | 0 |
| Below Adaptive | 5 | 5 | 1 |
| Below Retry | 6 | 6 | 2 |

The 12-second floor would have flagged Auction on seeds 8460004 and 8460045, followed by a bank exchange and a turn end respectively. It would have flagged Sites only on the missed window, where Sites received a net extra card from the wheat-premium player immediately before ending its turn. These counts describe decisions on the original trajectories. They cannot determine the outcomes of modified games.

A guard that closes every negotiation when the full bid reserve is exhausted risks abandoning 147 confirmations and 36 direct purchases here. The compact second guard is more selective. Keep it experimental until a separate closed-loop comparison measures both strategic cost and real clock behavior.

## Independent checks on existing stress traces

These diagnostics use the 200 filtered [adapter stress traces](V2_STRESS.md) starting at seed 96230000. They do not contribute additional wins or boards to the clock experiment. I used the frozen Sites seat for every probe and first checked that the original filtered history reproduced the recorded move.

**Reply timing.** The local driver lets all eligible rivals respond in a fixed order before the current player decides. I replayed the active prompt at the first acceptance or counter when later replies were present. This included unaffordable counters. For an off-turn decision I separately tried answering immediately after the original offer. I removed later replies from the event suffix and reversed only their effects on the open trade list, response lists, next trade identifier and proposal count. The hand and board were unchanged. I did not execute any of these alternatives.

| Probe | Prompts with replies removed | Decisions changed |
| --- | ---: | ---: |
| Active player seeing the first acceptance or counter | 6,445 | 350 |
| Off-turn responder acting before all other replies | 13,714 | 1 |

Of 2,418 active confirmations overall, 1,867 were in the first probe. Sites would have cancelled 245 prices and chosen a different confirmation in 105 cases. The 350 changes equal 14.5% of all confirmations. The single passive change was a counter becoming a rejection. This shows why collecting prices for a short period when the clock permits can matter. It cannot measure the win cost of asynchronous play. A cancellation may still leave a detached counter available.

**Color and search.** The local runner always seats red, blue, white and orange in that order. The pinned game manager shuffles colors and seats separately. I took the first and last distinct prompt on each stress board where the reference seat's cumulative search-fork count increased. This gave 338 positions on 193 boards. For each position I cyclically renamed every public and private-to-seat color label in the filtered state, hero and visible history by one, two and three places. Turn order and all seat roles were preserved. I mapped each move back to the original colors before comparison.

All 1,014 probes still invoked search. The selected move changed on 82 (8.1%). Repeating the changed cases with just the [paired search seed key](../evaluations/goal_fastsearch.py) set to the original color restored 76 of the 82 choices. This implicates Monte Carlo variation in most differences. It provides no estimate of a win-rate shift. Shuffling colors identically within each future matched pair would broaden the sample of search seeds without changing the information available to either player.
