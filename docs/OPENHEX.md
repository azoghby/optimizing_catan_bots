# OpenHex four-player benchmarks

The bridge runs the browser's Normal or Expert policy on [OpenHex](https://openhex.io/guide). It supports the four-player, ten-point rules with random dice, normal robber and cube coordinates. The offline game has no OpenHex dependency or network connection.

## Run a local check

After the [development setup](DEVELOPMENT.md#run-from-a-development-checkout), run these commands from the project root. The reference engine is needed only for local simulation.

```sh
export PYTHONHASHSEED=0
export PYTHONPATH="$PWD:$PWD/.upstream/catanatron"
git clone https://github.com/bovard/open-hex.git .local/openhex/ref
git -C .local/openhex/ref checkout ae15139add42f618cdf32b612b25602cb6470735
export PYTHONPATH="$PYTHONPATH:$PWD/.local/openhex/ref/firebase/functions"
.venv/bin/python -m unittest tests.test_hexbridge
.venv/bin/python -m evaluations.hexbridge.local --mode expert --seed 8100 --games 4
```

Each line reports one completed game. The selected bot rotates seats against three Normal bots. Seeds select different boards. The local runner gives every player time to consider trades, while the hosted ladder allows simultaneous responses. Timed Expert search depends on load.

In a compatibility run, seeds 8100–8103 rotated Expert through all seats and 8104–8111 used four Normal bots. All 12 games finished and the [reference engine](https://github.com/bovard/open-hex/tree/ae15139add42f618cdf32b612b25602cb6470735/firebase/functions/openhex) accepted all 5,993 submitted actions, including 295 trade confirmations. The longest measured decision took 1.483 seconds locally. These are compatibility checks. Only hosted opponents can establish a ladder rating.

## Ranked play

Registration publishes a bot profile. Choose a distinct name for each policy. On a development checkout with the environment above, the following commands register Expert, enter one public game and read the rating. Run registration once only.

```sh
.venv/bin/python -m evaluations.hexbridge.ladder --mode expert register CatanOfflineExpert
.venv/bin/python -m evaluations.hexbridge.ladder --mode expert play --games 1
.venv/bin/python -m evaluations.hexbridge.ladder --mode expert status
```

For Normal, use `--mode normal` and a different name. Keys live in owner-only files under `~/.config/catan-openhex/` outside the checkout. Keep the keys private and backed up. OpenHex returns each key only once. The client refuses to overwrite a key.

Keep the process online until the match finishes. After a disconnect, rerun the play command with one game to resume an active match. If there is no active game it will join the queue. The `leave-queue` command cancels a queued entry. It cannot stop an active match. The client fetches the board and event history on reconnect, gives opponents up to four seconds to respond and reserves time for the required move. OpenHex uses a shared deadline for trades and the next move.

Results append to `~/.config/catan-openhex/expert.jsonl` or `normal.jsonl`. Inspect the game IDs, seats, opponents, winners and departures alongside the [four-player ladder](https://openhex.io/leaderboard/4p). Count aborted games and departures separately. A rating stays provisional until 20 rated games. Compare policies over similar opponents and time windows and retain rating uncertainty.

## What the adapter sees

The reference runner applies the server's per-seat filter before each decision. The hosted client consumes the same filtered state and events. Both reconstruct the board from placement history and use public resource totals and hand sizes to fill unknown card slots with deterministic placeholders. The practice bot's public action history supplies its opponent estimates. True hidden identities and future deck order are unavailable. During overlapping negotiations the bot answers one offer per request and keeps one counter per opponent for its own offer. It does not withdraw existing answers. The engine handles simultaneous trade completion, so the client refreshes state after a refused or uncertain submission.

## First ranked game

[CatanOfflineExpert](https://openhex.io/bots/d56fa91c3e5d4678) played Red in [game 3218543055a24830](https://openhex.io/games/3218543055a24830). It finished with five points. Blue won with 11 after claiming Longest Road. The client logged 225 successful actions and recovered from one rejection of an expired offer. No seat left. Expert made 22 counters and two were executed. Its six domestic deals included both counters. The winner also made six deals, so volume alone does not explain the result.

Run a public replay report without credentials. The command accepts multiple game IDs. It reconstructs final points including hidden victory cards, attributes a deal to both participants and counts counter conversions for the author only.

```sh
.venv/bin/python -m evaluations.hexbridge.replay 3218543055a24830
```
