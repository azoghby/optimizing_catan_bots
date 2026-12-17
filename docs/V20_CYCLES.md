# Improving v20 through self-play

Only the 20.5 performance change shipped in Fast mode. The other candidates remain offline experiments. The saved-game format is unchanged.

| Candidate | Change | Comparison |
| --- | --- | --- |
| 20.1 opening | Rerank the top five draft sites with a model learned from 2,126 archived simulator games, controlling for seat and board. | Fast |
| 20.2 closing | Before Expert's normal search, look for a legal win this turn from eight points. Explore up to five actions and 128 nodes. | Expert |
| 20.3 tactical | Give Fast the same finishing check with a 100 ms target, skipping speculative rollouts. | Fast |
| 20.4 gated | Keep the finishing check and learn when a full Expert search is worth following. | Expert |
| 20.5 optimized | Copy only mutable board state during hypothetical builds. | Fast action by action |

20.1 uses correlations between opening choices and eventual winners. A change in draft strategy can alter all later placements. Evaluate this with whole games. Refit with `python -m bots.v20_1` after restoring the training archive.

20.2 and 20.3 check legal builds, bank conversions, road awards and development cards. The solver does not assume a particular steal or development draw. It recalculates after each move, which also works when restoring a save. The search budget can expire and the solver can miss wins. A different first move may just reorder a finish both bots would find.

## Repeat a cycle

Follow the [setup instructions](V20.md) and use fresh, nonoverlapping seed ranges. From the repository root, with the virtual environment active, run

```sh
export PYTHONHASHSEED=0
export PYTHONPATH="$PWD/.upstream/catanatron"
python -m evaluations.v20_disagreements --start 23000000 --boards 128 --workers 6
python -m evaluations.v20_fit .local/v20/forks-23000000.jsonl --holdout 48 --output .local/v20/gate-23000000.json
python -m evaluations.v20_cycle --start 23100000 --boards 192 --gate .local/v20/gate-23000000.json expert gated
python -m evaluations.v20_cycle --start 23200000 --boards 192 fast opening tactical
python -m evaluations.v20_cycle --start 23300000 --boards 192 expert closing combined
```

All four seats play Fast in the mining games. Expert reviews eligible decisions without a time limit. Whenever it would switch, both first moves play through to completion on four independently sampled hidden worlds with common dice within each pair. The original game continues with Fast. Decisions from the same game are correlated.

The gate estimates the difference in eventual wins from the proposed switch. Inputs are the two action types, own points and paired search scores. A ridge regression uses equal total weight per contributing game. At least 48 of 64 bootstrap fits resampling whole games must predict a positive difference. A partial search falls back to Fast. Each 20-game checkpoint is scored on the next training block before expanding the dataset. The final holdout stays separate. To extend training, pass multiple mining files in increasing seed order, reserving a new final holdout. Never feed whole-game evaluation boards into the trainer.

Whole-game trials rotate seats across regular, trade-style and mixed-strength tables. The report records changed games, wins gained and lost, timing and a one-sided paired sign test. The sign test is a screening heuristic across mixed tables. The retest list accounts for multiple challengers in one run. Require independent confirmation, inspect losses by lineup and check browser latency before deployment. No command automatically publishes a model.

## December 2026 screening

| Start seed | Challenger | Boards | Changed games | Gained | Lost | Challenger wins | Parent wins |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 21100000 | Opening | 192 | 54 | 6 | 8 | 65 | 67 |
| 21200000 | Closing | 96 | 15 | 0 | 1 | 22 | 23 |
| 21300000 | Tactical | 384 | 58 | 0 | 0 | 122 | 122 |
| 21500000 | Gated | 96 | 29 | 2 | 2 | 39 | 39 |

These trials have separate seed blocks. Compare each row only with its paired parent. One extra loss on 21200083 disappeared when replayed without a time limit. This is consistent with deadline variance. The timed loss remains in the table.

The solver also found 50 winning sequences among 1,087 late-game decisions on 32 Fast self-play boards beginning at 22120000. All replayed to a win. Only 16 began differently from Fast, and a different winning path can leave the result unchanged.

Mining began at 21000000. Across 128 self-play games and 55,828 moves, Expert checked 1,337 eligible decisions and disagreed with Fast 100 times. That produced 800 full-game continuations. The first 80 boards supplied 64 disagreements for fitting. On 36 disagreements from the remaining 48 boards, the gate accepted four switches. It earned 48 wins across 144 paired futures, compared with 46 for Fast and 43 for Expert. The whole-game tie above gives no basis for promotion. Early checkpoints were unstable, accepting zero switches at 20 and 40 training boards and 13 out of 18 at 60.

### Fast mode performance

Run `python -m evaluations.v20_speed --start 21402000 --boards 96 --workers 3` to repeat the confirmation. This alternates which bot acts first at each decision and stops at any action mismatch. Elapsed decision time includes machine load and excludes UI pauses.

| Environment | Start seed | Games | Matching decisions | Reduction in aggregate time |
| --- | ---: | ---: | ---: | ---: |
| Native pilot | 21401000 | 48 | 22,082 | 13.8% |
| Native confirmation | 21402000 | 96 | 41,204 | 14.4% |
| Chrome with Pyodide | 21403000 | 8 | 3,764 | 13.6% |

On the confirmation block, Fast averaged 3.68 ms per decision and Fast 20.5 averaged 3.15 ms. The savings varied by board. Only 60 of those 96 games ran faster overall. The browser sample measures the Python policy on the same game states and excludes animations, rendering and storage.
