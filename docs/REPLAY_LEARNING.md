# Learning across games

A replay can tell you which move won more simulated futures in one position. The learner asks whether that finding holds across different boards and whether changing the bot improves its chances of winning a whole game.

The first decision family is a live trade versus an immediately affordable development card. The bot learns separate preferences for bank and player trades. It distinguishes a trade that spends the resources required for development from one that leaves the purchase available, and tracks whether the seat and a rival are close in played Knights. The learner can keep the trade in one situation and switch to development in another.

The learner also compares a paid road with an affordable settlement when the [road and site experiment](PLAN_OUTCOMES.md) proposes a change. It learns separately for an immediate road award, new site access and a simple extension. The old trade keys and stored champion rules remain valid. On the 17 changed decisions from the independent 927000 study, the existing fitting procedure selected no expansion rules. Settling first averaged −5 percentage points across ten award boards. The other groups had only four and three boards, below the eight-board minimum. Those diagnostic results were kept separate from local training history. Opening moves and robber placement still use existing policies.

After setup, run one of these commands from the project root:

```sh
./learn.sh                     # one round, resuming the local history
./learn.sh --rounds 3          # three successive training rounds
./learn.sh --continuous        # run in this terminal until interrupted
```

Each round plays new games using the previous experimental policy. On eligible turns it records the proposed move and the alternative purchase. For each type of decision it samples at most one turn per board, then plays both choices to ten points with the same plausible hidden hands, future dice, and opponent styles. Both wins and losses go into the local training history. A new round can learn a preference, strengthen the evidence for it, or reverse it.

Running `./self-review.sh` also saves eligible comparisons from its frozen v_17 self-play screens. The learner uses all matching screens, including losses. Selecting only the most surprising verification results would bias it toward changing the bot. Re-running a report cannot give the same board extra weight. To include a public self-play JSON report from an earlier run, pass `--review-report PATH` to `./learn.sh`. Personal practice saves and bookmark notes are separate.

## How a learned policy reaches the table

First the learner looks for a positive paired win difference across at least eight boards in the same context, with a positive lower bootstrap bound. That creates a candidate. Then it plays at least 360 untouched boards in matched seats against different opponent lineups. Promotion requires positive whole-game win differences with positive lower bounds against both frozen v_17 and the current practice champion, completed games, and fast decisions. An additional paired test against the champion spends a decreasing error budget across rounds. A failed candidate can continue generating training data. A promoted policy becomes available under **Replay round N** the next time you start the local server. Its round number stays fixed for saved games.

Round data lives under `.local/replay-learning/`. The move comparisons are in each round’s `training.json`; its learned rules, board counts and whole-game outcomes are in `result.json`. Training runs while the command is active. Offline browser games continue to work independently. Edit [the trade contexts and seat policy](../bots/replay_learning.py) to change what the bot can learn, or [the learner](../evaluations/eval_replay_learning.py) to change the experiment.

## First four rounds

We ran 32 source games per round. The first two rounds used four paired futures per sampled position. Rounds three and four used six and incorporated ten eligible screens from the prior public self-play reports. Across 128 new games the learner sampled 560 positions and played 5,648 new continuations. The first two rounds retained the frozen policy.

In round three, the learner favored buying development when a player offer would spend the resources needed for the draw outside a close Army race. For example, on board 10300000, move 180, Red had exactly one of each resource. v_17 offered ore for wood and brick. The learned bot bought development. Across 360 independent whole games the candidate won 106 and v_17 won 104, a paired difference of +0.56 percentage points (95% interval −1.67 to +2.78). All 1,080 candidate and reference games finished. The candidate stayed experimental.

Round four played its source games using that learned preference. After replaying another 154 decisions it dropped the player-offer rule and favored buying development before a bank or port trade that would give up the draw during a close Army race. It won 104 of 360 new boards versus v_17’s 101, a paired difference of +0.83 percentage points (95% interval −0.28 to +2.22). The switch gained four wins and lost one. All 1,080 games finished and the 95th-percentile decision took at most 7.6 ms. Neither challenger earned promotion.

To reproduce this sequence in a fresh checkout after setup, create the first two rounds, run the two public self-reviews in [the replay study](SELF_REVIEW.md#try-the-experiment), then run the last two rounds:

```sh
./learn.sh --rounds 2 --games 32 --worlds 4
# Run the two self-review commands from the linked study here.
./learn.sh --rounds 2 --games 32 --worlds 6
```
