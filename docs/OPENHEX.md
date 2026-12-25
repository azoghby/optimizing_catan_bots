# OpenHex four-player benchmarks

The bridge runs the browser's Normal or Expert policy on [OpenHex](https://openhex.io/guide). It supports the four-player, ten-point rules with random dice, normal robber and cube coordinates. The offline game has no OpenHex dependency or network connection.

See the [Auction V2 results](AUCTION_V2.md) for the independent four-player comparisons. The local arena name `auctionv2` selects the exact validated Sites player.

The incumbent on CatanOfflineExpert is [Auction V2.1](AUCTION_V21.md), alias `auctionv21`. It adds a funded endgame search to Sites. The [learning experiments](R_LEARNING.md) remain separate. Use the [V2.1 setup](#ranked-auction-v21) for both starting and resuming games on the existing account. Run only one client and keep the machine on power. Importing a policy or running a local test does not join the queue.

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

## Ranked Auction V2.1

From the current checkout, complete the local setup above and prepare the isolated Longest Road engine before running either the matched arena or the ranked player.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1
sh evaluations/goal_engine.sh
export PYTHONPATH="$PWD/.local/ladder/engine/catanatron:$PWD:$PWD/.upstream/catanatron:$PWD/.local/openhex/ref/firebase/functions:$PWD/.local/openhex/ref/bots"
```

The next command uses the existing CatanOfflineExpert profile and **enters a public game** if no match is active. After a disconnect, use this same command with the same checkout and environment to resume. No registration is needed.

```sh
.venv/bin/python -m evaluations.goal_ranked auctionv21
```

## Separate Auction V2.2 benchmark

[Auction V2.2](AUCTION_V22.md) is the next locally validated challenger. It has a dedicated launch path. The following commands are optional public operations. Follow the V2.1 environment setup above, stopping before its game command. [OpenHex ratings](https://openhex.io/ratings) use a new registration for a fresh version. A new bot has no rank until it has at least 20 rated games and is connected through opponents to the main group.

Only after approval, register the new public four-player profile once with `.venv/bin/python -m evaluations.goal_ranked auctionv22 --separate --register`. This command creates a separate owner-only key and does not queue. It will refuse to overwrite a local key. After registration, run `.venv/bin/python -m evaluations.goal_ranked auctionv22 --separate` to enter or resume one ranked game. Use the same revision for a reconnect.

Both launchers share a local lock and check the other profile before joining a new queue. Keep only one client running. Never enter both profiles at once. Results use separate local journals. The original Expert identity and its rating stay intact.

## Legacy practice policies

The commands below run the original practice Expert policy. **Never use them to resume Auction games.** Registration creates a public profile. Skip registration for any existing account. For a new setup, choose a unique name and register only once.

```sh
.venv/bin/python -m evaluations.hexbridge.ladder --mode expert register YOUR_UNIQUE_BOT_NAME
.venv/bin/python -m evaluations.hexbridge.ladder --mode expert play --games 1
.venv/bin/python -m evaluations.hexbridge.ladder --mode expert status
```

For Normal, use `--mode normal` and a different name. Keys live in owner-only files under `~/.config/catan-openhex/` outside the checkout. Keep the keys private and backed up. OpenHex returns each key only once. The client refuses to overwrite a key.

Keep the process online until the match finishes. After a disconnect, rerun the play command with one game to resume an active match. If there is no active game it will join the queue. The `leave-queue` command cancels a queued entry. It cannot stop an active match. The client fetches the board and event history on reconnect, gives opponents up to four seconds to respond and reserves time for the required move. OpenHex uses a shared deadline for trades and the next move.

Results append to `~/.config/catan-openhex/expert.jsonl` or `normal.jsonl`. Inspect the game IDs, seats, opponents, winners and departures alongside the [four-player ladder](https://openhex.io/leaderboard/4p). Count aborted games and departures separately. A rating stays provisional until 20 rated games. Compare policies over similar opponents and time windows and retain rating uncertainty.

## What the adapter sees

The reference runner applies the server's per-seat filter before each decision. The hosted client consumes the same filtered state and events. Both reconstruct the board from placement history and use public resource totals and hand sizes to fill unknown card slots with deterministic placeholders. The practice bot's public action history supplies its opponent estimates. True hidden identities and future deck order are unavailable. During overlapping negotiations the bot answers one offer per request and keeps one counter per opponent for its own offer. A counter can survive after its original offer closes. The client evaluates those counters by their own IDs. The history used by the price model takes the first reply per seat to the current offer and preserves all executed transfers. It does not withdraw existing answers. The engine handles simultaneous trade completion, so the client refreshes state after a refused or uncertain submission.

## First ranked game

[CatanOfflineExpert](https://openhex.io/bots/d56fa91c3e5d4678) played Red in [game 3218543055a24830](https://openhex.io/games/3218543055a24830). It finished with five points. Blue won with 11 after claiming Longest Road. The client logged 225 successful actions and recovered from one rejection of an expired offer. No seat left. Expert made 22 counters and two were executed. Its six domestic deals included both counters. The winner also made six deals, so volume alone does not explain the result.

Run a public replay report without credentials. The command accepts multiple game IDs. It reconstructs final points including hidden victory cards, attributes a deal to both participants and counts counter conversions for the author only.

```sh
.venv/bin/python -m evaluations.hexbridge.replay 3218543055a24830
```

The report separates deals initiated by a seat, its successful counters and deals where it was the partner. Only executed trades affect the card balance. Dice income excludes opening resources, steals and bank trades.

Red rolled 21 wheat, 12 wood, nine ore, three sheep and zero brick. It built cities on rolls 12 and 20, then a road and a settlement on roll 28 and scored no further points. On roll 33 Red sold sheep to Blue for brick and wheat. Blue immediately bought a development card. Blue rolled just one sheep all game but gained four net from player trades. Red lost one net. That exchange is a useful test case for comparing what a deal lets each side build.

## Resource-aware robber benchmark

Normal and Expert use public hand estimates to compare what opponents can afford with and without the target hex on its next roll. Other hexes with the same number, bank stock and port exchanges can change that answer. The replay report counts cards stolen separately from production missed when the blocked number actually rolled. For each roll it removes the robber hypothetically, holds the board and bank at their pre-roll state and compares payouts. It does not simulate subsequent changes to the game. In the original match Red stole six cards, lost none to theft and missed two wood and two wheat.

On roll 48 Red could have played Road Building and paid for one road to claim Longest Road. Red instead played a third Knight, tying the Army holder. On roll 52 the same three-road route was still available with a port trade. Both positions now trigger the bounded award search in the reconstructed game. Reaching five roads first would have retained the award on a tie. The opponent could have adapted.

- [Game 2d9e289ca7a14601](https://openhex.io/games/2d9e289ca7a14601) used the revised robber. The client reconnected after overlapping trade replies caused an exception. Expert scored seven and completed 12 deals. White won with ten after collecting three ore via Monopoly and building a city.
- [Game 6dd4fcb6c7034aea](https://openhex.io/games/6dd4fcb6c7034aea) also included the midgame Road Building check and detached counter fix. Expert scored four and completed three deals. Red won with ten, making only two player trades and using its wood port to buy four ore. Expert received just one ore from three rolls of six because the robber blocked two of them.

No seat departed either game. Different opponents and policy revisions make these diagnostic games. Use the local matched runner for comparisons.

```sh
.venv/bin/python -m evaluations.hexbridge.paired --workers 5 --games 100 --seed 8800
```

Each row reports whether Expert won on the same board and seat with both changes disabled, both enabled, just resource-aware blocking and just the Road Building check. The three Normal opponents and the bridge are held fixed. Expert's internal rollout players still use the same Normal policy across conditions. Time limits can make runs vary under load.

On seeds 8800–8899, a two-condition run gave Expert 24 wins with both tactics off and 23 with both on. Repeating those same boards in the four-condition runner gave 19 baseline wins, 18 with blocks only, 19 with roads only and 21 with both. In that repeat the combined bot won seven boards the baseline lost and lost five it won. The run-to-run variation exceeds the observed advantage. These are 100 distinct seeds, not 600 independent boards. Treat the tactics as experimental.
