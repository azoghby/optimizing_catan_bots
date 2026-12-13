# Catan practice bots

## [Play now in your browser →](https://azoghby.github.io/optimizing_catan_bots/)

**No install or account needed.** Click **Play now** to sit down as Red against three v_17 bots. When it’s your turn, pick an outlined corner for a settlement, then a dashed edge for your road. Open **How to play** for rules. On a phone, tap **Table** for building costs and bot settings. **History** shows past moves and your development cards.

**Want to play offline?** Visit once online and wait for **Ready offline** on the home screen. Bookmark the link and reopen it in the same browser. **Resume game** returns to your latest table. Clearing site data removes the game. Share the play link above, since individual game URLs only work where the game was saved.

After a game, choose **Give feedback** at the table. The form fills in the result and whether a bot played for Red. You can edit your answers and download a CSV to share privately. Nothing is submitted automatically.

[Give feedback](https://azoghby.github.io/optimizing_catan_bots/feedback.html) · [Player guide](docs/OFFLINE_PLAYTEST.md) · [How browser saves work](browser/README.md) · [Latest strategy study](docs/ROUTE_STUDY.md)

<details>
<summary>Optional desktop downloads</summary>

**[Download offline practice for Mac](https://github.com/azoghby/optimizing_catan_bots/releases/download/offline-pilot-1/Offline-practice-Mac.zip)** · [Linux and developer ZIP](https://github.com/azoghby/optimizing_catan_bots/releases/download/offline-pilot-1/Offline-practice.zip) · [Release notes](https://github.com/azoghby/optimizing_catan_bots/releases/tag/offline-pilot-1)

1. **Unzip and open `Start.command`** on your Mac while online. The first run installs dependencies in the folder. Allow 1.5 GB of free space. No separate Python or Node installation is needed for the Mac ZIP.
2. **Click Start** when the browser opens. You’re already seated against three v_17 opponents. Keep the terminal open.
3. **Play offline** by reopening `Start.command` from the same folder after setup. Keep your game URL to resume later. Open `feedback.html` to save feedback privately.

Tested on Apple silicon. The Mac launcher is unsigned. Intel and Linux are unverified. For Linux, install Git, uv, Node 24 and npm 11, then run `sh Start.command` from the extracted developer ZIP. [Player guide](docs/OFFLINE_PLAYTEST.md)

</details>

## About the project

Play a four-player base game locally against three Python bots. After a game, return to a turn, try a different move yourself, or let the bots play both choices to ten points. Each seat makes decisions from its own hand and what it can observe at the table. Catanatron supplies the rules engine and browser board. [Upstream project](https://github.com/bcollazo/catanatron)

![A playable midgame turn. Red has six victory points, seven resources, and a choice between upgrading a settlement and buying a development card.](docs/practice-turn.png)

**What would you do with two sheep, two wheat and three ore?** In the position above, you can build a city immediately. You have also played two Knights, have none in reserve, and another player is racing for Largest Army. In 128 paired simulations from this turn, buying development won 58 times and building the city won 30. You can take either side of that decision yourself. [Position and results](docs/MIDGAME_LEARNING.md#three-decisions-on-held-out-source-boards)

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

- **For a decision the reviewer found on its own**, run `./practice-turn.sh --example army --seed 42`. You have four brick, one ore and two played Knights. Would you trade your last ore for another brick or spend it on development? [See how both moves played out](docs/SELF_REVIEW.md).

## Learn from a game

Use **Bookmark this move** during play to keep a note. Once the game finishes, these commands work from the project directory:

| To… | Run |
| --- | --- |
| Find promising alternatives in your latest finished game | `./review.sh --scan` |
| Inspect a particular decision | `./review.sh GAME_ID MOVE` |
| Play your own copy starting just before that decision | `./practice-turn.sh GAME_ID MOVE --seed 42` |
| Have v_17 play new games and review its own choices | `./self-review.sh` |
| Learn from trades, card purchases and road-versus-settlement decisions | `./learn.sh --rounds 3` |

The automated review samples midgame choices such as saving, settling, upgrading, trading and buying development. It compares the recorded move with legal alternatives on matched dice, development decks and plausible hidden hands. The most promising alternatives get a second test on fresh simulated futures. The report shows how often each move won, including cases where the first result disappeared. A playable copy keeps the original hands, reshuffles the undealt deck, and starts a new dice stream. Your original save and bookmarks stay local. [Example with fresh replay results](docs/SELF_REVIEW.md)

Training keeps paired outcomes between runs. Each new experimental bot plays fresh games, and a learned policy reaches the browser after it clears a separate whole-game comparison. [How the learning loop works](docs/REPLAY_LEARNING.md) · [Choosing which settlement to upgrade](docs/CITY_FOLLOWUP.md) · [When to play a development card](docs/CARD_TIMING.md)

## What improved?

On 80 archived boards where **v_17 chose development and v_16 chose a city**, the card won 410 of 1,280 matched continuations versus 336 for the city. The gain at those decisions was 5.8 percentage points (95% interval 2.6 to 9.1). Across **360 fresh whole-game boards**, v_17 won 103 games and v_16 won 104. The decision improved in the tested positions; overall playing strength is still close. [v_17 study](docs/V17_RESULTS.md)

## Find your way around

| If you’re interested in… | Start here |
| --- | --- |
| How a seat observes the board and picks a move | [Seat information](player.py) and [action selection](bot.py) |
| Opening placements, expansion and development | [Opening pairs](opening_plan.py), [land strategy](land_strategy.py), [Army races and draw odds](army_draw.py) |
| Offers, counteroffers and trading toward a build | [Trading policy](trade_policy.py) and [trade-chain tests](test_trade_chains.py) |
| How counterfactual decisions are evaluated | [Self-review](eval_self_review.py), [hidden-world sampling](experiments/midgame_world.py), [whole-game comparisons](eval_midgame_gate.py) |
| The experiments behind earlier versions | [Development history](docs/development-history.md) and [the midgame dataset](docs/MIDGAME_LEARNING.md) |

## Player research

See the [offline volunteer guide](docs/OFFLINE_PLAYTEST.md), [private feedback workflow](playtest/README.md) and [benchmark plan](docs/BENCHMARK_REVIEW.md). The [frozen expert baseline](docs/EXPERT_BASELINE.md) and [road versus settlement study](docs/PLAN_OUTCOMES.md) cover separate questions about agreement with recorded players and outcomes in simulation.

### Try a decision or hand off your seat

With the local server running, use `./practice-turn.sh --example road --seed 42` to choose between a settlement and an immediate road award. Use `./practice-turn.sh --example deal --seed 42` to decide whether to confirm a trade with White that would let you upgrade a city. The [negotiation study](docs/NEGOTIATION_OUTCOMES.md) describes the source game. Each command creates an independent local save and prints its URL.

At a table with one human, choose **Manual** pace, then **Let bot play** (**Let v_17 play** in the desktop package). **Next bot move** advances one decision. **Take back seat** (**Take back** in the desktop package) restores your seat without undoing actions. Normal and Slow pace advance automatically while the page remains open. The controller persists across reloads and local server restarts. This is explicit local delegation. Closing the page stops requests for more moves. There is no remote disconnect detection or connection to Colonist.

To prepare a separate [volunteer pilot](playtest/README.md#build-the-volunteer-package), run `python3 playtest/package.py`. The pilot includes the frozen opponents and defaults to v_17. Read the [follow-up review](docs/FLIP_REVIEW.md) for the outcomes of changing plans across turns.
