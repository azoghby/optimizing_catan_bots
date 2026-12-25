# Learning from completed games

Keep each ranked batch immutable. A model can challenge the incumbent only after a separate local comparison. Training never happens inside a ranked decision. Public replay outcomes are post-game labels only.

## Opening generation 1

Reconstruct each historical Sites control through the first 16 placements in the local reference engine. Keep one control per seed, recording the source revision. All four players form a single training example. The old logs retain seeds and policy names, so we reconstruct the deterministic setup with today's frozen policy code. This is a replay assumption, not observed historical actions. Compare it against complete archived traces when available.

Fit a regularized four-way conditional logistic model on R25 through R32, reserving R33 as whole-game evaluation. Scalar inputs are available at the return pick, with no realized production, dice, trade behavior, names or future placements. Use the seat and local policy field only to absorb differences in opponent strength in fitting. An intercept for the tested hero by field cannot affect the comparison of legal moves by that player. Compare to the same model with pips alone, using average negative log probability of the actual winner. Bootstrap whole games. Check external historical replays separately. The historical public sample informed engineering choices and is a transfer diagnostic, not a clean final test.

Only run generation 1 as an experimental policy if the held-out mean log loss improves. Limit the adjustment to choices within two prior pips, weighting 0.1 predicted log odds as one prior pip. This observational relationship can reflect opponent behavior, board composition or a policy’s existing biases. Validate the actual change against the original using new matched board seeds and legal redrafts. Never automatically overwrite a frozen model or promote on predictive loss alone.

## Reproduce

Use the environment in AUCTION_V2.md and run from the repository root. Outputs use exclusive creation. Repeat in a fresh directory for subsequent batches, choose a new training cutoff, and keep a new set of future boards unseen. The source names and boundaries below belong to generation 1.

```sh
mkdir -p .local/ladder/learning
python -m evaluations.r_learn .local/ladder/r2{5,6,7,8,9}/v2sites.jsonl .local/ladder/r{30,31,32,33}/auctionv2.jsonl --output .local/ladder/learning/sites.jsonl --workers 2
python -m evaluations.r_fit .local/ladder/learning/sites.jsonl .local/ladder/learning/opening_1.json --boundary 3610000 --public .local/openhex/competition .local/ladder/live2/opponents
```

Generation 1 used 5,888 control drafts and 1,536 later games. Mean log loss was 1.3525 vs 1.3655 for pips with nuisance terms, a 0.0130 reduction [0.0038, 0.0223]. Winner top-choice accuracy fell slightly from 33.14% to 32.75%. In 155 external games, log loss was 1.3911 vs 1.3951, a reduction of 0.0040 [−0.0364, 0.0434]. Both external scores were worse than a uniform forecast of 1.3863. Test the ranker only offline. R35 uses 1,024 fresh boards beginning 3810000 across four fields. When the sole changed decision agrees, record paired difference zero without imputing a winner. R35 never uses training boards.

```sh
python -m evaluations.r_screen 3810000 1024 .local/ladder/learning/r35.jsonl --workers 2
```

## Feedback from matched alternatives

Generation 2 tests whether the observational weights improve when a second legal choice receives an outcome from the same board. Use [the matched dataset](R_DRAFT_PAIRS.md) to replay the runner-up on 200 boards. Fit only the 120 training differences. Retain ties as zero. Compare fixed ridge penalties 400, 100 and 25 against the unchanged prior on the next 40 by mean squared error. Use the last 40 once for the selected model and frozen prior. The original log-odds signal is locally linearized near a 25% win chance and the fixed switching threshold is 2.5 percentage points. This is a diagnostic on a restricted pair of actions. Nothing in the trainer can change a live policy.

```sh
python -m evaluations.r_feedback .local/ladder/relite-audit/draft-pairs.jsonl .local/ladder/learning/opening_2.json
```

For the next iteration keep raw histories local and version the immutable weights, schema, training digest and validation results. Append only decisions from completed games. Use fresh future holdouts after any tuning. Inspect every lost outcome, replay missed conversions under filtered views and compare proposed fixes against the current strongest validated player. Drop predictors with no decision benefit even when calibration improves.

R35 completed all 1,024 boards. The fitted ranker changed 146 picks. It gained 33 wins and lost 28, +0.49 percentage points with exact paired p=.609. Net gains by 256-board field were −1 Normal, +4 Mixed, +2 Transfer and 0 Resistant. The intervention stays experimental. The 878 identical first decisions count as ties, with no winner imputation. Closing more trades and predicting winners more accurately are intermediate diagnostics. Test both against game outcomes.

The [trade learner](R_TRADELEARN.md) fits closure from public offer prefixes. The [value learner](R_VALUELEARN.md) studies probability calibration at midgame search leaves. These three research loops remain separate so the measured effect of a change can be attributed to one decision type.

## Repeated local learning cycle

Run each round on a new balanced block of four opponent fields and four seats. Score the original top choice and a legally redrafted second choice from a common opening. Both continuations use the same Auction V2.1 policy after placement, matching dice, deck and theft streams. Each policy sees only the seat-filtered game. No offer is posted online. Before a round starts, freeze the weight vector and the digest of earlier feature/label pairs. Compare its decisions with the unchanged prior on both realized outcomes. Keep the labels for the entire next refit, including agreements and cases where the model would never have explored the other choice.

```sh
python -m evaluations.r_cycle .local/ladder/learning/cycle1 --start 4210016 --size 128 --rounds 4 --workers 3
```

This 512-board experiment uses 1,024 full local games. Seed 4210000 is an excluded smoke test. Each refit uses the fixed 400-penalty update toward matched outcomes. Switch to the second choice only above a predicted 2.5 percentage point gain. Store the next model untested. Read the per-round measurements in metrics.json. A failed run can resume from a verified prefix at the same git revision. A final model needs separate future confirmation. Do not promote based on reusing the boards it just learned from.

On the 200 archived runner-up pairs the 40-board validation fold favored the unmodified prior over all three refits. It switched twice in the 40-board final check, with zero gained or lost. Mean squared error was .2834 vs .3000 from predicting zero difference. There is no evidence to promote this update. Hashing only seeds, decision features and outcomes makes training digests independent of wall-clock timing.

With 512 fresh boards and two continuations apiece, the four sequential rounds switched 7, 16, 24 and 28 choices. Gains/losses were 0/3, 0/4, 6/6 and 4/7. After the shared starting round, the successive fits gained ten wins and lost 17. The frozen prior gained three and lost six over those same 384. Reject the learned draft override. A model that routinely gets better predictions can still choose inferior moves on the relatively few boards where it changes policy. In particular, a forced comparison against the existing runner-up is sensitive to selection and high variance in a single continuation. The next public-map dataset repeats each intervention across eight local futures and holds maps together.
