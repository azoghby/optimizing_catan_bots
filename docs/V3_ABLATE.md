# Single-decision trade ablations

## Fixed analysis plan before inspecting action8 labels

Use all completed action8 roots and their paired recorded continuations. Compare V2.2, full V3trade, incoming acceptance only (V3accept) and net project access (V3access). Reconstruct each decision through the existing observer filter. Select actions solely from the original board, hero seat, filtered prefix and live offer view. Require reproduction of both archived choices. Reject any alternative outside the labeled pair. No new continuations, tuning, future-derived features or other experiment archives.

The primary outcome is the mean paired difference in hero win share per root relative to V3trade. Report V2.2 as an additional reference. Weight boards equally. Include unchanged choices as zero differences. Describe support among restored trades separately. The predeclared split is a card-count premium (V2.2 receives more cards than it pays) versus everything else, across acceptance, counter and confirmation decisions. No resource-specific thresholds or removals.

For concentration, report the positive, negative and tied root counts, the share of gross positive restoration value in the largest one and three roots, and the range of leave-one-root-out means. Report the same for premium roots. Show root-cluster bootstrap intervals using 10,000 uniform root resamples with seed 811. Repeated continuations are nested within prompts. These are descriptive intervals conditional on selected screen disagreements and finite sampled futures. No trial promotion, ranking or broader win-rate claim follows from this diagnostic.

## Scope and audit

The source is the same 65 first hero disagreements in the 128-board panel1 Trade screen. The 63 boards without a disagreement have no intervention label and are outside this conditional comparison. The archived experiment fixed either the original move or its veto, followed by V2.2 for the hero and the original opponent lineup. Each prompt has eight paired continuations. This isolates a single choice under those archived conditions. It cannot estimate the win rate of deploying any rule across a complete game.

The reader reconstructs the recorded prefix, checks the filtered view and reproduces the original choices. For each challenger it passes the board, hero, view and visible event history to the same cached decision adapter. It freezes all selections before loading the continuation files. It then checks root hashes covering both proposed moves, pair-level world indices, seed assignments, winners, aggregate labels and the archived summary. It never calls a continuation runner. Root identifiers are used for joins only. Price direction is always from our perspective. A premium is an offered card-count surplus, regardless of whether the parties ultimately execute that trade.

**Legacy limitation.** The action8 runner at `f74952f` stored each outcome pair in original-then-veto order. The files lack individual action and simulated-state hashes, so the reader cannot independently prove arm identity or underlying state equality beyond this ordering contract and pair metadata. This run also predates `241a2ba`, which restored the resource insertion order of forced trade proposals. Changed insertion order can affect subsequent theft sampling. Treat action8 as a historical diagnostic only.

Run in the pinned ladder environment.

```sh
PYTHONHASHSEED=0 python -m evaluations.v3_ablate
python -m unittest tests.test_v3_ablate
```

## Results

**Neither narrower policy improved on full Trade overall.** The acceptance-only rule tied Trade. Access restored six of 65 decisions and only two had a nonzero net effect. The price split is more informative than their overall ranking. Returning to V2.2 on all 49 premiums was worth six more wins in this archive. Returning to V2.2 on the other 16 cost seven wins. Both estimates remain uncertain.

| Policy | Roots restored to V2.2 | Wins in 520 | Difference vs Trade in points [95% interval] | Premium wins in 392 | Other wins in 128 |
|---|---:|---:|---:|---:|---:|
| Trade | 0 | 186 | Reference | 147 | 39 |
| V2.2 | 65 | 185 | −0.19 [−3.08, +2.69] | 153 | 32 |
| Accept | 38 | 186 | 0.00 [−2.31, +2.31] | 151 | 35 |
| Access | 6 | 185 | −0.19 [−1.15, +0.58] | 146 | 39 |

### Concentration relative to Trade

Each root's eight paired differences are summed first. Gross positive and negative totals below use those net counts, so opposing outcomes within a root cancel. The last column gives the range of mean differences in percentage points after dropping each root in turn.

| Subset and rule | Positive / negative / tied roots | Gross positive / negative | Largest one / three share of positive | Leave one out |
|---|---:|---:|---:|---:|
| All, V2.2 | 11 / 12 / 42 | 17 / 18 | 18% / 41% | −0.78 to +0.39 |
| All, Accept | 6 / 6 / 53 | 10 / 10 | 30% / 70% | −0.59 to +0.59 |
| All, Access | 1 / 1 / 63 | 1 / 2 | 100% / 100% | −0.39 to +0.20 |
| Premium, V2.2 | 9 / 7 / 33 | 15 / 9 | 20% / 47% | +0.78 to +2.08 |
| Premium, Accept | 4 / 3 / 42 | 8 / 4 | 38% / 88% | +0.26 to +1.56 |
| Premium, Access | 1 / 1 / 47 | 1 / 2 | 100% / 100% | −0.52 to +0.26 |

The apparent premium loss from the veto survives deleting any one prompt. Nine positive roots carried it, with seven pushing back. The estimated premium improvement for V2.2 was +1.53 points [−1.53, +4.85]. Accept restored 25 premium roots and gained +1.02 points [−1.28, +3.57]. Access restored six premiums and lost 0.26 points [−1.53, +0.77]. Small changes across a few sampled futures could reverse every conclusion.

| Premium channel | Roots | V2.2 wins | Trade wins | Accept wins | Access wins |
|---|---:|---:|---:|---:|---:|
| Accept | 24 | 64 | 62 | 62 | 63 |
| Counter | 11 | 47 | 44 | 47 | 44 |
| Confirm | 14 | 42 | 41 | 42 | 39 |

Across all prices, restoring counters added four wins across three positive roots, while restoring confirmations lost four net wins. That cancellation explains the aggregate Accept tie. Access restored two incoming acceptances and four confirmations, missing all premium counter opportunities. Avoid turning this into an unconditional premium exception. The archive is too small and the counter channel is particularly exposed to the historical insertion-order issue.
