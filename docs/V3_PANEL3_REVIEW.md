# Independent panel 3 review

**Repricing reduced proposal volume. Winning strength is unresolved.** Economy tied V2.2 at 55 wins in 128 matched games, gaining 12 and losing 12. No challenger exceeded the control. The two positive repricing contrasts depend on the same boards.

## Ledger checks

All seven serial integrity checks passed with `--replay 0` against the finished `df20d4b` panel. The 128 seeds from 131007000 through 131007127 contain 1,024 distinct arm runs with one shared V2.2 control per board. Regenerated board fingerprints, raw arm records, paired reports, action tallies and first divergences agreed. No rival differed before the hero, and no failure journal was flagged. No games or fixed traces were played. These checks do not prove policy replay or the identity of every random draw.

| Arm | Wins | Gained / lost vs V2.2 | First changes | Hero p99 / peak ms |
| --- | ---: | ---: | ---: | ---: |
| V2.2 | 55 | — | — | 96.4 / 358.5 |
| Trade | 52 | 5 / 8 | 48 | 95.6 / 376.7 |
| Access | 52 | 5 / 8 | 47 | 93.9 / 990.6 |
| Market | 54 | 3 / 4 | 119 | 99.2 / 376.5 |
| Deal | 54 | 8 / 9 | 124 | 97.8 / 357.6 |
| Plan | 50 | 3 / 8 | 34 | 97.5 / 379.0 |
| Budget | 52 | 8 / 11 | 65 | 93.3 / 828.0 |
| Economy | 55 | 12 / 12 | 125 | 97.1 / 346.6 |

Zero recorded partial searches and fallbacks. Two **rival** calls exceeded 1.25 seconds in Budget on 131007127, at 1.782 and 1.356 seconds. Its full action digest and winner matched Trade and V2.2 there. The local timing data cannot establish hosted deadline behavior.

## Direct comparisons

Each row compares the second policy against the first on all 128 boards. Intervals use 5,000 paired resamples stratified by field and seat. Exact paired p-values are unadjusted. Material changes compare the entire action sequence after removing unexecuted negotiations and normalizing confirmed exchanges. They need not change the winner.

| First → second | Changes / material | Gained / lost | Change in pp [95% interval] | p |
| --- | ---: | ---: | ---: | ---: |
| Trade → Deal | 118 / 28 | 5 / 3 | +1.56 [−2.34, +5.47] | .727 |
| Budget → Economy | 119 / 28 | 7 / 4 | +2.34 [−2.34, +7.03] | .549 |
| Trade → Access | 4 / 4 | 0 / 0 | 0, no discordant wins | 1 |
| Trade → Budget | 35 / 35 | 5 / 5 | 0 [−4.69, +4.69] | 1 |
| Deal → Economy | 31 / 31 | 5 / 4 | +0.78 [−3.91, +4.69] | 1 |

- Every first repricing difference began with an original one-for-two request. Deal substituted 102 other offers, 15 turn ends and one bank conversion. Economy substituted 103 other offers, 15 ends and one bank conversion. In 41 and 44 cases respectively the replacement still requested two cards for one. Over complete games hero original offers fell from 15,546 to 14,739 and from 15,476 to 14,711. Hero confirmations moved from 1,253 to 1,252 and 1,230 to 1,231. These totals exclude deals confirmed by rivals and are sensitive to game length.
- Deal's net two gains came from Mixed. Economy's net three came from +3 Mixed, −1 Normal, +1 Novel and zero Resistant. **All five gains and three losses of Deal against Trade recur with identical signs for Economy against Budget.** The three additional flips contributed two gains and one loss. The paired interaction (Economy − Budget) − (Deal − Trade) was +0.78 pp [−1.56, +3.13]. The other prespecified interaction (Deal − Trade) − (Market − V2.2) was +2.34 pp [−1.56, +6.25]. Both used one difference-of-differences per seed, resampled as above with NumPy seed 442. Neither demonstrates synergy.
- Every first reserve difference in the two direct comparisons changed a turn end to a bank trade. I found no prior hero bank trade on that same turn. Access restored four canceled confirmations with no change in hero wins. The exposure is too sparse to infer equivalence.

Reproduce with the patched research environment, one worker and completed local records.

```sh
for name in v3trade v3access v3market v3deal v3plan v3budget v3economy; do
  python -m evaluations.v3_integrity .local/v3/panel3/$name --replay 0
done
python -m evaluations.v3_contrast .local/v3/panel3 v3trade v3deal
python -m evaluations.v3_contrast .local/v3/panel3 v3budget v3economy
python -m evaluations.v3_contrast .local/v3/panel3 v3trade v3access
python -m evaluations.v3_contrast .local/v3/panel3 v3trade v3budget
python -m evaluations.v3_contrast .local/v3/panel3 v3deal v3economy
```
