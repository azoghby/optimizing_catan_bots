# v_17 Army pacing and trade sequences

v_17 builds on the released v_16 strategy. The separate fitted midgame policy remains an experiment.

## City or card

For a payable city, the seat compares a guaranteed point and the production from the specific upgrade with a development draw. It considers how quickly it can still afford the city after buying. It models two rounds of currently held Knights, the order of play, the one-development-card-per-turn limit, and the rule that a purchased Knight must wait. Ties preserve the award holder. A seat with a reserve Knight gets less value from buying another. A holder who cannot yet afford a city may also buy cover when a close rival has hidden development cards.

The deck estimate uses the seat's own hand, cards publicly played, opponents' public card counts and scores, and the fact the game is still running. A card in a rival's hand is unavailable to draw. If the four unseen cards are two Knights and two VP cards and a rival with nine visible points holds one, that rival's card must be a Knight in this engine. The chance to draw a VP is then two in three. Many publicly played Knights can improve the odds of drawing a VP; many Knights still unseen can lower them. The Army forecast approximates rivals playing their held Knights promptly and does not model their future purchases.

On public seed 573194, move 396, Blue can afford a city, has played two Knights, holds a hidden VP, and has no Knight in reserve. v_17 buys development. Giving Blue a reserve Knight while removing it from the unseen pool changes the choice to the city. An earlier independent 128-world replay of those two root moves yielded 58 Blue wins after buying versus 30 after upgrading. That board motivated the change. It is a regression example.

## Trade to build

When the ordinary move leaves a reachable city or settlement unfunded, the bot checks whether asking for a missing build card or topping up a bank/port export would fund it. The calculation first reserves all costs of the intended build, applies the seat's actual port rates and checks the bank has the import available. After a counteroffer it rechecks the resulting hand. The seat can initiate another deal after a successful first negotiation when the new terms fund a point build. It can initiate at most two offers per turn. Asking prices use public hand sizes and bank supply to rule out requests the table cannot meet.

Focused engine tests exercise 4:1, 3:1 and 2:1 exchanges, a direct trade, an empty bank resource, counteroffers, and whether a second deal still funds a city. On an early settlement turn, a player holding two wood, four sheep, and two wheat can trade a wood for a fifth sheep. Exchanging four sheep for brick leaves one wood, one brick, one sheep and two wheat: enough for the settlement. Starting with the maritime exchange spends the sheep the house needs.

The corpus contains 1,934 recorded cases in which a domestic receipt crossed the threshold for a subsequent maritime exchange and the receiving seat then used the imported resource for a paid build or purchase. This includes reserving an extra export card for the build. These are historical examples where the sequence succeeded. Replaying them measures preservation of known opportunities, not the prevalence or win rate of all attempted trades.

## Preserving a deal the other seat will take

An initial trade rule sometimes replaced a good two-for-one offer with an optimistic one-for-one. On seed 564232 at move 104, offering two sheep for wheat lets the actor use its wheat port for ore and then build city 18. A cheaper one-sheep offer draws counteroffers and leaves that city unbuilt. The revised rule keeps a simple, already-funding premium offer. This position and the fifth-sheep sequence both have regression tests.

## Running the evaluations

Run after setup with the local midgame census cache, or generate the cache using the [midgame study instructions](MIDGAME_LEARNING.md). For the full-game result, only the repository and installed dependencies are required.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
study=.local/army-chain-study
cache=.local/midgame-study/cache
mkdir -p "$study"
.venv/bin/python -m evaluations.eval_army_and_chains scan --cache "$cache" --positions "$study/cities.jsonl" --chain-positions "$study/chains.jsonl"
.venv/bin/python -m evaluations.eval_army_and_chains decide --cache "$cache" --positions "$study/cities.jsonl" --candidate v_17 --output "$study/decisions-final.jsonl"
.venv/bin/python -m evaluations.eval_army_and_chains compare --cache "$cache" --positions "$study/decisions-final.jsonl" --candidate v_17 --city-switches --boards-per-group 80 --worlds 16 --output "$study/switches.jsonl"
.venv/bin/python -m evaluations.eval_army_and_chains chains --cache "$cache" --positions "$study/chains.jsonl" --candidate v_17 --boards-per-group 32 --worlds 16 --output "$study/turns-fixed.jsonl"
.venv/bin/python -m evaluations.eval_army_and_chains chains --cache "$cache" --positions "$study/chains.jsonl" --candidate v_17 --sampling-key preserved-premium --boards-per-group 48 --worlds 12 --output "$study/turns-fresh.jsonl"
.venv/bin/python -m evaluations.eval_midgame_gate --candidate v_17 --start 801000
.venv/bin/python -m unittest discover -q
```

## Trade results

In 96 positions sampled from games where a trade chain had succeeded, each alternative played out the turn under 16 shared sets of concealed cards and rival negotiation styles. The first candidate replaced some successful premium offers and produced only 309 point builds to v_16's 347 on 2:1 port cases. Preserving payable premium offers raised that to 365. Across all three rates the revised bot built a city or settlement in 1,041 of 1,536 replays, versus 991 for v_16. This sample was used to diagnose the premium-offer problem.

A second sample contained 144 boards, of which 128 were absent from the diagnostic sample. On those 128 separate boards, v_17 made a same-turn point build in 943/1,536 continuations versus 959/1,536 for v_16 (difference −1.04 percentage points, board-bootstrap 95% interval −3.32 to +0.85). The tests establish that specific direct trades, trade chains, and premium offers work. A general increase in same-turn building remains unproven.

## City and development census

There were 13,599 positions where both moves were legal. Of these, 3,911 had an unclaimed Army with a player on two played Knights, 485 had the acting Army holder no more than one Knight ahead, and 674 had the challenger no more than one behind the holder. v_17 changed 670 v_16 city builds into development purchases. All 13,599 actual root decisions were identical before and after the final premium-offer correction. The matched city continuations force the first move and then seat v_16 at every seat, so both revisions have identical outcomes in that comparison.

For a direct test of those switches, we sampled one changed decision on each of 80 distinct boards and replayed both moves in 16 matched worlds per board. Buying development won **410/1,280** continuations (32.0%); building the city won **336/1,280** (26.3%). The paired difference was **+5.78 percentage points** (95% board-bootstrap interval **+2.58 to +9.06**). The motivating seed 573194 was outside this sample. In 60 of the 80 positions the Army was still unclaimed and someone had played two Knights. This measures an actual gain at the selected decisions under the simulated continuations.

For comparison, a separate race-balanced sample covered 16 positions in each of six Army situations whether or not the policies disagreed. Always taking the city won 418/1,152 and always buying development won 419/1,152. Following v_16's actual first action won 412 and v_17's won 417. Some normal first actions are trades and other builds. The larger switch-specific gain above does not apply to indiscriminate development purchases.

## Full games and practice availability

The final candidate played 360 untouched boards (801000–801359), each replayed with frozen v_15 and v_16 in the same physical seat. All 1,080 games finished. v_17 won 103/360, v_16 won 104/360, and v_15 won 100/360. Against v_16 the difference was −0.28 percentage points (paired 95% interval −3.33 to +2.50). Against v_15 the difference was +0.83 points (−2.78 to +4.44). The 95th-percentile decision time was at most 19.5 ms across 38,140 calls. v_17 is selectable for practice; the results do not establish greater overall strength and the default table stays on v_9.

Before the premium-offer fix, the initial candidate won 119/360 against 121/360 for v_16 on a separate set of mixed tables. It won 49.6% in a separate 480-game direct comparison. Those results refer to the earlier candidate only.

All 127 regression tests passed. A separate temporary database exercised the normal web API with one scripted human seat and three v_17 seats. The game reached ten points in 508 actions, including domestic trades, counters, bank trades and every playable development-card type. The live local server lists both v_16 and v_17.
