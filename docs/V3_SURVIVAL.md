# Survival of opening settlement sites

**LearnedDraft improved probability estimates. Its most frequent projected return site survived on 259 of 459 contested openings, compared with 277 for OpeningDraft.** The difference was −3.92 percentage points with a paired 95% interval from −9.37 to +1.96. There is no clear improvement in preferred-site availability. Use this as a forecast diagnostic and keep the full-game comparison separate.

## What the model knew

I used all 153 games in the later public fold from [the replay grouping function](../evaluations/goal_v3reply_audit.py). The grouping excludes departures and duplicate game IDs and checks that these games finished after the training cutoff. All 153 raw boards were distinct. The learned model was already trained on the separate 100-game fit fold. No model weights were fit here. This archive has informed other research, so it is exploratory.

For each seat, the [evaluator](../evaluations/v3_survival.py) reconstructs the public placement prefix in the recorded seat order. It supplies the actual first settlement as a hypothetical candidate before the actor's first road. The model sees the public map, the prior settlements and roads, and the snake order. It never receives names, subsequent moves, dice, hidden cards or results. The label is availability immediately before the seat's second settlement. Intervening placements remove the chosen intersection and all its neighbors. All games passed the chronology, legality and road attachment checks.

For each legal site after the candidate first settlement, survival probability is the fraction of scenarios where the site remains legal. Separately, the modal site is the most frequent best remaining choice in `return_options`, using the smaller node ID on ties. Several sites can survive the same scenario. A site's vote share is consequently different from its survival probability. The actual policy evaluates the mean of scenario values and later replans its second settlement. It does not commit to the modal site.

## Calibration and ambiguity

Brier score is mean squared error of survival probabilities. Lower is better. Each first-pick decision receives equal weight regardless of its legal menu size. The top five are fixed by the original return utility before any rival replies. The table excludes seat four, where no rivals intervene. Intervals resample 153 whole games 5,000 times, retaining all three contested seats together. Repeated players and the difference in scenario count remain potential confounds.

| Measure | Original, 7 scenarios | Learned, 14 scenarios | Learned minus original, 95% interval |
| --- | ---: | ---: | ---: |
| All legal sites, Brier | .0863 | .0632 | −.0231 [−.0291, −.0175] |
| Five highest utility sites, Brier | .1157 | .0856 | −.0301 [−.0441, −.0168] |
| Highest utility site, Brier | .0835 | .0673 | −.0161 [−.0362, +.0024] |
| Each model's modal site, Brier | .2947 | .2018 | −.0929 [−.1287, −.0579] |
| Modal site equals actual second pick | 27.23% | 26.58% | −0.65 pp [−5.23, +3.92] |

The original projected **86.83%** survival of its modal site and observed **60.35%**. LearnedDraft projected **66.29%** and observed **56.43%**. Both remain overconfident. The projected sites can differ, so the common-menu scores are the cleaner comparison. Among the 2,295 top-five sites, the original treated 220 as certain survivors. Only 160 survived. LearnedDraft treated 58 as certain, of which 52 survived. Of the 1,696 sites assigned zero by the original, 110 survived. Of the 1,105 assigned zero by LearnedDraft, 23 survived.

| Seat | Intervening picks | Original modal predicted / actual | Learned modal predicted / actual | Mean distinct projected picks, original / learned |
| --- | ---: | ---: | ---: | ---: |
| First | 6 | 82.45% / 54.90% | 61.20% / 52.94% | 2.13 / 5.20 |
| Second | 4 | 85.71% / 59.48% | 64.01% / 51.63% | 1.85 / 4.16 |
| Third | 2 | 92.34% / 66.67% | 73.67% / 64.71% | 1.59 / 2.85 |
| Fourth | 0 | 100% / 100% | 100% / 100% | 1.00 / 1.00 |

The swing seat checks alignment. Both models produced zero survival error there, yet their common projected choice matched only 56.21% of players' actual picks. Preference error can remain even with perfect availability information. Earlier seats exhibited more scenario disagreement. The original unanimously preferred one site on 160 contested openings and lost that site in 47. The learned model was unanimous only eight times. A larger scenario count itself can reveal more disagreement.

## Chronology and node order

- No off-by-one error emerged. The intervening sequence begins at the next seat and ends immediately before the actor returns. Grants between a return settlement and its road do not count as picks.
- [OpeningDraft](../bots/opening_plan.py) updates its style probabilities using earlier placements. Those observed players return **after** the current actor. Every intervening player still has its prior at forecast time. The simulated first pick supplies that player's reference site for its second pick, but the same sampled style persists. The update from observed earlier first picks therefore cannot improve this particular first-settlement forecast. This conclusion does not extend to road forecasts through the end of setup.
- Exact score ties favor smaller node IDs. Reversing only ties in modal vote totals changed the original survival rate from 60.35% to 59.69%. Reversing score ties throughout the original simulated replies, own return ranking and final modal tie changed the pick on 51 of 459 contested openings. Survival fell to 58.61%. This demonstrates sensitivity to indexing, with no evidence that the reverse convention is better. LearnedDraft's fixed noise array also uses node IDs. Its modal-tie reversal left the aggregate survival rate unchanged. A future invariance test could permute node labels together with their noise columns.

## Value of the best remaining choice

The first-pick policy uses the mean value of the best return in each scenario. I scored each scenario's best available site with the unchanged `local_return + .32 × (pair + .85 × early_build_readiness)` formula and compared the forecast mean to the best score in the real return menu. This holds the utility scale fixed and avoids assuming each observed player shares the same preferences.

The mean realized best score was .70469 across contested picks. OpeningDraft underestimated it by .00401 on average. LearnedDraft overestimated it by .01397. **Mean absolute error worsened from .03033 to .03401**, a paired increase of .00369 [.00037, .00699]. It increased separately in each contested seat. Better marginal site probabilities can coexist with worse predictions of the maximum because multiple alternatives can disappear together.

This is evidence to investigate the joint distribution of picks. A uniform score offset across all candidate first placements would cancel out in the decision. The observed drafts reveal only one first placement per player, so this test cannot establish whether the model ranks alternative openings correctly. Use matched full games on unseen boards to judge actual win impact.

## Reproduction

Run with the local replay library and patched engine on the Python path. The evaluation uses one worker and executes no game or bot policy.

```sh
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python -m evaluations.v3_survival
python -m unittest tests.test_v3_survival
```

Use `evaluate(docs, draft_cls)` for one subclass, `compare(docs, draft_cls, reference=OpeningDraft)` for paired estimates or `records(docs, draft_cls)` for per-seat rows. A compatible subclass supplies one return pick per scenario in order, equal scenario weights and deterministic `replies`. Four synthetic tests passed. The sorted game-ID JSON hash was `9266fe7c4d6a0a36aeaf7882cdbd0a49f7d3edb269e631ebd190c0999bc1028a`. The learned weight file hash was `e513c494762350c1e6aa53e71368880533d93269d3a20c6981c9d12ec8ae20b7`.
