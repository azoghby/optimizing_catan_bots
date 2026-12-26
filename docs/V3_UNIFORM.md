# Separating supplier feasibility from response learning

**Skip a large four-arm trial for now.** On 200 historical premium bid prompts, replacing binary hand support with fractional weights changed four bids with a fixed price prior and two with response learning. None of those six differences changed the quantities exchanged. In contrast, learning from earlier replies changed 30 or 32 bids at fixed feasibility, including 12 changes of price ratio in each comparison. The higher-coverage full-game comparison is `v3adaptpop` versus `v3adapt`.

## Fixed cells

This implements the [proposed 2×2 screen](V3_ADAPT_SCREEN.md). Both new policies require the complete request in at least one sampled hand from one supplier. Each supporting supplier gets weight one. The frozen alternatives weight a supplier by the fraction of samples supporting the request. All four use the [same price prior and response formula](V3_ADAPT.md), take the best supported supplier and leave V2.2’s city guard, offer cap, eight-point fallback and winning checks intact.

| Supplier weight | Population only | With earlier replies |
| --- | --- | --- |
| Binary, any complete hand | `v3uniform` | `v3uniformadapt` |
| Fraction of complete hands | `v3adaptpop` | `v3adapt` |

All four policies receive the same public hand samples and shortlist. For a fixed set of feasible suppliers, the binary prior gives all bids with the same price ratio the same multiplier. The updated version still distinguishes which supplier can deliver a particular resource. All policies require joint stock. This experiment tests the incremental value of the fraction after that requirement.

## Action coverage

From each of 200 V2 stress traces, seeds 96230000–96230199, take the first original Sites offer from turn 20 onward giving one card and requesting two. Restore only the filtered prompt. Construct V2.2’s menu once and rotate the order of the five rank calls. All 200 menus produced a choice in every arm. The digest of indices, prompt numbers and selected terms is `58e524ed7048cce2de5478adb3d7034f71ee8255be2c51112dbb7875ff60b174`.

| Ranker | Different from V2.2 | 1 for 2 | 1 for 1 | 2 for 1 | 3 for 2 | Median ranking ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V2.2 | 0 | 200 | 0 | 0 | 0 | 0.007 |
| v3uniform | 54 | 146 | 48 | 6 | 0 | 0.160 |
| v3adaptpop | 58 | 146 | 48 | 6 | 0 | 0.141 |
| v3uniformadapt | 64 | 156 | 39 | 4 | 1 | 0.450 |
| v3adapt | 65 | 156 | 39 | 4 | 1 | 0.443 |

Only 47 shortlists contained a request that a particular seat could pay in some but not all sampled hands. The fractional weight changed 4/47 (8.5%) and 2/47 (4.3%) of those menus. It changed zero actions in the remaining 153, as expected. This is a useful check on isolation. Wall-clock observations cover ranking only and reflect concurrent load.

This sample deliberately selects premium bids from an older policy. It cannot estimate action frequency later in a game, actual acceptance or win rates. A useful follow-up would select later positions with uncertain thefts, multiple feasible sellers and distinct public reply histories. Compare board-level wins on a fresh unfiltered sample only if the broader decision frequency merits the cost. No ranked or offline policy changed.

## Reproduce

Use the [pinned environment](OPENHEX.md) and original stress traces. The audit evaluates the rank hook only and plays no games.

```sh
python -m evaluations.goal_v3uniform_audit
python -m unittest tests.test_v3uniform tests.test_v3adapt tests.test_v3market
```
