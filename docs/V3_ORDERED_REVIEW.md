# Why action8 and ordered8 disagree

**The resource-order fix cannot explain most of the change.** Nineteen of the 28 additional net wins came from declining incoming offers. The forced actions there are accept and reject, neither of which carries a resource map. Execution order also looks unlikely to explain the whole gap. The half that kept control first gained exactly as much as the half that swapped order. Different hidden worlds and future random streams remain substantial confounds. Do not treat the second estimate as a stable policy improvement.

## Recount

The unit is one veto versus the original move at a recorded first disagreement. Both players revert to Auction V2.2 immediately afterward. Each root has eight paired futures per run. The net is veto wins minus original wins, including paired ties as zero.

| Decision | Roots | action8 wins, original / veto | ordered8 wins, original / veto | Net change |
| --- | ---: | ---: | ---: | ---: |
| Incoming acceptance | 27 | 67 / 68 | 65 / 85 | +19 |
| Counteroffer | 18 | 67 / 63 | 71 / 77 | +10 |
| Own confirmation | 20 | 51 / 55 | 63 / 66 | −1 |
| Total | 65 | 185 / 186 | 199 / 228 | +28 |

Action8 gained 33 pairs and lost 32. Ordered8 gained 57 and lost 28. Root-level net effects were positive, negative and tied on 12/11/42 roots and 22/6/37 roots respectively. The correlation of the 65 per-root effects across runs was only 0.186. The biggest increases were +5 at 131003036 and +4 at 131003118. Mixed opponents contributed +16 of the change, novel +7, resistant +4 and Normal +1. These post hoc strata do not identify causal mechanisms.

For each board take the ordered8 mean paired win change minus its action8 counterpart. This is +5.38 percentage points over all roots, with a descriptive 95% board bootstrap interval of +1.35 to +9.62. With proposal roots removed the change is +4.79 points over 47 roots, interval −0.27 to +10.11. To reproduce, read each completed `labels.json` in ascending board order, require matching records excluding `results`, and let `a` and `b` be the two arrays of shape (65, 8, 2). Within each specified set of roots use the following calculation.

```python
delta = ((b[:, :, 1] - b[:, :, 0]) - (a[:, :, 1] - a[:, :, 0])).mean(axis=1)
boot = np.random.default_rng(812).choice(delta, (20000, len(delta))).mean(axis=1)
print(100 * delta.mean(), 100 * np.quantile(boot, [.025, .975]))
```

These intervals describe variation across selected roots under the two observed protocols. Seed block, harness and execution order changed together. The intervals cannot assign the change to any one cause. Neither run measures a full game strategy or an untouched validation set.

## Source and record checks

- All 65 root records matched exactly, including board key, first differing step, hero, turn, move types and source digest. Both manifests cite the same 128-board source at `6f09e2f` with the same panel digest and cached policy setting. The runner fingerprints differ. The [progress log](AUCTION_V3_PROGRESS.md) identifies launch revisions `f74952f` and `c436016`. The revision inside the lineage is the source panel, not a record of the runner checkout.
- I read all 1,040 continuation pair files. Each matched its root digest, expected index, seed and corresponding two win flags in the labels. Winner and hero, turn bounds and positive action counts agreed. Neither output had a failure journal or drift marker. All 1,040 seeds were distinct. The formula is base + 100 × (board − 131003000) + world index 0–7, with bases 130200000 and 130300000.
- Ordered8 had a stable pair of distinct move digests at every root and equal pre-action world digests within every pair. There were 419 distinct root/world hash combinations for 520 draws. Only 31 roots drew eight distinct histories. Among 56 repeated history groups, 18 had differing paired verdicts across seeds. This is compatible with different future randomness even when the sampled starting history repeats. A sorted JSON hash does not bind dictionary insertion order. The old format has neither per-arm move hashes nor world hashes. I checked consistency of records only, without reconstructing archived states or rerunning gameplay.
- Comparing launch sources showed unchanged V2.2 policy, observer reconstruction, matched simulator and four applicable rival assignments. Both versions derive opponents from the original board key, sample one hidden history per seed and deep-copy each arm. Both reset separate dice, purchase, theft and fallback streams for paired play. After divergence, the same random draw can operate on different hands or decks. The corrected runner normalizes forced proposal key order as the bridge does. This can change which resource an indexed theft selects after a multi-resource transfer. It does not alter the live response scheduler. Confirmations and accepts do not take this new normalization path.
- Action8 always ran control first. Ordered8 ran control first on even seeds and veto first on odd seeds, then returned canonical arm order. By even/odd seed, the net was 0/+1 then +14/+15. Among incoming acceptances alone it was −2/+3 then +9/+11. Different seeds prevent a clean order test. Ordered8 recorded 326,232 decisions after forced moves across 327,272 actions. Four seat counters reconciled on every continuation, with zero reported partial searches, zero under-two events and maximum 542.87 ms. Both runs recorded four hero pairs per fork in aggregate, 3,860/965 and 3,772/943. Legacy rival timing and all early exits cannot be certified from those fields.

## Smallest useful replication

1. **Isolate the code change with fixed seeds.** Inspect only forced public counteroffer payloads at all 18 roots. Exclude those whose two resource maps already have canonical iteration order. For each affected root replay its eight old seeds under the corrected runner, controlling execution order. For causal attribution, compare legacy versus canonical map order on the original proposal arm using identical copies of the same restored state, histories, agents and random streams. The veto arm is unchanged and need be evaluated only once. Log ordered item lists and the first changed action or indexed theft. At most 144 seed cases, with no need to rerun confirmations or accepts for this test.
2. **Test execution parity separately.** For each of the 27 acceptance roots, rerun one prespecified even and one odd ordered8 seed in the opposite execution order. That costs 54 pairs using existing controls. Compare both per-arm winner, action count, turn count, world and move digests, and report timing. On mismatches repeat the original order in the same build to distinguish drift from order effects. Preserve the original responder scheduler. Stop interpreting parity as causal if reproducibility fails.
3. **Prefer fresh roots for strength.** Use the already prespecified fresh8 comparison for transfer before spending more on these same boards. If the question is specifically seed stability on the original acceptances, freeze one independent block of 16 new worlds × 27 roots, with equal arm orders at every root. Report all 432 pairs and board-clustered intervals once. Use separate hidden-history and future seeds if decomposing variance, crossing four histories and four future streams per root. Preserve one observation per root for uncertainty. Never append reruns as new independent boards. A promotion still requires the independent full-policy gate.

No new games, replay requests or source edits were made for this review.
