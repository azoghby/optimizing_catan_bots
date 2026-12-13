# Recorded decisions with frozen v_17

The existing [expert exam](EXPERT_EXAM.md) found seven exact settlement matches and six exact road matches across two reconstructed openings. Those totals equal the published v_11 counts. One fewer road matched in the final and one more matched in the sheep-port game. The results do not establish a change in playing strength.

| Recording | Settlement picks matching the player | Settlement matches | Road matches |
| --- | --- | ---: | ---: |
| 2025 World Championship final | 1, 3, 5, 7 | 4/8 | 1/8 |
| Sheep-port game | 1, 5, 6 | 3/8 | 5/8 |

The [exam script](../evaluations/eval_expert_exam.py) executes each recorded choice before asking the next question. Each road prediction therefore starts from the recorded settlement even when the bot picked another location. Choices on a single board are dependent. The two recordings were already known to the project. The script's “held out” label refers to the original v_11 study.

## Other observations from the sheep-port recording

- The port remained available in the single alternate draft where bots made the four intervening picks.
- The isolated city-site scoring check ranked the filmed 4/5/8 location first, 21.442 versus 21.325 for 9/10. These are internal scores, not win probabilities.
- The bot opened with two sheep for one wheat. The player tried one wood and then one sheep for one wheat. The bot declined Red's reconstructed counteroffer, which the player confirmed.
- When the script forced the recorded deal, the bot ended the turn. The player eventually exchanged two sheep for ore after another offer. The reconstruction omits unfilled wildcard offers, so this sequence is only partially comparable.

These observations identify disagreements for independent review. No alternative futures were simulated in this run. The earlier v_11 rollout results cannot be attributed to v_17. For a new assessment, reserve whole unseen games and have reviewers score the acceptability of anonymized alternatives before revealing the human choice or eventual winner.

## Reproduce

Run from the configured repository root with full Git history. This run used Python 3.12.15, repository revision `25338e8` and frozen tag `v_17` at `4e86ce18a02f9231e68b5af50521b1aaf8fa54f8`.

```sh
PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron" .venv/bin/python -m evaluations.eval_expert_exam --policy v_17
```

Two repeat runs produced identical standard output with SHA-256 `fb5087c7baf6b2a36d8250e7e008e59e3c265e8f6320695ccb7c9e0be946da80`. Repetition checks reproducibility and adds no independent examples.
