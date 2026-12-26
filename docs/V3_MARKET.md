# V3 selective retries

**Keep experimental.** In separate public archives, an exception based on earlier behavior kept two of three historical deals while retaining 39 of 164 qualifying proposals. The sample is too sparse to establish a win improvement. No games were played in this audit.

## Decision rule

Start with V2.2’s city-safe bid. Intervene only when it offers one card for two and every rival explicitly rejected a strictly better price on this turn, with no intervening stock evidence. Use the [same refusal checks](V3_RETRY.md), including resetting on acceptance, counteroffers, builds, banking and turn boundaries.

Keep the bid if **one individual supplier** meets both requirements.

- Its estimated probability of accepting one-for-two terms reaches three times the price-specific population rate. The [anonymous response estimate](V3_ADAPT.md) shrinks earlier replies in this game toward the frozen rate of 23 acceptances in 3,792 responses. This makes a single earlier acceptance informative. Later refusals dilute that evidence.
- At least one quarter of that supplier’s current public hand samples contain the complete requested bundle. Cards split across suppliers cannot qualify.

Otherwise remove similarly refused premium prices without such a supplier and apply the adaptive ranking to the remaining original shortlist. Preserve the offer cap, city guard, fallback for missing or stale samples and proven wins. Responses and confirmations stay under V2.2. No bot identity or cross-game state is used.

## Recorded outcomes

Evaluate the exception on historical original proposals. Freeze the decision from the proposer’s filtered event prefix before attaching later acceptances, executions and linked counters. The first row is a retrospective sample distinct from all V2.2 games, the earlier ranked supplier study and the 42 elite response-model games. It includes four-player, completed, departure-free public archives across competition, live2 opponents and live2 leader caches. These games predate the training data and were available in earlier research. They test transfer across archives, not future performance. The second row revisits the V2.2 cases that motivated the exception.

| Archive | Qualifying proposals | Kept | Offers with direct acceptance kept | Direct deals kept | Offers with counters kept |
| --- | ---: | ---: | ---: | ---: | ---: |
| 181 other games, all proposers | 164 | 39 | 3 / 5 | 2 / 3 | 0 / 5 |
| 20 V2.2 games, our proposals | 401 | 56 | 7 / 8 | 7 / 8 | 0 / 8 |

None of the linked counters closed. No hand inference failed. Each direct close netted the proposer one extra resource card. In the separate sample, historical direct closes per 100 proposals were 1.83 overall, 5.13 among retained prices and 0.80 among removed prices. A strict retry filter removes all 164 prices. Keeping exceptional suppliers preserved two net cards there. These counts do not value the resource types or predict whether a replacement bid would do better. A historical proposer may have a different bidding policy. A qualifying price need not have survived V2.2’s own checks.

Sorted game IDs joined by newlines without a trailing newline give SHA-256 digests `371c8fb683a8d2383ad6ffd9923562300efe3b4c09cbe6ac5e224bc2f3a424af` and `14975df711e60baa2a7a770a10f4125417b8191d6d54bbe52a3eee5a9776338e` respectively.

## Cost and action changes

Take up to four targeted archived Sites prompts per board on local V2 stress seeds 96230030–96230059. Reconstruct each filtered bidding menu and rotate which policy ranks first. These are archived engineering checks, with no outcome labels. They share a prior archive with other research. Measure just the ranking hook, excluding menu construction, public observation and any subsequent actions.

| Policy | Changed vs V2.2 on 108 prompts | No replacement proposal | Median / p95 / p99 / max ms |
| --- | ---: | ---: | --- |
| V2.2 | 0 | 0 | 0.013 / 0.032 / 0.103 / 0.181 |
| v3retry | 108 | 10 | 0.074 / 0.122 / 0.165 / 0.597 |
| v3adapt | 22 | 0 | 0.297 / 0.968 / 9.355 / 16.853 |
| v3market | 67 | 6 | 0.402 / 1.155 / 1.653 / 1.969 |

The selective bidder matched the strict filter on 54 prompts. Most interventions substituted a different offer, so skipping a poor price rarely implies a saved network round trip. Future full-game comparisons should measure proposals per completed deal, actual card returns, turn latency and wins. A single timing run under concurrent load cannot establish a speed advantage.

## Reproduce

Use the [pinned environment](OPENHEX.md) and the original local replay caches.

```sh
python -m evaluations.goal_v3market_audit
python -m evaluations.goal_v3market_audit --diagnostic
python -m evaluations.goal_v3market_audit --benchmark
python -m unittest tests.test_v3market tests.test_v3retry tests.test_v3adapt tests.test_v3trade tests.test_v2bargain tests.test_v2win tests.test_v2threat tests.test_rfinish
```
