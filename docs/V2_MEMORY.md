# Incremental hand evidence for Auction V2 Core and Sites

The standalone [prototype](../evaluations/v2memory.py) reduces repeated work when the OpenHex adapter recreates the bot on every prompt. Core, Sites and the offline policies are unchanged. For a local evaluation, assign `seat.policy = CachedCore()` or `seat.policy = CachedSites()` from `evaluations.v2memory` once per seat. Each factory owns one observer cache and returns a fresh actor for every call. Keep each instance on one sequential game stream.

## What is cached

Core reconstructs the hidden resource distribution from the filtered OpenHex event stream. It also runs the generic hand sampler through the full projected action history for Knight evidence and trade preferences. Rejection evidence depends on the sampler's state at the moment of rejection. Replacing those samples with today's inferred hands would change the policy.

The prototype keeps the sampler and its RNG private, checks the complete projected prefix, and advances only new records. A different observer, turn order, terrain object, shorter history or changed record forces a rebuild. A theft report can replace the previous robber move even when the record count stays constant. The adapter uses immutable action payloads and stable terrain per seat.

The decision receives a separate copy of the evidence with the current public hand distribution substituted. Discard choices and other policy operations cannot advance the cached sampler. Switching colors detaches the previous seat's cache before constructing an actor. Insufficient evidence clears stored history and yields the usual fallback. Reconstructing the public distribution, validating the prefix and projecting the board still take time proportional to history length.

## Original Core replay on R24

The sample covers the first eight R24 games, one per seat and field combination, plus seed 2710084. It includes both of Core's slowest archived games. A single worker ran the local reference engine with matched randomness. Each prompt presented identical filtered events and state to two seats with separate mutable state. Their evaluation order alternated to distribute shared terrain cache effects. The harness requires equal outgoing action payloads and cumulative search statistics at every prompt. Only one response advances the engine.

All 2,682 hero prompts matched across 8,235 total actions. Each game reproduced the archived Core winner and action count. The incremental sampler processed 8,518 records and avoided replaying 1,251,260 previous records. It initialized once per game.

| Time in Seat.decide | Core | Cached Core |
| --- | ---: | ---: |
| Total | 53.853 s | 31.488 s |
| Median | 15.62 ms | 7.13 ms |
| Pooled p95 | 48.66 ms | 31.13 ms |
| Maximum | 262.67 ms | 323.62 ms |

Total time fell 41.5% and pooled p95 fell 36.0%. Every board used less total decision time. The higher single maximum rules out a claim of consistently lower worst-case latency. These timings include local projection and policy work and exclude network and response waits. Wall-clock search budgets can still produce differences under heavy load. This experiment addresses runtime only.

Two additional runs of the previously slowest seed, 2710006, matched all 363 prompts each time. Core took 7.47, 7.25 and 7.17 seconds across the initial run and repeats. Cached Core took 3.96, 3.81 and 3.79 seconds. The repeated runs are excluded from the nine-game summary.

## Core and Sites on R25 and separate transfer boards

The paired harness now also checks the pending robbery target. All 7,297 prompts across 20 paired runs matched in action, pending target and cumulative search statistics. All 12 archived runs reproduced their policy's recorded R25 winner and action count. Sites covered every seat against both Normal and Mixed. The smaller Core sample covered all seats with two games per field. Both policies then used the same four new transfer seeds, each with one Auction, one Dealer and one Skeptic in seeded order. These are 12 distinct boards. The two policies need only match their own uncached reference.

| Policy and sample | Games | Prompts | Total seconds before → after | Reduction | Median ms | Pooled p95 ms | Peak ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sites, R25 | 8 | 2,382 | 73.01 → 40.97 | 43.9% | 23.31 → 10.54 | 83.47 → 50.38 | 309.82 → 318.01 |
| Sites, transfer | 4 | 1,838 | 69.16 → 34.06 | 50.7% | 31.38 → 13.18 | 97.78 → 52.10 | 305.88 → 370.05 |
| Core, R25 | 4 | 1,228 | 29.97 → 16.42 | 45.2% | 17.91 → 7.95 | 65.46 → 43.32 | 183.52 → 375.29 |
| Core, transfer | 4 | 1,849 | 61.07 → 29.10 | 52.3% | 28.32 → 11.21 | 76.09 → 43.62 | 386.78 → 285.24 |

Every paired run took less total decision time with the cache. Peak latency increased in three of the four groups. The batches ran sequentially with varying background load, so compare each policy only within its pair. The transfer field generated longer trade histories, where avoiding repeated evidence sampling was especially valuable. These local timing results do not predict hosted win rates or guarantee equal behavior if a search reaches its time limit.

## Reproduction

Use the project's local Python environment with the pinned OpenHex engine on the import path. The benchmark temporarily substitutes a checking seat in its own process. Run it separately from other simulations in the same interpreter.

```sh
python -m evaluations.v2memory 2710000 2710001 2710002 2710003 2710004 2710005 2710006 2710007 2710084
python -m evaluations.v2memory 2710006 2710006
python -m evaluations.v2memory --policy sites 2810000 2810001 2810002 2810003 2810004 2810005 2810006 2810007
python -m evaluations.v2memory --policy core 2810000 2810001 2810006 2810007
python -m evaluations.v2memory --policy sites 91004000 91004001 91004002 91004003
python -m evaluations.v2memory --policy core 91004000 91004001 91004002 91004003
python -m unittest tests.test_v2memory tests.test_v2integration tests.test_goal_inference tests.test_hexbridge
```

Each line gives seed, winner, total actions, initializations, records replayed, records reused, hero prompts, baseline milliseconds and cached milliseconds. The tests cover same-length theft corrections, rewrites below an unchanged tail, log truncation, observer and board changes, missing events, unknown cards, RNG state and mutation isolation. Further checks swap rival placeholder resources, change filtered events while keeping projected records fixed and verify that Sites retains its distinct opening choice. The prototype reproduces Core's three observation hooks explicitly. Future changes to those hooks require a fresh equivalence check before adopting the cache.
