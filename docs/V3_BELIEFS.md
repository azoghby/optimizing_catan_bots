# Do refusals reveal who has a requested card?

**Keep V2.2's current hand inference.** Refusal rates carry a signal in aggregate. Applying it to unresolved hands rarely changed a forecast and slightly worsened all four means on the later archive. The estimates are too imprecise to claim harm. No gameplay policy changed.

## Protocol

Use the [reply study](V3_REPLY.md) split. Fit on 100 completed four-player games through December 23 at 00:25 UTC, check on 153 disjoint games ending December 23 at 14:05 through December 26 at 17:20 UTC, and separately audit 20 AuctionV22 games. The archive has been used in earlier studies. These are chronological checks, with potentially repeated opponents. Rotate one observer per game by archive index modulo four. Use AuctionV22's own seat for its diagnostic. Apply the official OpenHex event filter before inference. No private final hands, opponent development draws or hidden third-party theft identities enter forecasts or labels.

Reconstruct V2.2's event posterior with the same 64-world intermediate cap and 12 deterministic final samples when multiple worlds remain. A complete filtered history fixes the observer's hand, aggregate resource totals and per-player hand sizes across worlds. No prefix returned an empty posterior. Score only events strictly after the evidence. Accepted trades and posted offerings already impose hard affordability constraints.

Learn from each turn's first original offer after seeing the legally posted payment but before any response. Use a supplier's first explicit reply only when every sample agrees about ability to pay. Silence contributes nothing. Counters and acceptances count as non-refusals. For even trades, suppliers refused 1,699 of 2,976 apparently affordable asks and 1,714 of 1,959 apparently unaffordable asks. Sample agreement can be wrong.

Add one pseudo-observation per outcome. Divide the refusal frequency when able by that when unable, clipped to [0.25, 4]. Ratios were 0.653 for one-for-one, 0.695 for offering one and requesting two, and 0.538 otherwise. At evaluation apply this discount to worlds where the supplier could pay after any original's first explicit refusal. Ignore repeated identical requests while that supplier's inventory is unchanged. Average log discounts across distinct requests per supplier, multiply across suppliers and normalize. Forget a supplier's evidence when its stock changes. This heuristic transfers first-offer frequencies to retries, whose selection and incentives can differ.

## Results on 153 later games

| Target and metric | Observations | Disagreement across worlds | Changed forecasts (games) | V2.2 | Updated | 95% interval for change |
|---|---:|---:|---:|---:|---:|---:|
| First rival bid per turn, support | 4,808 | 204 | 25 (20) | 0.979808 | 0.979770 | −0.000141 to +0.000051 |
| First rival purchase per turn, support | 4,134 | 363 | 60 (46) | 0.958253 | 0.958196 | −0.000199 to +0.000086 |
| Monopoly possession, binary Brier | 469 | 11 | 3 (3) | 0.003302 | 0.003401 | 0 to +0.000236 |
| Observer theft, five-class Brier | 796 | 137 | 41 (29) | 0.465986 | 0.466001 | −0.000626 to +0.000641 |

Support is the share of probability assigned to hands able to make a later observed payment. Higher is better. Bids exclude counters. Purchases include paid roads, settlements, cities and development cards. Successful payments are selected positives and cannot establish calibration. Two purchases had zero support after final sampling. Both had feasible worlds before that reduction, and refusal weighting cannot recover them. All observed bids had support.

Lower Brier is better. Public Monopoly transfers reveal possession and absence for every rival other than the caster. On the 11 uncertain possession forecasts, 8 held the card (72.7%) against 68.9% predicted by V2.2 and 68.4% updated. The sample is small and the caster chooses the resource. For thefts made by the observer, average each victim hand's card fractions across worlds and score the visible draw using the sum of squared class errors. Even known hands produce random thefts. Intervals resample complete games in pairs 5,000 times with seed 442 and pool event differences within draws. They condition on the fitted rates and cannot measure transfer to new opponent populations.

On AuctionV22's separate 20 games, support changed on 3/561 bids and 11/575 purchases. Mean payment support shifted by −0.000012 and +0.000178 respectively. No Monopoly forecasts changed among 68 labels. Only 2 of 111 theft forecasts changed. No full-game screen is warranted from these results.

## Reproduce

From the repository root with the cached archives and reference checkout available, run

```sh
export PYTHONPATH="$PWD/.local/ladder/engine/catanatron:$PWD:$PWD/.local/openhex/ref/firebase/functions:$PWD/.local/openhex/ref/bots"
.venv/bin/python -m unittest tests.test_v3_beliefs
.venv/bin/python -m evaluations.v3_beliefs
```

Each score array gives observation count, baseline and updated mean. Monopoly arrays also report both mean predictions and observed frequency. No network requests, games or writes to ranked state are required.
