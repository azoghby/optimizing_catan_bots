# Auction V3 research ledger

## 2026-12-26 17:45 UTC · prespecified protocol

Start c26979f, research/auction-v3. Freeze evaluations.goal_auctionv22.Candidate (verified identical to Rwealth). Python 3.12.15, NumPy 2.5.5, NetworkX 3.7, patched Catanatron 3.3.0, OpenHex ae15139add42f618cdf32b612b25602cb6470735, PYTHONHASHSEED=0, OPENBLAS_NUM_THREADS=1. Ten cores, 16 GiB memory, 24 GiB free disk, battery 39%. Only light checks and cached work until AC power. No other Python jobs, no public play. Four-player leaderboard computed 17:41:09 UTC showed AuctionV22 #26 (1583.43, 20 games), theoryv2 first at 1865.49.

Reproduced both deal panels from checked-in data and passed 13 focused tests. General −1.57 pp, exploratory late +2.94 pp, no promotion. The two panels overlap. Cache includes all 20 V2.2 ranked games. Use archived data and 130000000–130999999 for training, 131000000–131999999 for throughput and exploratory screens, 132000000–132999999 for selection. Reserve 139000000–139001023 for a single final challenge, no inspection before freeze. Never use final boards for training. Rotate all four seats in complete blocks. Assign distinct seed blocks per stage. Every future from one root stays with that root.

Primary endpoint is the paired difference in full-game hero wins across 1,024 unseen boards with equal counts for Normal, Mixed, Resistant and a new lineup (V2.2, low-trade and another strategic rival). Aim for 64–256 boards per exploratory screen, then at least 256 independent selection boards, using fresh seeds. Start with throughput and two generations of paired decision training. Use at least eight futures per priority position where feasible. Log failed trials. Do not substitute branched outcomes for full wins.

Require a positive lower 95% board bootstrap bound, paired exact p below .05, gains in at least two fields, no field worse by more than 3 pp and no seat worse by more than 5 pp. Require zero illegal moves, timeouts or unhandled exceptions, all discordant summaries reproduced, pooled hero p99 no more than max(1.25 times incumbent, incumbent + 25 ms), max below 3 s and recorded incomplete search or fallback rates no more than 0.5 pp above control. Retain uncertainty when no changes occur. Use an independent review before promotion. If no candidate qualifies for confirmation, leave the reserve untouched. Keep all ranked aliases unchanged.

## 17:52 UTC · replay and literature audit

From the [4p leaderboard](https://openhex.io/leaderboard/4p), sampled ten recent games per focal player and deduplicated to 42 games. Count each focal player also when encountered in another sample. In the completed, no-departure sample [theoryv2](https://openhex.io/games/7001ea1bf0bb4721) averaged 563.5 offers in 11 wins and 517.8 in four losses. [Daddy-o 1.0](https://openhex.io/games/17eeae3760ee4109) averaged 18 in five wins and 22.5 in six losses. [Nimbus-A5](https://openhex.io/games/7900ac23662a47af) averaged 6.2 closed deals in five wins and 7.6 in 12 losses. Shared games, match duration and selection confound these comparisons. Test response probabilities by terms and prior behavior. Do not optimize offer count.

- [Szita et al.](https://spronck.net/pubs/ACG12Szita.pdf) motivate testing selective search against a static policy on settlement races.
- [Cowling et al.](https://eprints.whiterose.ac.uk/id/eprint/75048/1/CowlingPowleyWhitehouse2012.pdf) motivate resampling compatible hands and sharing decisions across indistinguishable states. Verify the observation before intervening.
- [Bayes’ Bluff](https://arxiv.org/abs/1207.1411) motivates shrinking uncertain player histories toward a population prior.
- [Trading dialogue research](https://www.ros.hw.ac.uk/items/0a3b6cc4-a166-4b5f-8656-b576898683dc) motivates learning the value of negotiation choices. Score subsequent wins, including rejected offers and forgone purchases.

Focus the first learned intervention on confirmations with a rival at seven or more visible points. Predefine a low-dimensional ridge with regularization 16, cancellation threshold +0.025, one mean label per board, compare always cancel and the purchase rule. Use five chronological archive blocks of 40 and separate the general panel. Exploratory only. Replicate on new worlds before treating apparent gains as promising. Battery 38%.

## 17:58 UTC · first four generations

- Arena and independent checks in 6963f1d. Value and trade experiments in 264346a. The four-seat calibration improved log loss on 52 historical games with an interval spanning zero, and regressed locally. See [value](V3_VALUE.md), [trade](V3_TRADE.md) and [audit](V3_REVIEW.md). The revised purchase rule flagged 16 of 253 executions before win exceptions, including seven from wins.
- [Response model](V3_ADAPT.md) in 1f67701. The per-seat model improved log loss on 21/21 later games. Both chronological groups included a departure. Excluding the later departure and equally weighting the 20 remaining games, log loss fell from 0.42764 to 0.35656. Direct acceptance Brier improved from 0.04238 to 0.04118. Only explicit responses were labeled. Of 200 archived premium bids the adaptive policy changed 65, and 32 changes distinguished it from population-only ranking. No win claim.
- Learning runner and tests in 63af7b3. Rebuilt all archived feature vectors from original filtered prefixes. Each fit used only completed earlier index blocks. Late evaluation against V2.2 yielded +15/−11 across 136 paired futures from 68 boards, +2.94 pp (board bootstrap −5.15 to +11.03). Always cancel gained three net wins. Last block lost one net win. General evaluation yielded +20/−19 in 318 pairs from 159 boards, +0.31 pp (−3.77 to +4.72). Always cancel lost eight net wins. Distinct training runs, overlapping boards. The feature-only margin comparator omits tactical safeguards. Model in f650840 reproduced exactly on a second fit. Its 51 switches across all 85 late prompts include training data. No promotion.
- [Opening](V3_OPEN.md) at 85fec8b changed only 5/200 archived openings. The 3/20 changed ranked openings include both of the target examples. Do not infer a win effect.
- Small new-world throughput pilot running one worker on battery. Six late boards, 48 pairs. Original pilot used the initial loop implementation before adding stronger restart validation. Never combine this pilot and reruns of the same seeds.

Reproduce from the patched environment in OPENHEX.md with the original 200 stress traces in .local/ladder/v2stress. Use a separate output directory per immutable source version. Local metadata contains seat-filtered views. Do not commit output directories.

```sh
python -m evaluations.v3_loop .local/v3/late-archive
python -m evaluations.v3_loop .local/v3/general-archive --panel general
cmp .local/v3/late-archive/next.json evaluations/deal_data/v3_late.json
python -m evaluations.v3_loop .local/v3/eight --smoke --worlds 8
```

## 18:09 UTC · AC power and active trials

- Throughput on battery with one worker was 413 seconds for 48 pairs of late continuations. See [report](AUCTION_V3.md) for individual board counts. The full run below replaces this subset.
- First pilot at 0e414b6, v3adapt versus V2.2, 131000016–19 against Normal, 69 seconds. Each won 2/4 with identical win indicators. V2.2 proposed 563 offers across 1,326 moves, adaptive proposed 610 across 1,444 moves. Pooled decision p50/p95/p99/max were 6.03/15.23/31.65/88.13 ms and 7.19/24.85/78.97/127.91 ms. No incomplete searches, fallbacks or illegal actions. Exploratory p99 exceeded the gate. On 131000017 the challenger played 93 turns against the control's 67. That board accounted for 28 of 33 adaptive decisions over 50 ms. Its diagnostic replay matched the action digest. The observation hook consumed 2.396 s, cumulative ranking only 0.047 s.
- Per-seat V2 observation cache, opt-in at df9d21b, verified matching actions, targets and search counts over 1,387 prompts from archive indices 0–3 (V2.2, 28.636 to 15.110 s) and 2,983 prompts at indices 4–11 (adaptive, 65.667 to 36.442 s). Microbenchmarks have shared terrain caches and were under load. Cache use must match between arms.
- AC connected at 18:04 UTC. Frozen source exports of fa2932f launched the late eight-world panel, 85 boards, 680 pairs on two workers, and adapt64, four workers. At df9d21b the retry64 panel uses two more workers. Run adapting prices and filtering retries separately. No final boards inspected. Check forecasts against wins. Related reviews cover [timing](V3_TIMING.md) and [arena](V3_ARENA_REVIEW.md).

```sh
# fa2932f
python -m evaluations.v3_loop .local/v3/late8 --worlds 8 --workers 2
python -m evaluations.v3_arena .local/v3/adapt64 v3adapt 131001000 64 --workers 4
# df9d21b
python -m evaluations.v3_arena .local/v3/retry64 v3retry 131002000 64 --workers 2 --cached
python -m evaluations.v3_cachecheck auctionv22 --count 4
python -m evaluations.v3_cachecheck v3adapt --start 4 --count 8
```

## 18:13 UTC · next screen, specified before running

Cache replay reproduced all eight Normal pilot traces, including winners, turns, action sequences and counts. Use identical cache mode on both sides. On 128 shared new boards starting at 131003000, test seven challengers against one frozen control per board. Challengers are v3adaptpop, v3market, v3growth, v3block, v3plan, v3learn and v3trade. Rotate execution order within each field and seat. Include every board regardless of exposure. Record first changed action and flag nonhero divergence. Shared control means correlated comparisons. Count the 1,024 actual games once and interpret the seven results as screening only. Examine timing before any selection. A lower win count against V2.2 with no compensating mechanism rules out the unchanged candidate for selection. Test a revised version on a distinct panel.

Full regression checkpoint before reserve and growth additions passed 1,113 Python tests. [Reserve](V3_RESERVE.md) reproduced 75/75 incoming acceptances and changed only the motivating case. [Growth](V3_GROWTH.md) changed 59 older decisions on 38 boards. Each of 58 bank probes continued to a draw. [Selective retries](V3_MARKET.md) retained seven of eight historical closes. None of these establishes an improvement.

## 18:31 UTC · first complete screen

Adaptive pricing won 21/64 versus V2.2's 19/64 on 131001000–63, +9/−7, +3.125 pp [−7.81,+14.06], exact p=.804. The [screen analysis](V3_ADAPT_SCREEN.md) found higher yield per proposal, with a smaller card margin and two net losses in Mixed. Under the original fa2932f export, `python -m evaluations.v3_verify .local/v3/adapt64 --workers 2` reproduced all 16 flipped pairs, 32 extra games excluded from win counts. No timeout or partial search. Pooled p99 was 146.95 ms against 135.09 ms. No promotion. [Uniform supplier checks](V3_UNIFORM.md) ruled out a high-impact role for fractional feasibility weights in the archived sample.

At 6f09e2f the shared comparison launched with `python -m evaluations.v3_panel .local/v3/panel1 131003000 128 v3adaptpop v3market v3growth v3block v3plan v3learn v3trade --workers 4`. At 62e083f schedule a direct paired ablation of prior versus adaptive pricing on independent 131004000–131004127 with cache enabled. This secondary endpoint is conditional on the offer model. Use it to decide whether to retain within-game learning in combinations.

## 18:40 UTC · second screen and hidden-state audit

Retry filter at df9d21b won 26/64 against 25/64, +2/−1, +1.56 pp [−3.13,+6.25], exact p=1.0. Own offers per own turn 8.204→7.640, deals per 100 original offers 8.10→8.93. Net cards per deal .244→.235. Filtered p99 118.08 ms versus control 114.02 ms, maximum 620.88 vs 403.96 ms. No incomplete searches or fallback. All three discordant pairs reproduced under the original source, six replay games excluded. Only Resistant had a net gain. Keep experimental.

The [reconstruction audit](V3_RECONSTRUCTION.md) verified 16 filtered roots and 32 legal entry actions. Repeated assignments are possible, and reconciling revealed Knights by slot can overweight those with additional Knights. Interpret the policy comparison conditional on this sampler. The [belief study](V3_BELIEFS.md) found little support for reweighting uncertain inventories on explicit refusals. The [return draft](V3_DRAFT.md) changed 87 of 612 historical picks. Treat earlier forecast access as a candidate mechanism only.

Power attached. Other work is sharing the CPU. Keep concurrency bounded, use complete checkpoints and check throughput and thermal load. No inspection of unfinished outcomes.

## 19:02 UTC · second shared screen specified before play

The cached historical study found 147/150 first affordable city turns already produced a city on that turn. [Where to upgrade](V3_YIELD.md) changes 19/136 first-city decisions. On the original prefixes and the recorded next 16 rolls, 16 complete windows yielded 89 gross incremental cards instead of 49. Other players could respond differently. Compare the strength of a higher-production upgrade separately from the [return draft](V3_DRAFT.md) and from their combination. [Independent review](V3_GROWTH_REVIEW.md) found that promised future trade credit can be speculative and that a second-draw hold may repeat.

Next shared screen on 131005000–131005127 with the cache on both sides. Test v3draft (return settlement), v3yield_site (first city), v3builder (both), v3select (both plus selective retries), v3expand and v3expand2 (first or second draw), and v3patient (one early opportunity without speculative exchange credit). Each comparison has the same V2.2 control and all 128 boards. Interpret component and interaction differences as development evidence. Retain later unseen selection boards for meaningful contenders and test generalization on an anonymous [trading challenge](V3_RIVALS.md).

## 19:25 UTC · forecast ablation and next learning protocol

Learning128 at 62e083f, adaptive versus population, 56 vs 54 wins, +12/−10, +1.5625 pp [−4.69,+7.81], p=.832. All 22 flips reproduced at identical action hashes. Zero incomplete searches or timing fallbacks. Pooled p99 92.05 vs 87.53 ms. [Material comparison](V3_TEMPER.md) showed identical purchases, rolls as actions, transfers and other material actions on 69/128 boards even though offers diverged everywhere. [Completed purchase audit](V3_PURCHASE_FOLLOWUP.md) found just four boards where early draw count changed. The novel field lost five net wins. No selection based on this ablation alone.

At fd50d73, `python -m evaluations.v3_panel .local/v3/panel2 131005000 128 v3draft v3yield_site v3builder v3select v3expand v3expand2 v3patient --workers 2` launched at 19:09. The panel1 and panel2 outcomes are still sealed. Predeclare a secondary board-conditional policy comparison on each 128-board panel separately. Train on the first 32 boards, choose before observing the next 32 and repeat through 128. Predict paired win change using only static resource production, city vs road scarcity, production concentration and high-yield site availability, with a fixed ridge penalty 256 and intercept penalty 64. Select a nonincumbent only above predicted +.025. Compare with V2.2 and a rolling best fixed policy. Selection on these same historical screens is exploratory. Never use opponent identities or future board outcomes to choose at runtime.

## 19:42 UTC · first shared comparison

The seven-policy exploratory screen at 6f09e2f finished 1,024 games. Recomputed source fingerprint a0bd88fd43228ea8f28d727c71d00b53e971df144e4ebd06d3a4d7057c4c4b92. Best observed v3trade 60/128 vs 49, +15/−4, +8.59 pp [2.34,14.84], unadjusted exact p=.0192. Seven-way selection prevents a confirmatory claim. Freeze v3trade unchanged for a 256-board secondary replication on 131006000–131006255 before integration choices. All four fields, cache both arms. This is a screen. Selection and final boards remain disjoint.

The static board selector tested 96 forward boards from panel1. It picked trade 62 times, plan 24, market eight, and the incumbent twice. It won 40 versus the incumbent's 33, matching the past-best fixed arm's win indicator exactly on all 96. No incremental evidence for board conditioning. Use `python -m evaluations.v3_context .local/v3/panel1 .local/v3/context1`. The seven archived integrity checks passed with zero rival-first switches. All were verified against their own original source export.

## 19:45 UTC · one-move confirmation

Prespecify one further diagnostic. Replay each of the 65 first differences between v3trade and frozen V2.2 in panel1, without selecting by winner. Use the original rival lineup and eight paired futures per position at base 130200000. Both arms play V2.2 thereafter. This tests whether the first intervention survives new dice, deck and theft outcomes. It estimates neither the full-policy effect nor the public win rate. Include ties and failures. The first isolated dry test on 131003000 used seed 130290000 outside this grid. One hand sample produced two wins.

## 19:52 UTC · independent checks and conditional learning plan

19/19 discordances replayed. [Trade review](V3_TRADE_REVIEW.md), [negotiation interactions](V3_INTERACTION.md) and [first decisions](V3_TRADE_CASES.md) document the screen. Of 65 first differences, 47 trades closed in the control. Two rivals still built the same city via the bank. Record no causal attribution from these suffixes.

Repeated legacy late decisions at fa2932f finished all 85 × 8 pairs. On the 68 forward boards, the learned rule made zero switches and matched the incumbent at 181/544. Always cancel lost 20 net wins (+54/−74, −3.68 pp [−7.90,+0.74]). The unprotected margin comparator lost eight (+16/−24). Across all 85 including training, canceling when the premium quote gave no new access lost 26 net wins in 272 futures from 34 boards. These are historical stress prompts. They differ from the full policy and from the first disagreements of the new screen.

At f74952f launched `python -m evaluations.v3_branch .local/v3/panel1/v3trade .local/v3/action8 --workers 3`. Before opening labels, prespecify a second decision learner. On 32-board chronological blocks, average all eight futures per exposed board. Shrink the mean toward zero with 16 prior boards. For each of four attributes (response type, six visible vs higher, any newly affordable rival build/draw vs none, any newly affordable own build/draw vs none), shrink the within-group mean toward that global mean with 12 prior boards. Average those four predictions. Decline only above +.025 estimated win change. Compare with intervening on every disagreement and never intervening. Include all unexposed boards as zero changes for an opportunity-weighted estimate. Use all earlier blocks only. Treat this as exploratory given the selection of v3trade on the same panel.

## 19:55 UTC · future validation changes

[Branch review](V3_BRANCH_REVIEW.md) identified a seeded ordering issue on multi-resource counteroffers and insufficient checks on resumption. At 241a2ba, restore resource order, alternate the execution order, attribute each outcome by world and move digest, monitor all seats, restrict interventions to trade vetoes and reject selection, final and incomplete panels before reading their outcomes. At 4f08f27 an order-sensitive fixture (131003006) ran two paired pilot futures at base 130280000. Both were ties. The first action8 job remains an exploratory diagnostic only. Repeat all 65 disagreements at base 130300000 using the revised harness before drawing conclusions. Keep both samples distinct. The 32-board forward protocol was implemented at beb11fd. The [anonymous challenge](V3_RIVALS.md) is available separately at c034982. No changes to primary opponent fields.

## 20:12 UTC · economic interaction screen fixed before the replication

Run a third shared panel on 131007000–131007127 with v3trade, v3access, v3market, v3deal, v3plan, v3budget and v3economy. Test [net savings](V3_ACCESS.md) minus trade, [repricing](V3_DEAL.md) minus trade, budget minus trade and economy minus both deal and budget on identical boards. The latter two candidates apply [the reserve](V3_PLAN.md) only at the end of the turn, so a refusal or protected finish remains intact. These are dependent exploratory comparisons. Require replicated gains before considering selection. The [direct contrast](../evaluations/v3_contrast.py) validated on completed panel1. Trade vs Market gained 15 and lost eight (p=.210). This does not yet identify a winner.

At aaaea41 a new arena measures the union of fallback causes within a call, saves search widths and stamps each trace including turn numbers. It quarantines drift even after an interrupted run. Legacy panels retain their original calculation. These additions address [independent review](V3_GATE_REVIEW.md).

## 20:33 UTC · replication failed, new hypothesis

The independent trade screen at 32f0c35 produced 105/256 versus 107/256 for V2.2, +9/−11 (−0.78 pp [−4.30,+2.34], p=.824). Changed 121 boards. No rival-first differences, missing searches, deadline overruns or reported fallbacks. P99 83.44 vs 84.82 ms. The Normal field declined 6.25 pp. Leave the challenger experimental. [Public replacement audit](V3_RANKED_SUPPLY.md) found 23 of 101 substitute bundles after refusal. The [public value estimate](V3_PHASE_EVAL.md) overstates the favorite at first crossings of six and seven. A correction trained on the 128 control boards will face the 256 fresh controls.

Panel3 at df20d4b launched 20:32 UTC with three workers. While it runs, test a learned opening model. Fit conditional choice probabilities on the earlier public competition group and measure legal candidate log loss and top-pick accuracy on the later public group. Score first and second picks separately. Fit one ridge-regularized conditional logit per pick using public terrain, startup and complementary resource features only. Predefine fixed 16 L2 penalty, no outcome fitting. Use paired projected rival drafts to compare availability of remaining sites before any policy switch. Keep this separate from v3draft's return timing adjustments.

## 20:43 UTC · evidence after three hours

20/20 replication discordances reproduced under 32f0c35, no mismatch. The [replication analysis](V3_TRADE_REPLICATION.md) found a descriptive +5/−2 among initial off-turn acceptances and worse results on the other actions. Freeze the [incoming-only check](V3_ACCEPT.md) independently. No tuning on premium resource identity.

Action8 completed all 520 pairs, 185 control wins and 186 interventions (+33/−32). The accept-only subset gained one net win, counters lost four and confirmations gained four. Forward conditional training (c436016, `python -m evaluations.v3_conditional .local/v3/panel1/v3trade .local/v3/action8 .local/v3/conditional1`) switched once across 45 affected boards among 96 held forward, 119/360 vs 119. Ordered8 started at c436016 with three workers, same v3_branch command with output ordered8 and `--base 130300000`. Treat that separately as the corrected diagnostic.

[Forecast transfer](V3_RECALIBRATE.md) failed on untouched control layouts. V3 center loss 1.0348, corrected 1.0443, scaled V22 1.0569. [Rival choice learning](V3_PICK.md) improved prediction of individual picks on the later public archives, yet [return utility](V3_SURVIVAL.md) was overly optimistic. A color and node audit prompted assignment of noise by physical site. Test actual strength before relying on better probability estimates.

## 21:17 UTC · second-generation challenges

All 334 tests matching test_v3*.py passed in the patched environment. Import and method guards in 2f7df83 allow discovery without OpenHex (195 entries including 33 skips with patched Catanatron). The unpatched upstream longest-road behavior still invalidates six tactical checks. Always use the documented patch. [Setup audit](V3_REPRODUCE_REVIEW.md) lists archive requirements.

The [response audit](V3_ORDER.md) found 1,378/5,970 incomplete replies in our public series. Moving a later responder first on 27 selected archived prompt pairs changed zero immediate choices. Native local results assume complete sequential responses. The [scheduler review](V3_ORDER_REVIEW.md) describes the resulting uncertainty. [Historical intervention ablations](V3_ABLATE.md) yielded 185–186/520 wins across all four rules, no separation. Recheck on ordered8 with `python -m evaluations.v3_ablate --ordered`.

Next prespecified panel4 uses 192 fresh boards starting at 131008000. Four arms total with shared control. Test competing ideas from rival forecasting (v3snake), targeted refusal (v3accept), and alternative procurement (v3price). Compare each against the incumbent and measure changed actions, material follow-through and paid purchases. The premise is that predicting a blocked second site, preventing a rival purchase or paying less export tax each have value only if wins follow. Analyze in all four opponent fields with 12 assignments per seat and field. No changes to the primary grid.

## 21:31 UTC · ordered intervention replication and transfer protocol

Ordered8 on c436016 completed at 21:30, 199 versus 228 wins on 520 paired futures (+57/−28, +5.58 pp [2.31,9.04]). Accept vetoes gained 20, confirmations three and counters six. This is a large swing from +1 on the same 65 roots with other random streams. No independent boards yet. Never treat these 520 as independent board samples. At a8af631 panel4 launched at 21:30 with three workers using the prespecified grid.

Prespecify fresh8 on the 121 first trade differences of trade256. Use 130400000 as the future base, eight worlds per root. Primary conditional comparison applies the final ordered8 fit at threshold .025 unchanged on fresh8. Compare the unconditional veto, incumbent and incoming-only policies. Run a secondary adaptive estimate starting with the previous 65 examples, then add prior completed 32-board blocks of trade256 only, excluding the current block and all future labels. Keep all outcomes from one board together. Report both the mean among exposed boards and the 256-board expected change including zero on all unexposed. Actual trade256 results have been inspected and informed the choice of the response-only comparator, so this cannot substitute for a clean game challenge. No additional private data.

The optional standalone replay command is `sh evaluations/v3_frozen.sh v3_branch "$PWD/.local/v3/trade256" "$PWD/.local/v3/fresh8" --base 130400000 --worlds 8 --workers 2`. The dry run found all 121 eligible roots. [Public replay provenance](V3_CORPUS.md) now pins 273 game IDs with checksums. [Late development buys](V3_DRAW.md) and [supplier coverage](V3_SURPLUS.md) are isolated challengers.

## 21:48 UTC · development purchase experiment

Panel2 at fd50d73 completed 1,024 games on 128 boards. [Independent check](V3_PANEL2_REVIEW.md) passed all seven ledgers. All six discordant comparisons of v3expand (+3/−0), v3patient (+2/−0) and v3expand2 (+1/−0) replayed exactly. There are just four distinct changed win seeds. The conditional board selector won 37/96, matching control and one behind the prior-best policy. [Retry analysis](V3_RETRY_REPLICATION.md) found no replicated gain despite faster first transactions.

Ordered8 forward learner changed 32/45 affected prompts, 129 wins vs 113 in 360 future pairs, +4.44 pp [1.39,8.06]. Full veto won 142. On all 520 pairs, Access 227, incoming 219, Trade 228, incumbent 199. The fitted probabilities after the last block now all exceed .025, so the final snapshot is effectively the broad veto in this domain. [Audit](V3_ORDERED_REVIEW.md) attributes most variation to different random worlds. At 21:41 fresh8 launched on 0660f2c. Once complete run `python -m evaluations.v3_conditional .local/v3/trade256 .local/v3/fresh8 .local/v3/conditional3` then `python -m evaluations.v3_transfer .local/v3/conditional2 .local/v3/conditional3 .local/v3/transfer`.

Next screen panel5 on 131009000–131009127 with seven challengers plus V2.2. Replicate v3expand and v3expand2, test the broader self-funded v3territory, nine-point v3draw, v3surplus, and the combined v3sequence (first two draw windows and the final point) and v3supply (sequence plus surplus). Shared control. Do not claim component effects from the combined win total. Test sequence minus each of its separate parts and supply minus sequence on paired boards. The first historical follow-up to the [draw audit](V3_DRAW.md) found just 3/256 alternative imports at nine points. These are sparse effects.

## 22:05 UTC · shift to competing plans

Panel3 df20d4b finished with no positive net arm. Trade and access each −3, market and deal −1, plan −5, budget −3, economy tied. [Distribution shift audit](V3_SHIFT.md) showed that all four local fields underestimated development pressure among public leaders. Following Alex's question about stalled gains, prioritize planning and transfer ahead of more trade parameters. Defer the planned panel5 until there is an actionable hypothesis. Keep 131009000–131009127 unused. No change to the original confirmation gate.

Calibrate the [pressure lineup](V3_PRESSURE.md) in a separate 96-pair panel starting 131010000, baseline V2.2 and v3sequence (early saving and nine-point finish). No tuning to its winners. Measure public development and trade frequency against the earlier benchmark. This is a stress test only. Use independent plan experiments on historical filtered prefixes, forcing either buying a card or saving for growth, then letting all four players replan. [Independent review](V3_PLAN_REVIEW.md) informed the design.

## 22:09 UTC · plan selection protocol

The [economic interaction review](V3_PANEL3_REVIEW.md) found the repricing effects shared almost all changed results with and without the end-of-turn reserve. No deployment. Pressure96 started 22:05 at c20e4ee with two workers on 131010000–131010095. Dealer deliberately uses a zero budget, so separate its expected short path from hero deadline coverage. The primary four fields are unchanged.

A four-board throughput pilot, plansmoke (base 130550000), located three filtered positions. Exclude the pilot outcomes. Collect the first [eligible prompt](V3_PLAN_FORKS.md) on each of the 128 panel1 control boards. Only the incumbent's action and history through the decision are used. Require the full V2.2 decision to reproduce. Arm 0 buys and arm 1 ends the turn. Pair eight new futures each with the same dice, development and theft streams. Assign the original lineup to indices 0, 1, 4, 5 and the pressure lineup to 2, 3, 6, 7. This swaps opponent strategies from the decision onward and tests robustness. Label by final hero wins. No hidden simulator identity enters the fit.

Use a fixed ridge penalty of 16. Features are a constant, centered incumbent decision, phase, relative score, hand size, production, army gap, unseen point share, deck size, changes in building reach and best quality, and forced discard risk. No identities or resource-specific exceptions. Train on the first 32-board block, test on the following 32 then update, through board 128. Use one mean per board. Keep the incumbent inside ±.025. Compare always saving, always buying, saving when incremental quality exceeds 1.8, and V2.2. Include ties and unexposed boards. Keep the final snapshot frozen for fresh matched full games. Even a pass followed by a winning continuation cannot establish a reliable policy effect until challenged. Separate random bases by archive. Panel1 130500000, trade256 130600000, panel2 130700000. Keep later archives available for independent decisions if budget permits.

## 22:43 UTC · pressure calibration and plan labels

[Pressure96](V3_PRESSURE_RESULTS.md) tied 32–32 with one win gained and one lost. Its rivals more closely reproduced leader development use but traded too little. The one 1,261 ms hero call was V2.2. Neither hero used the fallback. One dealer used the deliberately disabled budget. Of 18 altered opening plans only five accelerated growth and seven delayed it. The late win followed a bank conversion and a successful VP draw.

Started plans128 at a67324a at 22:40 UTC with five workers. Run `sh evaluations/v3_frozen.sh v3_teacher "$PWD/.local/v3/panel1/v3trade" "$PWD/.local/v3/plans128" --workers 5` then `python -m evaluations.v3_strategy .local/v3/plans128 .local/v3/strategy128`. 122/128 boards eligible. Quarantine plansmoke because source drift was detected. [Points comparator](V3_POINTS.md) froze 13 changes before scoring. In 20 archived public games 19 first and 26 later prompts qualified. The first usually occurred at two points. Separately challenge restricting changes to the first purchase opportunity and reapplying on later turns. Use only reconciled public histories and own events. No effect on offline or ranked policies.

## 22:49 UTC · fourth full-game panel

Panel4 (a8af631) 192 common boards, 768 complete games. Independent audit regenerated every board and matched schedules, controls, raw action digests, reports and all first differences. Four rival over-budget calls, none affecting a changed winner. No monitored hero breaches. Snake changed 42 first placements and scored 67 against 68 (+10/−11). Accept declined 51 deals (+6/−4). On those turns the bidder bought something 20 times versus 33, but replacement fills rose from eight to 16 and the bidder won 15 versus 13. Blocking a purchase does not guarantee a better outcome. Price redirected 27 bank actions to cheaper offers, 13 filled directly and same-turn purchases held at 26 in each arm (+5/−3). Both finished at 70/192 and both paired p values exceeded .72. The two policies share one gained and one lost board. No promotion. Compact ledgers now cover 5,056 full games across 1,184 boards, including the separate pressure calibration.

## 23:24 UTC · isolate early city timing

Replayed every changed win in panel4 (10 accept, eight price, 21 snake) and both in pressure96 without discrepancies. A [different supplier counter](V3_SWAP.md) changed only one prior decision in a 32-board sample. Park it. The [city plan](V3_CITY.md) reached 68/384 controls and the matched pass-only action reached 63. Target the opening city gap. On 131011000–131011191 compare V2.2, v3hold and v3city, with shared control and 192 balanced boards. Primary comparison v3city vs control. Measure v3city vs hold to isolate follow-up behavior, count mismatches after organic passes separately. Secondary comparisons include production and city timing by own turn six. This is an exploratory panel. Run `sh evaluations/v3_frozen.sh v3_panel "$PWD/.local/v3/city192" 131011000 192 v3hold v3city --workers 2`. Do not inspect wins until all arms complete. Out-of-time plan evaluations now count in fallback telemetry. 122 first plan prompts reconstructed at 450ae84 with 118 retained by the conservative first-only rule.

## 2026-12-27 00:03 UTC · production and supply

Alex suggested looking at production versus trade. [Production](V3_PRODUCTION.md) and [funding](V3_FUNDING.md) were reproduced independently. By round six above-mean local production predicted 104/189 wins vs 52/195. The six ranked wins split 3/10 in each group. Early leaders had almost identical starting yields to V2.2. Cities account for most of their turn-six advantage. Removing active and off-turn trades in a fixed-flow analysis left 38/82 early builds short for leaders and 10/19 for V2.2. Luck affects realized production. Avoid a universal growth mandate.

City192 started at 864e48a. [Production-aware robber](V3_PRESSURE_BLOCK.md) redirected just one of 492 placements and stays parked. [Supplier](V3_SUPPLIER.md) intercepted 18 of 147 acceptances, with just two overlapping v3accept. On 131012000–131012191 compare supplier, city, and both together against a fresh common control. Primary comparison supplier vs V2.2. Report the interaction and both components. On 131013000–131013191 compare guarded and recurring learned purchases and the fixed v3points rule against shared V2.2, primary guarded vs V2.2. These are screens and cannot promote a candidate. The transfer and training panels remain separate.

## 00:14 UTC · diagnostics before the decision

Supplier192 started at b87316a. City and supplier share a baseline call. A deferral by City permits a later Supplier veto. A City timeout cannot be treated as covering the cost of the subsequent Supplier call. The supplier credit is floored at zero for lost production and may value a newly funded development card even when an available upgrade was lost. Inspect such trades before any promotion. Each panel must pass the completed-ledger check before `python -m evaluations.v3_production --panel .local/v3/city192` or its equivalent.

Exploratory input comparison by fair dice enumeration. On the 72 leading public seats, 20 ranked Auction seats and 512 local Auction controls, the opening settles generated 3.64, 3.90 and 3.85 ore pips and 4.94, 6.90 and 4.88 wheat pips. Including second-placement grants, isolated chances of affording an upgrade after eight rolls were 5.59%, 9.45% and 7.86%. Sum joint roll probabilities from the original buildings, cap ore at three and wheat at two. No subsequent trading, purchases, robber or discard. Little reason to draft more wheat on these samples.

## 00:15 UTC · trade transfer failed

Fresh8 finished all 121 eligible first differences from 256 control boards, 968 paired futures. Incumbent 328 wins. The frozen snapshot vetoed every opportunity, matching always-veto at 315 wins (+51/−64), conditional −1.34 pp [−3.51,+0.83]. Incoming-only vetoed 53 positions and scored 325 (+21/−24), −0.31 pp [−1.65,+0.93]. Updating vetoed 52, scored 313 (+14/−29), −1.55 pp [−3.10,−0.10]. On all boards including zero changes, differences were −0.63, −0.15 and −0.73 pp respectively. Resample by board. Reject the learned trade intervention. Ordered8's positive result did not carry over. The first decision subset was selected by the original rule and does not represent all trades.

## 00:49 UTC · 976 strategic comparisons

All 122 prompts completed eight paired futures and passed ledger checks. Buying on all 122 positions won 361 vs 345 for saving (+153/−169 from switching to a pass). On 91 eligible later prompts out of 96 boards the incumbent won 257 of 728 futures. The guarded and unguarded forward learners each changed two decisions and won 256, heuristic 256, always buying 257 and always saving 243. The frozen model changed just one of its 122 training actions. Do not expect a large effect. Fixed points on all prompts changed 13 choices and won 368 vs 364 (+24/−20), conditional +0.41 pp [−0.72,+1.54]. Freeze all three for the registered full-game comparison. Run `sh evaluations/v3_frozen.sh v3_panel "$PWD/.local/v3/strategy192" 131013000 192 v3strategy v3repeat v3points --workers 4`. The repeated policy applies the same model beyond its training distribution. No reference to future labels in gameplay.

## 01:07 UTC · first city result and reliability

City192 completed 576 games. V2.2 won 73, one-pass 69 (+3/−7) and city plan 70 (+4/−7). By turn six the city plan produced four more upgrades but five fewer settlements, net +15 pips over all boards (+0.078 per game). The city plan differed from holding 11 times after a forced pass and once after an organic pass. More upgrades did not give a meaningful production edge.

Independent training review identified three slow pressure continuations. On boards 131003039 world 7 and 131003051 world 2 the saving hero had partial searches at 1,328 and 1,312 ms. At 131003089 world 6 a rival peaked at 1,455 ms. All were losses in both arms. None determined any measured learner or points switch. No under-two events. First eligible decisions on 91 of 96 later boards are the forward evaluation. Six of the 122 positions had eight distinct hidden assignments. Forty-one had only one. Every pair still used separate future streams across repetitions. Across 16 half-splits balancing timing order and native/pressure composition, selecting each position's best action in four worlds appeared to gain 10.09 pp. On its complementary four it gained 0.20 pp [−1.73,+2.43], board resampling seed 812. Avoid memorizing individual decisions.

The next production test targets buying a second or third card without adding a settlement or city, observed before growth in six of seven stalled ranked openings and three of 13 that grew by round six. Those groups are selected on future performance. The simulated policies cannot use that observation at decision time. Reserve 131014000–131014191 to compare this pivot against its simpler hold, race for expansion, and the earlier first-buy expansion rule. Independently replicate the two positive panel4 price rules, their combination and their interaction with the early expansion rule on 131015000–131015191. Use 132000000–132000255 for only one candidate with at least two positive exploratory full-game panels or a positive combination with individually replicated gains. Keep one unseen confirmation. Prespecified primary and guardrails remain unchanged.

## 01:15 UTC · city audit and intervention reach

All 10 hold and 11 city discordant pairs replayed. Opening 131011064 improved production from 31 to 52 and won with city. On 131011029 the first expansion slipped from turn five to ten and the production lead relative to the largest rival fell from +3 to −15, losing. On 131011033 production fell from 40 to 29, but city won with Longest Road. Of 12 disagreements between hold and city, 11 followed forced passes, one followed a natural pass. All three win flips were trade vetoes without any difference in our round-six production. At 131011058, vetoing a counter selling wheat for brick and sheep delayed a settlement from turn three to five despite a city on turn two in both games. One city expiration on 131011082, no win change.

Terms192 started at 9856b66, 131015000, 192 boards, v3price v3accept v3terms v3convert with two workers. [Road race](V3_RACE.md) changed just one of 384 positions. Keep archived diagnostics and omit that arm from 131014000 before launch. Retain the [second-draw policies](V3_PIVOT.md) and earlier expansion on the same boards despite limited expected reach. Use v3second vs control as primary. No release eligibility from these screens.

## 02:16 UTC · strategic challenge

Strategy192 at d59edba completed 768 games. V2.2 won 82, guarded 81 (+1/−2), repeated 80 (+2/−4), fixed points 77 (+8/−13). All 30 discordant comparisons reproduced. All three guarded changes led to next-turn settlements, with +8, +9 and +7 pips by six, yet two lost. Board 131013148 lost Army. Points boosted next-turn production builds from 13 to 24 on 47 changed boards but added only four raw pips across all games by six. It changed 19 first eligible and 28 later prompts. All three challengers had one planning expiry. Soft 1.25 s exceedances were 12, nine, five and one respectively, including a 1.372 s decision in the fixed rule's gain on 131013097. Removing that game would worsen the result. Repeat had an under-two search on 131013100. No promotion.

Pivot192 launched at f635f7c on 131014000 with 192 boards, v3second v3pivot v3expand and three workers. Supplier192 completed 768 games. V2.2 won 83, supplier 77 (+7/−13), city 79 (+1/−5), combined 74 (+8/−17). By six, supplier lost 30 pips, city gained 55 and the combination gained 25. City increased upgrades by seven but lost four wins. Two independent panels disfavor the city intervention. Six direct contrast tests passed after incorporating plan expirations into the fallback count.

## 02:30 UTC · denial transfer and adaptation

All 51 discordances reproduced in supplier192. First 63 supplier changes reduced the active buyer's later same-turn production builds from 54 to 21. Other sellers filling the original order rose from 10 to 23. End wins went 30→24 for Auction, 14→13 for the targeted buyer, 19→26 for the other two seats. Of the 13 lost wins, ten were won by another seat. Fallback and budget exceptions clustered at unchanged boards 131012103–105. Withholding a favorable deal can benefit the rest of the table. The sign of production change itself was an unreliable objective in the 1,632 boards with recoverable build histories. Among 161 comparisons increasing the hero's round-six pips, gains and losses tied 28–28. Lower pips gave 21 gains and 39 losses in 135 comparisons. Changes in opponents, timings, cards and selection on outcomes preclude any causal attribution.

Replicate the highest-coverage early positive signals on 131016000–131016191 before selection. Use v3adapt vs V2.2 as primary and v3adaptpop as a within-board diagnostic for the impact of learning. Retest v3growth against the shared control, given its distinct emphasis on buying a development card when building sites are scarce rather than passing to fund a project. This prevents choosing one direction for development spending solely from aggregate production. Neither preliminary adaptation comparison established an effect.

## 03:06 UTC · selection lock

Pivot192 completed 768 games. V2.2 62 wins, second 60 (+0/−2), pivot 65 (+3/−0 on six changed boards) and expand 64 (+3/−1 on 13 changed boards). Expand is the first candidate with two positive exploratory panels against the same incumbent, +3/−0 and +3/−1, across 320 boards. Combined unadjusted paired p=.125. Choose this first qualifying production rule before examining terms192 or adapt192. Their results will remain exploratory. No retuning or switching the selected policy if another arm looks better.

Add expiry counting for incomplete 40 ms first-purchase evaluations without changing the decision function. Run `sh evaluations/v3_frozen.sh v3_arena "$PWD/.local/v3/select256" v3expand 132000000 256 --cached --workers 3` at the frozen selection commit. To merit confirmation require positive net selection wins, gains in two fields, no field or seat beyond the registered regression limits, safety and latency gates, all changed wins replayed, independent review. Selection does not require significance. If it fails, preserve the untouched final boards. Power will be limited because relatively few choices change. No unplanned extension based on the sign of a partial result.

## 03:12 UTC · replay warning

Selection started at b20affa. Pivot192 verifier reproduced all v3second and v3pivot discordances. Two of four v3expand pairs mismatched in the first parallel replay, 131014023 (loss) and 131014063 (gain). Keep the original warning. A separate single-worker diagnostic at f635f7c, logging computation durations, reproduced both action digests for both players on each board. First holds took 32.07 and 21.03 ms against a 40 ms ceiling. The original verification did not store the first divergence or elapsed forecasts, so deadline dependence is plausible but unproven. The selected version counts expirations. Require a clean independent selection and confirmation replay, with an extra matched serial and parallel stability check on these two historical boards before any promotion.

In the 21 first changes on panel2 and pivot192, all replaced a first draw with a pass. Eighteen appeared on own turn one and all seven changed wins came from that group. Next-turn growth rose from four to 17. Board 131014023 gained 11 pips and lost. Board 131005051 lost five pips and won. The separate second-draw pivot gains were driven by a bid, site choice and a bank payment. None of its three actual delayed draws changed a win.

## 03:50 UTC · negotiation signal, separate replication

Terms192 at 9856b66 finished 960 games. V2.2 84 wins, Price 80 (+1/−5), Accept 82 (+3/−5), Terms 78 (+4/−10), Convert 76 (+7/−15). Price saved bank fees on first changes, 99 to 54 with immediate purchases unchanged at 34. Accept cut growth 10 to eight without affecting the targeted buyer’s win count. Across panel4 and terms192 the isolated arms are −2 and 0 respectively. Neither earned selection.

Adapt192 at 45e603a completed 768 games. V2.2 68, adaptive 74 (+22/−16), fixed population 81 (+24/−11), growth 66 (+6/−8). Population was secondary. Its +6.77 pp [1.04,12.50], unadjusted p=.041, across all fields and seats is encouraging but selected among many comparisons. Adaptive lost seven net vs population on this grid. Keep selection locked. Replicate the same population offer ordering without retuning against V2.2 in a new exploratory trial on 131017000–131017511, 512 boards. This neither replaces the selected candidate nor consumes reserved boards. Require positive interval, two-sided exact p<.05, field and seat guards, full replay, timing and independent review to recommend it for a future confirmation. Command `sh evaluations/v3_frozen.sh v3_arena "$PWD/.local/v3/population512" v3adaptpop 131017000 512 --cached --workers 4`.

## 03:59 UTC · do not promote

Select256 at b20affa finished V2.2 109 vs Expand 108 (+4/−5), −0.39 pp [−2.73,+1.95], exact p=1. Mixed −3.125 pp, Normal +1.5625 pp, other groups flat. Missed the net, group count and worst field requirements. No hero fallback or expiry. Leave all 1,024 final boards unused. Never swap in another post-selection candidate. All 50 terms192 discordant comparisons replayed. The separate population512 job began at 00b3b75 at 03:58. Population pricing in the two earlier panels used 879 fewer offers without reducing aggregate deals but gave up 98 net cards. At adapt192's first changes, direct fills rose from two to 47 and subsequent counters fell from 31 to 15. Same-turn deals remained 138. A later difference in play may be more important than the opening bid alone.

## 04:05 UTC · independent review

Replay matched every selection flip. All 21 first changes replaced a first development purchase with a pass. On 11 boards Auction had already bought a road that turn. Ten next paid purchases were development cards, six settlements and five cities. More builds did not bring more cards over the next 16 rolls. In contrast to the earlier screens, production gained 40 pips by six across the 21 changed boards but income fell from 201 to 194 cards and final Army holdings fell from nine to five. No post hoc exclusion of games. Leave the release unchanged.

Reproduction detail for ordered transfer. Run `python -m evaluations.v3_conditional .local/v3/panel1/v3trade .local/v3/ordered8 .local/v3/conditional2` before the fresh8 and transfer commands. The transfer audit checks the original runtime digests of ordered8 (c436016) and fresh8 (0660f2c). The 200 original stress traces and later raw panels are local prerequisites for these particular replays. The summary reader has no such dependency.

## 04:10 UTC · transfer stress test

All 87 adaptation-panel discordances reproduced. Across learning128 and adapt192, personalized orders won 130 vs 135 for the [population prior](V3_PERSONALIZATION.md). In adapt192 alone the population rule met the numerical thresholds but was a secondary screening result. Do not infer a stronger ranked policy. Before examining population512 add a separate 192-pair descriptive pressure test, balanced rival orders and seats, on 131018000–131018191. Its artificial Dealer uses zero budget by design. Never combine its outcome with the primary fields. Run `sh evaluations/v3_frozen.sh v3_arena "$PWD/.local/v3/popstress192" v3adaptpop 131018000 192 --cached --fields pressure --workers 3`.

Selection's 21 first differences shared the same 16 subsequent rolls in both arms. Gross claims rose 212→217 but robber blocks rose 11→23. Eight of twelve extra blocked cards came from starting homes. No bank shortages. On 132000094 blocking the ore 8 hit two starting homes on three rolls. That game accounts for −10 of the aggregate −7 cards. The independent full regression ran 1,560 Python tests and 107 offline UI tests across 20 files, all passed.

## 05:07 UTC · closing pressure study and leaderboard check

At the 04:56:12 UTC [public snapshot](https://openhex.io/api/leaderboard/4p), AuctionV22 ranked #30 at 1575.60 on the same 20 games. [Baa Humbug 7](V3_FINAL_LEADER.md) led at 1865.16 with 19 wins in 29. We entered no public game. In ten recent completed games the new leader had a city by six in five of six wins and none of four losses. Two outlier wins contributed 30 of 35 net cards received through domestic trades in the first six rounds, 29 of those from the same two opponents. Approach opportunity by price willingness and project fit. This sample cannot rank the alternatives.

Popstress192 bbefa23 ended 48 vs 54 (+6/−12, −3.13 pp [−7.29,+1.04], p=.238). All 18 discordances reproduced. No hero timing flags. Dealer generated all 50,041 early calls by construction. Offers fell 27,373→26,773 and closed trades rose 2,096→2,138, but domestic net fell −73→−98. No support for transferring the positive standard-field screen to this stress field. Do not pool the two lineups.

## 05:19 UTC · independent offer pricing replication

Population512 finished all 1,024 games. V2.2 won 201 vs 188, +44/−57, −2.54 pp [−6.25,+1.37], exact p=.232. All four fields declined. First-seat regression −7.03 pp. No hero budget or fallback issues. All 512 differences began at a hero quote. The first bid filled directly 9→102, but deals later in the same turn including the initial one were 415→411. After the first differing quote, a production build occurred before turn end on 53 boards in both arms. On 131017015 the premium bid earned brick and sheep for wheat. The challenger got brick alone, delaying a settlement from turn eight to twelve. The replicated speed of acceptance did not yield more wins. Across 832 standard boards from three studies, pooled +83/−81 is descriptive only. No promotion. The final summary reader reproduced 18 studies, 50 comparisons, 3,296 unique assigned seeds, and 11,584 games with shared controls counted once.

## 05:39 UTC · closeout checks

All 101 pricing replication flips replayed exactly, along with 18 in the pressure comparison. An independent reviewer matched all 444 overall, seat and lineup paired tests, and all 50 intervals. At b177905, one worker ran the 32-board example at 131090000 and the six-position late-loop smoke with eight futures. Both resumed with all 94 saved JSON files byte-identical. An independent full run without the cache matched all 64 action digests, turn stamps, board IDs and winners. These tests were strictly for reproducibility, excluded from policy selection, training and headline totals. The dry run on the full late panel reported 85 decisions and 1,360 continuations. No further game jobs running. Battery 94%, no thermal warnings. At the 05:26:08 UTC public computation AuctionV22 stood #30 at 1573.66 with six wins from 20 games, leader Baa Humbug 7 at 1862.51. Baseline c26979f remains the rollback policy. No production files changed.
