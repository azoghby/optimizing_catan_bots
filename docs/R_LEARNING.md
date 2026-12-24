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
