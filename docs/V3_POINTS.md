# Fixed next-turn points reference

`evaluations.goal_v3points.Candidate` is a standalone comparison policy for future paired labels. Its single rule was specified before examining outcomes. It inherits Auction V2.2, keeps the existing fork's proof and legality gates, and can change only a development purchase or end-turn choice. It never requests two consecutive holds on the same retained development recipe. A missing or inconsistent observed ledger after the first turn preserves the original decision.

## Frozen exposure

Only the 128 checksummed prompt records in `.local/v3/plans128/roots` were opened. Six records had no eligible decision. All 122 remaining filtered positions reproduced their stored features and legal original action. The policy changed **13 of 128 boards** (10.2%), all from buy to save. It preserved 101 buys and eight saves. No position activated the immediate Army bonus. These first eligible prompts can test the production versus hidden-point tradeoff. They cannot establish the value of this Army mechanism or the effect of changing every decision in a game.

Run `PYTHONHASHSEED=0 python -m evaluations.v3_points_audit` in the OpenHex research environment. The local output `.local/v3/points-fixed.json` has canonical JSON digest `be553ad445c42f79f5b180987cb16937cddd98c2811afd9bd3974f96e9950bb2`. It includes the policy file hash, skipped board seeds and one decision per eligible board with root digest, incumbent and points arms (0 buys, 1 saves), and exact fractional components. The command refuses to overwrite different choices. A repeat matched exactly. Observed maximum comparison times on the two passes were 129 ms and 40 ms. These exclude projection and the incumbent decision. No continuation data or labels were used.

## Fixed rule

For each arm count the probability of funding **at least one** eligible city or expansion after four rolls. Use the fork's production law, actual bank prices and stock, target eligibility and first forced discard cutoff. When both projects have positive mass, evaluate their union on each reachable inventory. An overlapping city and settlement opportunity counts once. No extra discard penalty applies.

Let U be the total unseen development pool after removing public plays and the acting seat's own cards. Let V and K be the remaining VP and Knight counts. The draw receives V/U plus an Army bonus only if the seat lacks the title, holds no Knight, has played at least two and has at least as many played Knights as every rival. With m public development cards held by rivals tied at that count, the bonus is

```
2 × K/U × choose(U − K, m) / choose(U − 1, m)
```

Zero unseen Knights gives zero bonus. Conditional on buying a Knight, the ratio estimates the chance that no tied rival already has a Knight to play first. It assumes exchangeable unseen cards and immediate play by every tied rival who can take the award. It uses only public rival counts. The calculation omits strategic withholding, later Army defense, other development effects, theft, changing board access and future production income.

Save precisely when the extra funding probability exceeds the draw's VP and Army credits. Keep the incumbent on exact equality. All point comparisons use rational arithmetic. The shared fork has a fixed four-roll horizon. The 250 ms deadline now reaches both production forecasts and the overlap enumeration. Both discard incomplete work. Checks occur between batches, so a small overrun remains possible. The original frozen policy hash remains in the decision ledger. The deadline-only update is printed separately by the audit and reproduced all original decisions and fractions with the same ledger digest.

For future evaluation, bind by board and root digest, check arm orientation, and compare matched wins to the frozen incumbent with one mean per board. Report native and pressure continuations separately and keep unchanged and ineligible boards in the overall effect. The separate [public army timing study](V3_ARMY_TIMING.md) motivates testing later contested decisions on a new sample.

## Score only after the teacher report is complete

Run `python -m evaluations.v3_points_audit --score .local/v3/plans128`. Without the flag the command only reproduces the decision freeze. Scoring rejects incomplete reports, drift and failure markers, changed decision or prompt digests, incomplete board coverage, and misaligned world seeds, fields, actions or winner labels. It reads the frozen choices directly. It does not fit a model or recalculate decisions from labels.

Each paired observation compares the incumbent with the fixed points choice on the same sampled world. The win array is in that order. Positive deltas favor the points choice. Each eligible board contributes eight worlds, four from its original field and four from pressure. The report gives the total, each half and each original field separately. Original-field rows are subsets of the native half. The groups overlap and must not be added together.

The conditional delta and its percentile interval cover eligible boards. The overall delta and interval assign zero **difference** to ineligible boards, without counting them as wins or losses. Each of 5,000 bootstrap replicates resamples board means, keeping all worlds of a board together. The four native field breakdowns use 32 original boards each for their overall denominator. No interval is reported if no pair changes the win indicator. This measures one changed decision under paired continuations. It cannot estimate continuous deployment or independently validate choices on a new set of boards.
