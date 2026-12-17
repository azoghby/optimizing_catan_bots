# Development and strategy

[Play in your browser](https://azoghby.github.io/optimizing_catan_bots/practice.html) · [Back to the project](../README.md)

## About the project

Play a four-player base game locally against three Python bots. After a game, return to a turn, try a different move yourself, or let the bots play both choices to ten points. Each seat makes decisions from its own hand and what it can observe at the table. Catanatron supplies the rules engine and browser board. [Upstream project](https://github.com/bcollazo/catanatron)

![A playable midgame turn. Red has six victory points, seven resources, and a choice between upgrading a settlement and buying a development card.](practice-turn.png)

**What would you do with two sheep, two wheat and three ore?** In the position above, you can build a city immediately. You have also played two Knights, have none in reserve, and another player is racing for Largest Army. In 128 paired simulations from this turn, buying development won 58 times and building the city won 30. You can take either side of that decision yourself. [Position and results](MIDGAME_LEARNING.md#three-decisions-on-held-out-source-boards)

## Run from a development checkout

With Git, uv, Node.js and npm installed, run these commands in a terminal:

```sh
git clone https://github.com/azoghby/optimizing_catan_bots.git
cd optimizing_catan_bots
./setup.sh
./play.sh
```

Setup downloads the pinned engine and builds the UI once. Afterward, `./play.sh` works offline. Keep the terminal open.

- **For a full game**, open [the local table](http://127.0.0.1:5071), choose **Human** and three **v_17** opponents, then click **Start**. The preset uses v_9. Choose **Manual** under bot pace to step through opponents’ moves.
- **For the pictured turn**, run `./practice-turn.sh --seed 42` in a second terminal in the project directory. Open the URL it prints. You play Red. Run the command again for a second copy with the same future seed.

- **For a decision the reviewer found on its own**, run `./practice-turn.sh --example army --seed 42`. You have four brick, one ore and two played Knights. Would you trade your last ore for another brick or spend it on development? [See how both moves played out](SELF_REVIEW.md).

## Run tests and evaluations

From the repository root after setup, run the tests or a small paired comparison.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
.venv/bin/python -m unittest discover
.venv/bin/python -m evaluations.eval_strategy --seeds 2 --workers 1
```

Use Python module names for individual runs, such as `tests.test_trades` or `evaluations.eval_strategy`. [Bot code](../bots/) · [Evaluation scripts](../evaluations/) · [Regression tests](../tests/)

## Learn from a game

Use **Bookmark this move** during play to keep a note. Once the game finishes, these commands work from the project directory:

| To… | Run |
| --- | --- |
| Find promising alternatives in your latest finished game | `./review.sh --scan` |
| Inspect a particular decision | `./review.sh GAME_ID MOVE` |
| Play your own copy starting just before that decision | `./practice-turn.sh GAME_ID MOVE --seed 42` |
| Have v_17 play new games and review its own choices | `./self-review.sh` |
| Learn from trades, card purchases and road-versus-settlement decisions | `./learn.sh --rounds 3` |

The automated review samples midgame choices such as saving, settling, upgrading, trading and buying development. It compares the recorded move with legal alternatives on matched dice, development decks and plausible hidden hands. The most promising alternatives get a second test on fresh simulated futures. The report shows how often each move won, including cases where the first result disappeared. A playable copy keeps the original hands, reshuffles the undealt deck, and starts a new dice stream. Your original save and bookmarks stay local. [Example with fresh replay results](SELF_REVIEW.md)

Training keeps paired outcomes between runs. Each new experimental bot plays fresh games, and a learned policy reaches the browser after it clears a separate whole-game comparison. [How the learning loop works](REPLAY_LEARNING.md) · [Choosing which settlement to upgrade](CITY_FOLLOWUP.md) · [When to play a development card](CARD_TIMING.md)

## What improved?

On 80 archived boards where **v_17 chose development and v_16 chose a city**, the card won 410 of 1,280 matched continuations versus 336 for the city. The gain at those decisions was 5.8 percentage points (95% interval 2.6 to 9.1). Across **360 fresh whole-game boards**, v_17 won 103 games and v_16 won 104. The decision improved in the tested positions; overall playing strength is still close. [v_17 study](V17_RESULTS.md)

## Find your way around

| If you’re interested in… | Start here |
| --- | --- |
| How a seat observes the board and picks a move | [Seat information](../bots/player.py) and [action selection](../bots/bot.py) |
| Opening placements, expansion and development | [Opening pairs](../bots/opening_plan.py), [land strategy](../bots/land_strategy.py), [Army races and draw odds](../bots/army_draw.py) |
| Offers, counteroffers and trading toward a build | [Trading policy](../bots/trade_policy.py) and [trade-chain tests](../tests/test_trade_chains.py) |
| How counterfactual decisions are evaluated | [Self-review](../evaluations/eval_self_review.py), [hidden-world sampling](../experiments/midgame_world.py), [whole-game comparisons](../evaluations/eval_midgame_gate.py) |
| Training from past games | [v18 pilot and repeatable training cycle](V18.md) · [Optional public move exports](EXPORT.md) |
| The experiments behind earlier versions | [Development history](development-history.md) and [the midgame dataset](MIDGAME_LEARNING.md) |

## Player research

See the [offline volunteer guide](OFFLINE_PLAYTEST.md), [private feedback workflow](../playtest/README.md) and [benchmark plan](BENCHMARK_REVIEW.md). The [frozen expert baseline](EXPERT_BASELINE.md) and [road versus settlement study](PLAN_OUTCOMES.md) cover separate questions about agreement with recorded players and outcomes in simulation.

### Try a decision or hand off your seat

With the local server running, use `./practice-turn.sh --example road --seed 42` to choose between a settlement and an immediate road award. Use `./practice-turn.sh --example deal --seed 42` to decide whether to confirm a trade with White that would let you upgrade a city. The [negotiation study](NEGOTIATION_OUTCOMES.md) describes the source game. Each command creates an independent local save and prints its URL.

At a table with one human, choose **Manual** pace, then **Let bot play** (**Let v_17 play** in the desktop package). **Next bot move** advances one decision. **Take back seat** (**Take back** in the desktop package) restores your seat without undoing actions. Normal and Slow pace advance automatically while the page remains open. The controller persists across reloads and local server restarts. This is explicit local delegation. Closing the page stops requests for more moves. There is no remote disconnect detection or connection to Colonist.

To prepare a separate [volunteer pilot](../playtest/README.md#build-the-volunteer-package), run `python3 playtest/package.py`. The pilot includes the frozen opponents and defaults to v_17. Read the [follow-up review](FLIP_REVIEW.md) for the outcomes of changing plans across turns.
