# Independent panel 2 audit

**Keep Auction V2.2.** The strongest screen result, V3expand, gained three wins on 128 boards. Its exact paired p was .25 and the board bootstrap interval was [0, +4.69] percentage points before selection across seven policies. All seven intervals included zero. This screen supports testing delayed purchases on independent boards.

## Record integrity

All seven serial `python -m evaluations.v3_integrity .local/v3/panel2/$name --replay 1` checks passed against the completed `fd50d73` ledgers. The audit used the later CLI argument fix. Shared raw records, regenerated board hashes, action tallies and first differences agreed. No rival acted differently before the hero and no failure journal was flagged. There were 1,024 distinct arm runs on 128 seeds starting at 131005000. All seven samples chose 131005001, where every trace agreed. This checks one distinct trajectory. Verification of changed outcomes requires separate flip replay.

Each opponent field has 32 boards. Wins below are absolute counts. Changes count boards with any action difference. Latencies are pooled hero milliseconds.

| Policy | Normal | Mixed | Resistant | Novel | Wins | Gained/lost | Changes | p50 / p95 / p99 / max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| V2.2 | 13 | 11 | 15 | 8 | 47 | — | — | 6.88 / 32.57 / 90.95 / 406.54 |
| Draft | 11 | 12 | 13 | 9 | 45 | 3/5 | 19 | 7.00 / 32.25 / 92.89 / 408.95 |
| Yield site | 14 | 11 | 13 | 8 | 46 | 2/3 | 8 | 6.87 / 32.45 / 89.01 / 415.55 |
| Builder | 12 | 12 | 11 | 9 | 44 | 5/8 | 27 | 6.98 / 32.73 / 91.21 / 446.06 |
| Select | 11 | 10 | 14 | 8 | 43 | 8/12 | 116 | 6.90 / 31.45 / 89.27 / 389.66 |
| Expand | 15 | 11 | 15 | 9 | 50 | 3/0 | 8 | 6.96 / 32.37 / 90.96 / 410.24 |
| Expand2 | 13 | 11 | 15 | 9 | 48 | 1/0 | 5 | 6.94 / 32.34 / 88.84 / 401.16 |
| Patient | 14 | 11 | 15 | 9 | 49 | 2/0 | 3 | 6.98 / 32.70 / 91.00 / 408.35 |

No recorded early exits, partial searches, missing pairs, fallbacks or over-budget calls across seats. Every hero p99 was below the 115.95 ms comparison limit. This historical monitor predates the explicit per-call fallback union. Offline timings exclude live network delays.

## Which actions changed

- Draft changed only the return settlement and yield site changed only the first city location. Builder's first differences exactly matched their disjoint union. A further city choice changed on one draft trajectory without changing the hero win flag. Builder minus Draft minus Yield plus V2.2 was zero on every board. This sparse overlap provides little evidence about possible interactions elsewhere.
- Relative to Builder, Select first changed 113 original one-for-two proposals, with 111 replacement proposals and two turn ends. It gained four wins and lost five. The paired difference was −0.78 pp [−5.47, +3.91] using 10,000 resampled boards with seed 180. Its apparent recovery against Resistant coincided with losses elsewhere.
- Expand and Expand2 only replaced their intended first and second development purchases respectively with ending the turn. There were no immediate builds at first divergence. Patient changed three first-turn purchases and reproduced Expand's complete traces on those boards. Both Patient gains, 131005047 and 131005051, are also Expand gains. Expand gained one more on 131005064. Expand2's only gain was 131005108. All three variants shared the same controls, and the apparent six gains reduce to four distinct boards. Expand's gains came entirely in seats zero and three.

The clean next comparison is a frozen first-draw pause against the same control on independent balanced boards. Measure how often the pause fires, the next funded project and losses to delay. Keep the other draw windows separate. Rare interventions and reused winners make tuning the threshold against these flips particularly unreliable.
