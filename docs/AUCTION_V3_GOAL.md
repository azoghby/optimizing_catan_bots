# Auction V3 · Learn which decisions win four-player games

## Mission

Build a repeatable learning loop that makes Auction stronger against diverse OpenHex opponents. The long-term goal is first place on the four-player leaderboard. For this run, optimize the probability that our seat wins. Determine whether a successor beats frozen Auction V2.2 on genuinely unseen boards. An honest negative result is useful. Do not promote a weaker player to meet a version target.

Work autonomously for 12–18 productive hours. Use available local compute and parallel specialist agents throughout. Reassign agents as experiments finish. Give each a measurable question, distinct file ownership and a validation task. Keep an independent reviewer out of candidate tuning. Respect battery, memory and thermal limits. Do not purchase compute. Track actual productive time and checkpoint before the window closes.

This run is local research. Read public OpenHex data, but do not register a profile, enter a public game, change account settings or deploy a new ranked player. Preserve AuctionV22, CatanOfflineExpert and the offline game. Keep all credentials and private runtime files out of logs and Git. Do not change offline Normal or Expert. No external posting.

## Start from evidence

1. Inspect Git status, current branches, available resources and running jobs. Preserve unrelated work. Read docs/OPENHEX_GOAL.md, docs/OPENHEX.md, docs/AUCTION_V22.md, docs/AUCTION_V22_RANKED.md, docs/AUCTION_DEAL_LOOP.md and docs/R_COMBINED_AUDIT.md in full. Use this file for the scope of this run. Follow the patched engine setup in OPENHEX.md and stop before the public commands.
2. Pin the exact revision, dependencies, model files, seeds and runtime of evaluations.goal_auctionv22.Candidate. Verify the release alias resolves to the validated Rwealth policy. Reproduce the old deal experiments with the commands below. Audit available traces and public replays before assuming they exist. If local caches are missing, use checked-in data, public completed replays and newly generated self-play. Record any gaps.
3. Read the current public leaderboard and study strong opponents' wins and losses, including theoryv2, Nimbus variants, daddy-o and other current leaders. Record public sources, sample dates and lineup diversity. Investigate relevant research on imperfect-information search, opponent modeling, self-play and evaluating action alternatives. Translate findings into testable hypotheses.
4. Write docs/AUCTION_V3_PROGRESS.md before launching long runs. Record the primary metric, decision rules, disjoint training, screening and final seed ranges, sample budgets and stopping criteria. Reserve final boards before tuning. Preserve exact resume commands and completed job counts throughout.

```sh
python -m evaluations.r_dealloop evaluations/deal_data/general.jsonl
python -m evaluations.r_dealloop evaluations/deal_data/late.jsonl
python -m unittest tests.test_r_dealloop tests.test_r_actionlearn
```

AuctionV22 debuted at #23 with 6 wins in 20 games against 16 opposing trios. Three losses ended at nine points. Its 253 trades netted 83 cards, but the fixed-flow audit found 106 purchase dependencies on each side. Only 63 of 2,196 one-for-two offers closed directly. Treat those as diagnostic leads. The original learning run lost five net wins on general decisions. The late-game model gained four, barely beating always canceling, and lost ground in the last batch. Those panels overlap. Do not count them as independent validation.

## Build the next learning loop

### 1. Estimate win probabilities for every seat

Build a calibrated position evaluator returning four nonnegative probabilities summing to one. For each candidate action estimate how the distribution changes, with uncertainty. Optimize our own win probability. Avoid double-counting an opponent's gain through a second penalty when it is already reflected in our chance of winning.

Begin with an interpretable baseline. Compare stronger architectures only if justified on held-out games. Measure log loss, Brier score, calibration by phase and seat, and actual playing strength separately. Test seat permutations, terminal wins, missing history and time-budget fallback. Compare against existing position evaluators. Better prediction alone does not justify a policy change.

Use only information the acting seat could know at that instant. Infer distributions over opposing hands, development cards, hidden points and intentions from public events. Account for fresh versus playable cards, uncertainty after steals, spending, negotiations and time since purchase. Never provide a model with hidden ground truth, simulator identities, future draws, seed IDs, future actions or final outcomes as inputs. Test invariance by changing hidden assignments while keeping the acting view fixed.

### 2. Learn from paired alternatives

Extend the existing replay and simulation tools. Record the observation, legal candidates, incumbent choice, alternatives, decision time, public opponent context, feature version and provenance. Restore compatible hidden states, verify that filtering reproduces the original observation, and branch using matched dice, theft and deck streams. Let every bot respond naturally after the first intervention. Keep ties and failed or censored trials visible.

Generate repeated futures where decisions are uncertain. Use at least eight paired futures for priority positions where practical. Mix representative decisions with deliberately difficult cases. Keep these samples separate and report coverage. Group all positions, variants and futures from one game or board in the same split. Use complete future information only for labels and post-game analysis. Never infer a causal mistake solely from a loss.

Fit on preceding batches, freeze a snapshot, evaluate on a new batch, then incorporate the new examples. Run multiple generations. Save immutable model snapshots, feature schemas, training digests, policy revisions and reproducible job manifests. Support interruption, resumption, deduplication, a dry run and a small deterministic smoke test. Build one documented local command that performs collection, fitting, challenge and reporting. Never auto-deploy to a public account.

### 3. Focus the first experiments

- **Trading and intentions.** Start with ranked games 3, 6 and 8 in docs/AUCTION_V22_RANKED.md. Estimate each side's next affordable purchases, reachable intersections, resource substitutes, ports, award swings and likely finish. Compare confirming, declining, countering, waiting, buying immediately and using the bank. Preserve live counters correctly. Measure repeated impossible offers, wasted time and profitable trades lost to overcaution. Retain flexibility when a risky trade is our best route to ten.
- **Openings and expansion.** Simulate both settlements, road directions, likely rival picks, number diversity, scarce inputs, ports and races to the third settlement. Study concentrated openings such as game 3 and heavy bank spending in game 9. Include roads that open settlements on the same turn. Use the 4710156 case in the research/auction-linked-build branch as a regression fixture only.
- **Multi-turn strategy.** Compare cities, development cards, expansion, roads and hybrid paths. Replan after blocks, cuts, steals and rival builds. Detect paths that run out of available points. Search for hidden and multi-point finishes, including from six visible points. Preserve proven win sequences. Analyze games 13, 18 and 20 and the fast loss to theoryv2 in game 17.
- **Robber and development cards.** Value likely purchases denied after theft, alternate sources, future production and immediate threats. Test Knight timing, Monopoly, Plenty, Road Building and award races. Model what a rival needs next, including cases where taking ore makes wheat the best block.
- **Opponent adaptation.** Learn opponent tendencies from prior public behavior with uncertainty and fallback to population estimates. Use only earlier games or earlier events. Test anonymous play, unfamiliar opponents and changing styles. Compare against a version without adaptation. Avoid hard-coded rules based on bot names.
- **Architecture and runtime.** Profile the dominant costs. Explore selective deeper search, information-set sampling and learned leaf values where useful. Investigate stale trade responses and timing separately from strategic quality. Preserve legal moves, deadline margins and safe fallback.

Challenge these priorities if the data identifies a larger source of lost wins. Measure how often a proposed fix actually changes a choice.

## Challenge each candidate

- Compare each component alone and in combination against frozen V2.2 and the strongest validated challenger. Include simple alternatives such as always canceling in the relevant decision subset. Rotate all four seats, vary opponent families and include strong, trade-resistant, low-trade and unfamiliar opponents. Match boards and random streams. Distinguish full games from branched futures.
- Aim for thousands of full games and tens of thousands of simulated continuations where throughput allows. Benchmark throughput first. Spend compute on resolving meaningful uncertainty. Run successive independent screens and one untouched confirmation for the selected candidate. Do not reuse failed confirmation boards to validate a revised model.
- Use paired full-game win-rate difference as the primary outcome. Report absolute wins, gained and lost pairs, 95% board-clustered intervals, exact paired tests where appropriate, selection effects and results by field and seat. Report decision latency p50, p95, p99 and maximum, incomplete searches, illegal moves, timeouts and fallback rates. Verify decisive flips by replay and investigate regressions. Never treat repeated futures from one decision as independent boards.
- Require a positive lower bound on the primary 95% interval on fresh confirmation boards, credible performance across opponent families, no material safety or latency regression, and independent review before promotion. Predefine material regression thresholds. Keep experimental branches isolated when results are inconclusive. Preserve the incumbent and a rollback path.
- Continue after the first gain. Revisit failure cases, challenge the winner and document unsuccessful attempts. Run the full applicable regression suites and confirm no changes to offline behavior.

## Deliverables

Commit meaningful checkpoints. Merge and push validated code, tests, compact reproducible results and documentation to GitHub. Keep failed candidates isolated. Do not commit raw caches, secrets or unrelated files.

Write docs/AUCTION_V3.md and maintain docs/AUCTION_V3_PROGRESS.md. Include a one-command restart, exact commits and artifacts, data provenance, training and evaluation splits, results with uncertainty, examples from wins and losses, rejected ideas, known limitations and next experiments. State whether the new candidate is ready for a separately authorized ranked trial. Report the actual live standing with a timestamp and distinguish it from simulation estimates. Never claim a new rank from local play.

At the end of the research window, finish or checkpoint active jobs safely, verify the remote commits and summarize the best validated policy, remaining weaknesses and the highest-value next step. If #1 remains out of reach, say so plainly.
