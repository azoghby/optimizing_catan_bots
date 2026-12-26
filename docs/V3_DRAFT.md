# Can the return placement fund an earlier build?

**Worth an isolated matched game screen.** The experiment changes 87 of 612 return picks. Earlier material access improves, especially for cities, at a cost of 0.15 expected cards per 36 rolls. The evidence supports testing build timing. The added scarcity term changed only five choices against a timing-only variant. No game outcomes were simulated.

## Observed exchange reliance

Use all four actual openings in the [reply archive's 153 later games](V3_REPLY.md). High production means at least seven pips on either wood or wheat across the opening pair. Low sheep means at most two sheep pips. These thresholds describe production potential, not actual surplus after spending. Count domestic deals involving the seat, its bank transactions and its sheep cards received from players through the first 16 rolls.

| High wood or wheat | Low sheep | Seats | Deals | Bank transactions | Sheep received | Total pips |
|---|---|---:|---:|---:|---:|---:|
| No | No | 267 | 2.87 | 0.33 | 0.67 | 19.98 |
| No | Yes | 75 | 2.83 | 0.19 | 1.28 | 19.36 |
| Yes | No | 172 | 2.78 | 0.24 | 0.88 | 20.81 |
| Yes | Yes | 98 | 3.10 | 0.28 | 1.40 | 20.06 |

Low-sheep openings import more sheep. The combination has the highest mean domestic deal count, with little indication of elevated bank use. The seven such V2.2 openings averaged 0.86 early bank transactions, a pattern that did not generalize here. These are descriptive groups with different ports, seats, opponents and trading styles. The same transaction appears for both partners.

## Intervention

`evaluations.goal_v3draft.Candidate` inherits V2.2 and changes only the second settlement. Keep the actual first site, free road, legal placements and prefix-visible rivals. V2.2 already accounts for build readiness on 28 dice streams, port access, expansion corridors and overlapping tiles. V3open's concentration correction only applies if a resource exceeds half of all production and lacks efficient exports. The draft experiment adds timing credit to every legal return, including balanced pairs.

Use 96 fixed independent-of-archive dice sequences shared by all options. Credit starting cards only at the return site. A roll pays all matching tiles together, preserving simultaneous wood and brick or ore and wheat. Check the first four own turns in seat order, weighted 15%, 33%, 32%, 20%. Choose the strongest funded route on each path and turn among a city (1), one paid road plus settlement (0.90) and development card (0.38). Reserve the recipe before counting integer bank exports at either site's best rates. Give 82% credit to a bank-funded build and full credit for direct payment. For incomplete builds use 0.45 divided by one plus scarcity-weighted missing cards, before exports. Add a quarter of the resulting expected value to the incumbent score.

Shortage weights use island mean pips plus two divided by each resource's pips plus two, clipped to 0.7–1.5. Multiply by one plus 0.15 per visible rival without that production and divide by one plus 0.15 per rival with over four pips. Some rivals have yet to choose a return site. These are rough proxies for import competition and potential suppliers. No later sites or trades inform the choice.

## Matched material check

For each historical prefix, choose the incumbent and challenger return sites, then apply the actual first 16 rolls only for scoring. At each own turn, ask whether accumulated startup cards and production could pay a city or one-road expansion. No earlier purchases are deducted. The average of these four indicators weights turns equally. Final-turn direct reach excludes the bank. Bootstrap 5,000 paired draws over entire games, preserving all four seats. Differences and approximate 95% intervals are in percentage points except for pips.

| Measure | V2.2 | Draft | Difference | Interval |
|---|---:|---:|---:|---:|
| Mean reach across four turns | 27.82% | 29.13% | +1.31 | +0.57 to +2.08 |
| Fourth-turn reach | 65.03% | 66.50% | +1.47 | 0 to +2.94 |
| Direct fourth-turn reach | 40.85% | 42.65% | +1.80 | +0.33 to +3.27 |
| City | 43.79% | 46.08% | +2.29 | +0.98 to +3.76 |
| Expansion | 33.01% | 32.52% | −0.49 | −1.96 to +0.82 |
| Development card | 83.99% | 85.78% | +1.80 | +0.33 to +3.27 |
| Bank required for reach | 24.18% | 23.86% | −0.33 | −1.96 to +1.31 |
| Pips | 20.219 | 20.067 | −0.152 | −0.204 to −0.101 |

Draft changed at least one choice in 70 games. V3open changed 10 returns in 612 opportunities with 27.70% mean reach. Setting the new shortage weights to one changed five choices relative to Draft and yielded 29.17% mean reach. Most movement comes from timing. The 20 separate V2.2 prefixes reproduced all recorded return choices under the incumbent. Draft changed five and raised mean reach from 28.75% to 33.75%, with fourth-turn reach unchanged at 70%. Scoring on the 612 prefixes took roughly 20 ms median and 76 ms p95 without the ablation on the local machine.

Each seat comparison starts from the historical prefix independently. Counterfactual pairs need not be jointly legal. Nominal material reach omits robber blocks, sevens, thefts, earlier spending, bank shortages, rivals taking a route, player trades, and income from completed builds. Timing credit may double-count the incumbent's preferences. These exploratory intervals describe archived games, with no correction for multiple metrics. Check actual conversion, expansion races and longer-term production in matched unseen games before promotion.

## Reproduction

With the patched Catanatron engine and replay archives available, run

```sh
export PYTHONPATH="$PWD/.local/ladder/engine/catanatron:$PWD"
.venv/bin/python -m unittest tests.test_v3draft
.venv/bin/python -m evaluations.goal_v3draft_audit
```

Mean rows are V2.2, Draft, V3open and Draft with uniform shortage weights. Columns follow the results table plus indicators for disagreement with V2.2 and with Draft. The CLI includes the ablation in its timing.
