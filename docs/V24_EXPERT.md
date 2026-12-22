# V24 Expert trial

V24 is opt-in. The default build still uses the published Expert and Normal classes. Run `python browser/build.py --adaptive` to produce a separate site in `.local/web/adaptive-ui/dist`. The experimental site keeps both existing mode keys and the Expert display name. Use a separate local origin for testing to keep offline caches and saved games independent.

## Decisions

- Each search branch installs nonrecursive V23 negotiators for all seats. Active proposals that the simulated policy generates, counters, responses and confirmations go through that policy. Ordinary builds and passes still use the existing fast approximation. The generic tree search can no longer substitute an unpriced synthetic proposal later in a branch.
- Expert spends up to 0.60 seconds on simple early choices, 1.12 seconds on ordinary decisions and 1.60 seconds when it has seven points, an opponent shows eight, or a trade is under consideration with someone at six or higher. These are soft limits that include generating the first move. A running step can overrun them.
- For longer timed searches, run two paired samples over one round before committing to two rounds. Attempt the deeper comparison only when the remaining time is at least twice the short search duration. Use the short comparison if fewer than two deep pairs finish. Never pool scores from different depths. If neither comparison finishes two pairs, retain the initial recommendation. Fixed sample runs bypass staging. Reported pair counts describe the selected comparison, excluding discarded work.
- Before declining a quiet exchange, estimate the change in the best affordable plan by the seat's next turn. Count the intervening rolls from turn order, up to four for the active seat. Include port ratios and current robber placement. The model assumes stable production and import availability, skips forecasts when a resource is out of stock and excludes intervening steals or builds. Credit at most 0.25 against the bot's own cost. Discard, Monopoly and rival finish risks remain separate.
- A bounded cache reuses Longest Road distances across equivalent public road networks. The key includes board graph, ownership, buildings, connectivity, current award and search limit. It stores no private cards or game instances.

## Validation method

Two bots per policy play independently. Each seed is run twice with the seats swapped and the same dice sequence. A sweep means one policy won both games. The sign test compares sweeps, excluding split boards. The Python runs overlapped with other work. They use distinct boards and different load levels. Differences between runs cannot be assigned to a single code change.

The initial timed and three-world trials preceded the road cache and staged search. The three-world run removed the time limit while preserving the candidate's depth selection. The revised candidate was tested on fresh boards under the normal clock.

## Offline checks

An isolated Pyodide 0.29.3 run in Node played seed 421 with four instances of each policy. The initial candidate completed at least two paired samples in one of nine searches. After caching and staged search it reached that threshold six times in nine searches, with the same winner and 356 moves. Published Expert completed enough samples once in eleven searches on a different 496-move trajectory. None switched actions. These are runtime checks, not estimates of playing strength or phone performance.

The original fixed-budget replay covered 614 logged bot negotiation decisions from four completed saves. Both policies produced legal outputs on the originals and on hidden-input probes. Reversing the deck in 614 positions and swapping rival resources in 613 changed no decisions or search metadata. The candidate disagreed with published Expert on 14 positions, including a rejection of the four-wood Monopoly bait. The replay follows recorded history and cannot measure the consequences of alternatives. The private saves are excluded.

The separate adaptive build created and restored both modes in Node Pyodide. Seed 422 finished in 486 actions with seven of eleven searches reaching two samples. The default archive still contains the unmodified engine entry point and excludes V23 and V24.

## Results and release decision

| Trial | Wins | V24 sweeps / splits / reference sweeps | Two-sided p |
|---|---:|---:|---:|
| Initial timed | 28/64 | 5 / 18 / 9 | .424 |
| Initial fixed three worlds | 14/32 | 1 / 12 / 3 | .625 |
| Revised timed | 28/48 | 6 / 16 / 2 | .289 |

Keep V24 in the trial build. The revised batch had only eight boards where one policy won both games. Its approximate 95% interval from resampling whole boards was 47.9% to 68.8%. In that batch, Expert changed its initial choice in 21 of 262 searches for V24 and 24 of 271 for the reference. V24 fell below two paired samples in 42 searches, compared with 54 for the reference. The slowest simulated negotiations still merit profiling in WebAssembly before increasing the clock or promoting the trial.

## Running the checks

Use the project virtual environment. The timed results depend on processor load. These commands evaluate the current code, including the optimizations. Use fresh board seeds for a new release decision. The initial trial numbers are recorded for context.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD:$PWD/.upstream/catanatron"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir -p .local/v24
python -m unittest discover -s tests -t .
python -m evaluations.v23_trades --adaptive --start 74200000 --boards 24 --workers 6 >.local/v24/revised.jsonl
python -m evaluations.v23_trades --report .local/v24/revised.jsonl
python -m evaluations.v23_trades --adaptive --start 74100000 --boards 16 --worlds 3 --workers 3 >.local/v24/fixed-check.jsonl
python -m evaluations.v23_trades --report .local/v24/fixed-check.jsonl
python browser/build.py --adaptive
```

The initial timed batch started at seed 74000000 and used seven workers. To check a completed local save, run `python -m evaluations.v23_expert_replay --adaptive SAVE.json`.

## 1,000-game validation at 46afe22

Keep published Expert live. Revised V24 won 499 games and published Expert won 501. This independent run excludes the exploratory trials above. Each policy controlled two independent seats per game. Each of 500 fresh boards ran twice with seats swapped and matched dice streams. All 1,000 expected seed and seat combinations were present exactly once.

V24 swept 88 boards, published Expert swept 89, and 323 split. The exact paired sign test gave p = 1.0. Resampling whole boards 5,000 times gave a 95% interval of 47.3% to 52.6% for V24's share of wins across its two seats. The earlier 28/48 result did not replicate.

| Metric | Published Expert | Revised V24 |
|---|---:|---:|
| Confirmed trades | 11,101 | 10,637 |
| Trades needed for a same-turn purchase | 4,666 | 4,672 |
| Share of confirmations | 42.0% | 43.9% |
| Such trades per 100 own rolls | 14.87 | 14.87 |
| Median search (ms) | 1,253 | 1,076 |
| 95th percentile search (ms) | 1,279 | 1,615 |
| 95th percentile negotiation (ms) | 2.88 | 13.50 |

The purchase measure removes net trade receipts while holding subsequent moves fixed. It cannot establish whether a different play would have been better. V24 traded less often while maintaining the same rate of trades funding purchases. Timing reflects local Python under load. Browser latency remains unmeasured here.

To repeat with the environment above, run the following commands. Timed decisions can vary with processor load.

```sh
python -m evaluations.v23_trades --adaptive --start 74300000 --boards 500 --workers 8 >.local/v24/repeat.jsonl
python -m evaluations.v23_trades --report .local/v24/repeat.jsonl
```
