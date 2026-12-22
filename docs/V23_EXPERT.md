# V23 Expert validation

The candidate is `bots.v23.TradeExpert`. The reference is the Expert class imported by the offline engine. Neither the public game nor the two policies were modified for validation.

## What Expert actually searches

The active player can compare an outgoing offer against builds or passing at four to seven actual points. Search cannot introduce an unpriced offer. Responses and confirmations go directly through the trade evaluator. Simulated replies inside both Experts still use the existing Normal policy, so the candidate does not fully anticipate how other V23 players negotiate.

## Controlled games

Each four-player board has two seats per policy. Each bot plays for itself. Swap both pairs of seats on a second run with the same board, starting order and dice stream. Steals and draws can diverge after different moves. A sweep means that one policy won both games on that board. The sign test compares sweeps and excludes splits. The approximate 95% intervals resample complete boards 5,000 times. They describe sampling uncertainty over boards, excluding uncertainty from machine load and changes in the opponent population.

The timed comparison uses the published 1.25 second soft budget, two rounds and at most ten sampled worlds per search. The fixed comparison removes the clock and requests three worlds per search. It uses different seeds, so differences between batches cannot be attributed solely to timing. Both tests compare to published Expert. The mode comparison instead gives both sides V23 pricing to isolate the value of the extra search.

## Timing and decisions

In the timed comparison against published Expert, V23 changed the initial action on 24 of 291 searches. Published Expert changed 24 of 299. V23 had fewer than two complete samples in 26 searches versus 19 for published Expert, forcing fallback. The search median was about 1.25 seconds for both. The V23 maximum was 1.40 seconds because a running step can finish after the deadline.

During negotiation, V23 median decision time was 1.21 ms and its 95th percentile was 24.44 ms. Published Expert took 0.73 ms and 2.62 ms respectively. These figures cover 3,920 negotiation responses or resolutions per side. They exclude originating offers. The measurements come from concurrent Python games on one machine. They do not predict browser latency.

V23 confirmed 503 outgoing trades and published Expert confirmed 558. Removing the net receipts would have left a negative card count at a subsequent same-turn purchase in 209 and 214 cases respectively. The proportion increased (41.6% versus 38.4%), but the purchase count per roll did not (13.6% versus 13.9%). This accounting check holds later actions fixed and cannot establish that an individual deal was beneficial.

## Replay and hidden information

Both Expert policies faced the same 614 historical bot decisions across four completed saves, including 121 offers. Each decision was repeated after reversing the hidden development deck and, where possible, swapping rival resources while retaining public totals and trade obligations. A swap was possible in 613 positions. These probes test direct dependence on hidden inputs. They do not require the alternate allocation to be compatible with all historical evidence.

All 2,456 outputs were legal. No choice or search metadata changed under the hidden-input probe. Each policy invoked search on 16 original positions at a fixed two-world budget. The policies agreed on all 121 recorded offer positions. They disagreed on 16 other decisions, including six counter prices, four counters changed to rejections, three confirmations changed to cancellations, two rejections changed to counters and one acceptance changed to a counter. None of the three historical confirmations was followed by a purchase that turn. Earlier [continuation tests](V23_TRADES.md) suggest those cancellations can still be costly. The replay follows the original log, not a simulated alternate history.

## Results

| Opponent and search setting | V23 Expert wins | Approximate interval | Sweeps for / split / against | Two-sided p |
|---|---:|---:|---:|---:|
| Published Expert, timed | 26/48 | 41.7–66.7% | 6 / 14 / 4 | .754 |
| Published Expert, three worlds | 19/40 | 35.0–60.0% | 3 / 13 / 4 | 1.000 |
| V23 Normal, timed | 27/48 | 50.0–62.5% | 3 / 21 / 0 | .250 |

The three-world run completed all requested samples in 206 candidate and 214 reference searches. In the mode comparison, Expert changed its first choice in only 12 of 259 searches. In 71 searches it completed fewer than two paired samples. Only three boards separated the modes. No Normal sweeps were observed, which limits the bootstrap's ability to represent downside risk. Prefer the exact sign test when interpreting this small result.

The timed Expert result is encouraging but inconclusive. Keep the published Expert until a larger independent test supports switching. Investigate the slowest negotiation decisions and compare simulated trade responses using V23 pricing before increasing the search budget.

## Reproduction

Use the project virtual environment. The three runs overlapped with other work. Timed results depend on machine load. Each digit below is the number of candidate wins on successive boards starting at the indicated seed.

- 73400000 — `211121112110012221100111`
- 73500000 — `01100111121221101111`
- 73600000 — `111112121112111111111111`

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD:$PWD/.upstream/catanatron"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir -p .local/expert23
python -m evaluations.v23_trades --expert --start 73400000 --boards 24 --workers 7 > .local/expert23/timed.jsonl
python -m evaluations.v23_trades --expert --worlds 3 --start 73500000 --boards 20 --workers 3 > .local/expert23/fixed.jsonl
python -m evaluations.v23_trades --expert --compare-modes --start 73600000 --boards 24 --workers 6 > .local/expert23/modes.jsonl
for name in timed fixed modes; do python -m evaluations.v23_trades --report ".local/expert23/$name.jsonl"; done
python -m unittest tests.test_v23_expert tests.test_v23_arena
```

For local replay audits, run `python -m evaluations.v23_expert_replay --worlds 2 SAVE.json` with one or more distinct finished offline saves. No private saves are committed.
