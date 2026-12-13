# Learning from competing midgame choices

The experiment asks how often a seat reaches ten points after making a particular decision. A road toward a settlement, for example, can delay a development purchase or tie up the cards needed to finish the house. Each position pairs the actions available to the same player at the same time.

## Which positions count

The census covers four-player, ten-point games on the actor's post-roll turn at three through eight actual points. At least one paid build or development purchase must be legal. The normal v_16 decision must be one of the seven supported families. For each qualifying state the census records the source move, v_16 choice, and one representative each for settling, upgrading, buying development, building a road, offering a domestic exchange, using a port or bank, and ending the turn, where available. This includes turns on which v_16 and the original player agree. Forced discards, robber moves, trade responses and development-card plays have separate decision rules and are outside this experiment.

Build locations within an action family are ranked by their production, access to a new port, and hand readiness after payment. v_16's own representative is always retained. A proposed exchange uses v_16's terms if it opens negotiations, otherwise the generator can propose a one-for-one swap of a duplicate for a missing resource when it brings a build closer. There is at most one domestic offer per turn. Subsequent seats can accept, refuse or counter. The negotiation continues through to the end of the game.

## What the alternatives see

For each position, the simulator draws a joint set of rival resource hands conditional on the acting seat's evidence, public hand sizes and bank supply. It deals unseen development cards across rival hands and the deck, respecting played cards, the actor's private hand, and visible scores. The exact same sampled world, dice sequence and trading personalities are used for every alternative. Earlier private results unavailable to the actor are masked. Each branch forces one candidate action, then plays all seats to a winner with the reference strategy. Publicly consistent hands are approximations. Subsequent bot play also approximates how a human would respond.

## How the candidate learns

Each action has 22 Python features, including the action family, immediate production, resources left for a city or settlement, a new port's usable income, and interactions with the score race. Ridge regression fits the difference in eventual wins between actions in the same position. Each source board contributes equal training weight. A hash of the original board seed assigns complete boards to training or position validation. The candidate retains v_16's choice unless another action has a fitted advantage above 3.5 percentage points. A deterministic winning build selected by v_16 is protected. The margin is a tuning parameter. The score difference is an estimate from sampled games.

The release test reserves 360 separate boards starting at seed 787000. The learned player and frozen v_15 and v_16 each play the same seat on each board. Seats and table composition rotate. One table includes upstream Catanatron's independent WeightedRandom player alongside historical bots. The predeclared criteria are a positive lower bound on both paired 95% win differences, every game finishing and 95th-percentile decision time at most 50 ms.

## Source coverage

| Source | Boards or saves | Eligible decisions |
| --- | ---: | ---: |
| Frozen v_7 simulations | 800 | 51,069 |
| Frozen v_15 simulations | 1,279 | 77,311 |
| Mixed v_15 / v_11 simulations | 558 | 34,341 |
| Local practice database | 8 | 61 |
| Local test fixtures | 2 | 3 |
| Total | 2,647 | 162,785 |

Replaying 1,180,054 stored or reconstructed actions reproduced all 2,637 archived simulator winners. Of the eligible decisions, 147,047 matched the historical player's exact choice. In 51,628 positions the actor could pay for two or more different build families. There were 72,344 positions with a development purchase, 49,272 with a domestic offer, and 24,635 with a settlement. These categories overlap. Most source moves came from bots. Historical experiments retaining only aggregate results supplied no individual game records. The two filmed expert games in [the expert exam](EXPERT_EXAM.md) supply openings and partial reconstructions, with no complete three-to-eight-point decision log suitable for this study. One unfinished, older local save diverged in its pending trade state on replay with the current rules and supplied zero eligible choices.

The local CSV contains every eligible row, the source move, the alternatives, and the acting player's eventual observed win when the game finished. The observed outcome belongs to the whole historical game. Estimating the effect of switching actions requires replaying alternatives. The expensive continuations sample 256 simulation boards across all eight archived seed blocks plus the eligible local decisions. The index and source traces stay in the local ignored study directory.

Domestic-offer coverage depends on the available terms. There were 16,228 positions with both a domestic offer and an immediate development purchase. The baseline proposed the deal in every one. The alternate offer generator uses the closest of three build targets as its criterion, which saturates when one is already payable. This study therefore learns when to proceed with such an offer or skip it; it has little evidence for inventing better new terms before an already-affordable build. The saved-game runner accepts ten explicit give/receive counts with `--offer` for a separate comparison of new terms.

## Reproduction

Run from the project root after setup. The cache and labels can contain private practice-game histories. The commands below use a local ignored directory. The source manifest reconstructs synthetic boards from the frozen Git policies; reproducing the local rows also requires the original local save databases.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
study=.local/midgame-study
mkdir -p "$study/cache"
for stage in trace scan verify report; do
    .venv/bin/python -m evaluations.eval_midgame_corpus --stage "$stage" --cache "$study/cache"
done
.venv/bin/python -m evaluations.eval_midgame_index --cache "$study/cache" --output "$study/decisions.csv"
.venv/bin/python -m evaluations.eval_midgame_corpus --stage label --resume --cache "$study/cache" --output "$study/labels.jsonl"
.venv/bin/python -m evaluations.eval_fit_midgame "$study/labels.jsonl" --write "$study/retrained_weights.py"
.venv/bin/python -m evaluations.eval_midgame_gate --output "$study/release-games.jsonl"
.venv/bin/python -m evaluations.eval_midgame_examples "$study/labels.jsonl" --cache "$study/cache"
```

The gate loads the checked-in candidate weights. To test a new fit, replace the constants in `midgame_weights.py` with the newly trained ones and choose new held-out boards before evaluating. To review a saved position, pass `--saved-game GAME_ID --move MOVE --worlds 96` to `eval_midgame_examples.py` with the same cache.

## Outcome labels and model fit

The labeled set has 320 positions on 258 boards. It includes every eligible local position and one sampled position per selected simulation. Each alternative was played in four shared worlds, with four additional worlds if the top two finished within one win of each other. In total, 2,492 worlds produced 8,200 completed continuations. The highest win count was tied in 156 of the 320 positions. A different root move never changed whether the acting seat won in any sampled world at 58 positions. Small per-position samples provide noisy training targets.

The fit used 267 positions on 205 boards. Its board-weighted single-decision improvement within the training data was +0.73 percentage points (95% board bootstrap interval −0.43 to +2.01). On the 53 held-out source boards it overrode v_16 four times, yielding +0.24 points (interval 0.00 to +0.71). These are comparisons of a single changed decision followed by default play. Only the full-game test evaluates the repeated use of learned decisions.

## Three decisions on held-out source boards

We sampled three different kinds of predicted overrides before looking at their new rollout outcomes. Each comparison below uses 64 additional shared worlds.

| Board and move | v_16 action and wins | Learned action and wins |
| --- | --- | --- |
| v_15-562025, 189 | Maritime exchange of three brick for wheat, 17 | Buy development, 11 |
| v_15-564252, 289 | Pass, 0 | Offer one ore for wheat, 0 |
| v_15-573194, 396 | City on brick 11 / brick 4 / wheat 9, 18 | Buy development, 31 |

On move 396, Blue has two sheep, two wheat and three ore. It has played two Knights and holds one hidden victory point. Red has seven visible points and has also played two Knights. In the matched continuations, Blue won 17 worlds only after buying the card and four only after building the city. The same evaluator favored buying over a bank exchange on a different board where the measured advantage went the other way.

Reconstruct just the city example from a clean project checkout after setup. This uses one public simulation seed and needs no local practice games or prior training files.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
demo=.local/city-demo
.venv/bin/python -m evaluations.eval_midgame_corpus --stage trace --board v_15-573194 --cache "$demo"
.venv/bin/python -m evaluations.eval_midgame_examples --cache "$demo" --board v_15-573194 --move 396 --only-kind BUY_DEVELOPMENT_CARD --worlds 128
```

The standalone command above used another 128 worlds. Blue won 58 after buying development and 30 after building the city. Nine samples were city-only wins and 37 were purchase-only wins. This is a reproducible position-specific advantage under the simulated opponents.

## Full-game result

| Opponents | v_15 wins | v_16 wins | Learned wins | Boards |
| --- | ---: | ---: | ---: | ---: |
| v_15, v_16, v_15 | 26 | 28 | 22 | 120 |
| v_7 premium, v_11 cautious, v_9 reluctant | 36 | 35 | 39 | 120 |
| Upstream WeightedRandom, v_15, v_16 wheat-premium | 43 | 45 | 49 | 120 |
| Total | 105 | 108 | 110 | 360 |

All 1,080 games finished. The learned seat won 30.56% of its games. Its paired advantage over v_15 was +1.39 percentage points (95% interval −3.33 to +6.11) and over v_16 was +0.56 (−3.89 to +5.00). Of 360 comparisons with v_16, 38 went from a loss to a win and 36 from a win to a loss. The learned player's 95th-percentile decision time was at most 9.4 ms over 40,173 calls. Neither win interval cleared the predeclared threshold, so the candidate remains experiment-only. The browser continues to offer the previously released bots.

The next experiment should increase coverage of the 13,599 recorded city-versus-development positions. Include affordable cities at very different production levels, the seat's played Knights, its held Knights and each rival's distance to Largest Army. The current 22 features omit those army details. The two standalone rechecks show that some development purchases repay their cost, while the brick-for-wheat example shows that a broad development preference can backfire. Reserve fresh whole boards for the next comparison.

The full local regression suite passed all 118 tests.
