# Learning across games

A replay can tell you which move won more simulated futures in one position. The learner asks whether that finding holds across different boards and whether changing the bot improves its chances of winning a whole game.

The first decision family is a live trade versus an immediately affordable development card. The bot learns separate preferences for bank and player trades. It distinguishes a trade that spends the resources required for development from one that leaves the purchase available, and tracks whether the seat and a rival are close in played Knights. The learner can keep the trade in one situation and switch to development in another. Opening moves, robber placement and the other decision families still use the existing bot logic.

After setup, run one of these commands from the project root:

```sh
./learn.sh                     # one round, resuming the local history
./learn.sh --rounds 3          # three successive training rounds
./learn.sh --continuous        # run in this terminal until interrupted
```

Each round plays new games using the previous experimental policy. On eligible turns it records the trade and the alternative purchase. For each type of decision it samples at most one turn per board, then plays both choices to ten points with the same plausible hidden hands, future dice, and opponent styles. Both wins and losses go into the local training history. A new round can learn a preference, strengthen the evidence for it, or reverse it.

Running `./self-review.sh` also saves eligible comparisons from its frozen v_17 self-play screens. The learner uses all matching screens, including losses. Selecting only the most surprising verification results would bias it toward changing the bot. Re-running a report cannot give the same board extra weight. To include a public self-play JSON report from an earlier run, pass `--review-report PATH` to `./learn.sh`. Personal practice saves and bookmark notes are separate.

## How a learned policy reaches the table

First the learner looks for a positive paired win difference across at least eight boards in the same context, with a positive lower bootstrap bound. That creates a candidate. Then it plays at least 360 untouched boards in matched seats against different opponent lineups. Promotion requires positive whole-game win differences with positive lower bounds against both frozen v_17 and the current practice champion, completed games, and fast decisions. An additional paired test against the champion spends a decreasing error budget across rounds. A failed candidate can continue generating training data. A promoted policy becomes available under **Replay round N** the next time you start the local server. Its round number stays fixed for saved games.

Round data lives under `.local/replay-learning/`. The move comparisons are in each round’s `training.json`; its learned rules, board counts and whole-game outcomes are in `result.json`. Training runs while the command is active. Offline browser games continue to work independently. Edit [the trade contexts and seat policy](../replay_learning.py) to change what the bot can learn, or [the learner](../eval_replay_learning.py) to change the experiment.
