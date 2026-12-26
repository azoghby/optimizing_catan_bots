# Draw a development card or save for production?

This is a source of candidate decisions for paired continuation experiments. It changes no policy, plays no new games and supplies no winner labels. A one-turn delay can protect an upgrade or a settlement. It also sacrifices every remaining action this turn and can postpone an army, a point, a monopoly or a free road. A larger forecast for saving alone is insufficient evidence to pass.

## Contract

Use `evaluations.v3_plan_forks.fork(game, hero, actions, incumbent_move, memory=None)` on a standard four-player, ten-point, post-roll seat projection. The caller must supply the full normal action menu from a filtered prompt with no pending action, unresolved trade, departure or game result. Pass the filtered event prefix as a list or tuple, or a seat with `_messages`. The optional no-history fallback only considers an opening roll with two observed home placements and no own end turn.

The function abstains with `None` or returns the **opposite** legal action and a numeric list in `KEYS` order. Both parameterless actions must be present. For canonical teacher labels the first arm should always buy and the second should always end the turn. Use the actual action type to map arms, regardless of the original recommendation. A positive save-minus-buy label favors passing.

Eligibility requires two through six actual points, a fully owned recipe, three through six resources below the discard limit, and remaining development supply. Reject any playable development action, off-turn or forced decision, possible nine-point rival by visible score plus a conservative bound on hidden points, or production project already funded by hand, stock and ports. Without an available development play, six resources can buy at most one building or two draws. Even with a road title a guaranteed four-point finish cannot come from the remaining hand. At six points the incumbent finish search provides an additional veto. Previous affordable passes are excluded even if the last recipe survived a purchase earlier in that turn. The guard replays only the hero's receipts and payments, checks setup and turn counts, rejects missing theft identities and reconciles the final hand. A later turn following an unaffordable pass can qualify again. This is a consecutive hold limit, not a lifetime limit.

## Features

The first ten fields describe the prompt. The rest always run in save, draw pairs. All use predecision public information or the observer's own hand.

| Keys | Meaning |
| --- | --- |
| `incumbent_draw`, `points`, `rival_visible`, `cards` | Original purchase indicator, own actual score, strongest rival's visible score and own hand size |
| `income_pips`, `army_gap` | Own unblocked production before bank limits, measured in cards per 36 fair rolls, and additional knights needed to exceed the highest rival count and reach three including knights held |
| `unseen_vp_share`, `deck_size` | VP fraction across deck and all unplayed rival cards, plus public deck size. The fraction is a prior, not the true deck composition |
| `city_quality`, `site_quality` | Best feasible target quality in each class, independent of hand |
| `save_city`, `draw_city`, `save_site`, `draw_site` | Probability of funding a qualifying upgrade or settlement without an intervening forced discard |
| `save_best`, `draw_best` | Expected quality of the single best funded target, avoiding duplicate credit when several qualify |
| `save_discard`, `draw_discard` | Probability of at least one forced discard before acting again, including the next own roll |

Use the existing expansion evaluator's geometry. Require an actual settlement to upgrade, free pieces, current distance clearance and at most one additional connected road for expansion. Cities need eight unblocked pips. Sites need five, gain up to two for new inputs, and take a discount if a rival can occupy or block them directly or after one road. Quality is a ranking heuristic. It is not a prediction of realized cards.

Both arms enumerate four independent fair dice rolls on the same fixed board, considering simultaneous claims, the bank, port prices and forced discards. A purchase returns the development recipe to the bank before this calculation. No credit is given for unaccepted trades or the identity of the new card. The model freezes robber position and rival construction, and ignores theft, opponent spending, negotiation and option value. Exclude cases above 20% projected forced-discard risk while saving and cases without a strictly positive expected target-quality advantage from saving. These thresholds select economic tension for study. They do not estimate full-game benefit.

## Reproduction

Run `python -m unittest tests.test_v3_plan_forks` and `PYTHONHASHSEED=0 python -m evaluations.v3_plan_forks` with the repository's OpenHex reference and Catanatron paths. The archive audit checks completed comparisons, replays recorded actions in order, passes the hero-filtered prefix before each decision, then independently checks the proposed opposite action against the reference engine. No alternative is executed. Counts apply to recorded incumbents. The teacher should separately require reproducibility under its intended V2.2 decision configuration, validate both actions after hidden-state resampling, and sample one position per board or group repeated positions by board.

## Completed control coverage

All **971 proposed alternatives** passed independent reference validation across 384 completed controls. The denominator includes active, unencumbered draws and passes with a recipe in hand before applying the stricter gates. A board can contribute multiple decisions.

| Archive | Considered | Eligible draw / pass | Boards with a fork | First draw / pass | Eligible by actual points 2 / 3 / 4 / 5 / 6 |
| --- | ---: | ---: | ---: | ---: | ---: |
| panel1 | 686 | 307 / 12 | 122 of 128 | 114 / 8 | 111 / 67 / 66 / 39 / 36 |
| trade256 | 1,453 | 618 / 34 | 236 of 256 | 220 / 16 | 240 / 147 / 101 / 87 / 77 |

Of 971 decisions, saving increased the forecast probability of a city in 886 and of a site in 578. These groups overlap. The gate already selects for economic upside, so these counts cannot establish a strategic advantage. The first eligible decision was a purchase on 334 of 358 covered boards. A teacher trained only on first decisions would have little evidence about reversing voluntary passes. It may also miss later strategic pivots. Keep these as distinct evaluation questions.

Observed feature extraction for eligible decisions took 22.36 / 46.13 / 426.03 ms on panel1 and 16.26 / 45.63 / 196.97 ms on trade256 (median / p95 / maximum, one worker on a shared machine). These are wall times excluding reconstruction and the original decision. There is no internal time limit. A live integration would need to reserve time or abstain before forecasting.

## Runtime guard

The research Strategy now allows 150 ms for the optional comparison, capped at 1.1 s from the beginning of the decision. Both forecasts must finish. The first-only guard abstains after an earlier purchase or affordable pass below the hand limit even if the earlier action would not have met every trigger. It retained 118/122 first opportunities in panel1, 111 purchases and seven passes. On 20 archived public games this proxy retained all 19 first opportunities and excluded all 26 subsequent prompts. The unrestricted policy retains the prior consecutive-pass safeguard. The training audit uses no wall clock cutoff.
