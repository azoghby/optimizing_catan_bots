# v_14 practice study

v_14 addresses decisions flagged in a completed four-player v_13 practice game. The eleven bookmarks stay in the local game database. Move numbers below use the browser’s one-based numbering. Some notes were saved after a bot acted, so the comparisons start at the original decision.

## What changed on the saved board

| Bookmark | Recorded play and replay with v_14 |
| --- | --- |
| 2, 4 | White and Orange originally pointed inland. In seven modeled drafts their target sites all disappeared. White now points toward brick on 9 and 12 at a 3:1 port. Orange points toward two possible expansions, ore on 8 with a sheep port or wheat on 3 with a 3:1 port. Both new directions still had an expansion one road away when v_13 opponents finished the draft. |
| 9, 14 | Blue keeps its return settlement. Orange still takes the wheat 6, wood 4, ore 11 settlement and points its road toward a source of sheep. The other direction gives access to an ore port. With 48 matched continuations after that road choice, Orange won 7 heading for sheep, 11 heading for the ore port and 9 taking its third legal road. Port versus coverage remains a close decision. |
| 28, 61, 90 | At the underlying offers on moves 26, 59 and 87, Orange now opens with wood for one wheat and Blue accepts in replay. White proposes wood and brick for wheat and ore. All three seats counter that proposal in a bot simulation. Blue ends its turn instead of offering wood for two ore. The proposer estimates what surrendering a second card costs the recipient, including what that recipient’s port could buy. |
| 100 | White’s recorded Road Building connected two groups and earned Longest Road, which White held through the end of the game. v_14 recognizes the two-road bridge. The suggested cutoff was legal too. In 48 matched continuations White won 23 taking the award, 22 taking the two edges that also lead Red toward the wood port, and 21 taking the road to the 3:1 port. |
| 119 | Blue still plays Road Building. It needs only brick for a settlement. The roads give it a choice of sites including a sheep port. In a controlled position, the bot holds the card when several cards short of a settlement and its preferred edges are safe. A contested edge or a reachable road award can justify immediate play. |
| 135 | Orange previously played Year of Plenty, then offered a trade. v_14 offers two wheat for brick and sheep first. If everyone declines, Orange draws sheep and ore and builds its city. If a seat accepts, Orange draws wood and ore and builds the same city. In a separate test, a trade funds the city and Orange keeps the development card. |
| 236 | White used wood Monopoly at move 225, traded eight wood at 4:1 for wheat and ore, and ended the turn. With three wood already in hand, v_14 holds the card. It values extra copies at its actual exchange rate and still checks whether denying a rival a resource would interrupt a win. |

The first-road forecast measures options after setup. Exploiting one may still require buying both a road and a settlement. In the frozen continuations for move 4, Orange had zero starting brick production in both branches. Across 64 paired futures each, the move 2 replacement won 25 games versus 28 for the original, and the move 4 replacement won 4 versus 9. Neither result establishes a win advantage for the new road. Across 48 pairs each, trading before Plenty won 9 versus 12 for playing it immediately, and holding Monopoly won 23 versus 22 for taking wood. These comparisons share the saved hands and board with sampled future dice and decks. Bots played the human seat.

## Held-out boards

On seeds 492000–492159 the opening-road study rotated through all four first picks. Every other setup move used frozen v_13. Each branch measured whether one more legal road through the original road tip could unlock a new settlement after the snake draft. The candidates disagreed on 81 of 160 boards.

| Result after setup | v_13 | v_14 |
| --- | ---: | ---: |
| Can reach a new settlement in one road | 89/160 | 151/160 |
| Can reach a port settlement in one road | 29/160 | 63/160 |

Across **640 full games** on fresh seeds 493000–493319, each board used complementary assignments so the two versions occupied each seat once. Half the boards paired two seats of each version. The others paired one-versus-three with three-versus-one. v_14 won 38/160 as a lone seat, 166/320 with two seats and 124/160 with three seats. Its pooled seat-group win share was **51.2%** (board-paired bootstrap 95% interval **47.8–54.5%**, equal-strength expectation 50%). All 640 finished. Across 139,784 v_14 decisions the mean was 2.46 ms and the 95th percentile was below 9.10 ms on the test machine.

| Opening proposal outcome across these games | v_13 | v_14 |
| --- | ---: | ---: |
| Gave one card and asked for two | 5,472/13,556 (40.4%) | 2,613/12,699 (20.6%) |
| Confirmed on original or countered terms | 7,393/13,556 (54.5%) | 7,455/12,699 (58.7%) |
| Confirmed on original terms | 3,543/13,556 (26.1%) | 4,351/12,699 (34.3%) |

A second comparison rotated a single evaluated seat through all four opening positions on 240 different boards (seeds 496000–496239). The opposing seats and starting seed were fixed within each pair. Against three ordinary v_11 opponents, v_13 won 27/80 and v_14 won 22/80. On the two mixed tables, v_13 won 15/80 on each, while v_14 won 24/80 and 22/80. Across all three tables the paired gain was **+4.58 percentage points** (95% interval **−2.08 to +11.25**). All 480 games finished. Overall playing strength remains inconclusive.

The 97-test suite passed. A separate game using the local web API, a scripted human and three v_14 bots finished at ten points in 390 actions. It exercised a counteroffer, a trade confirmation, all four playable development-card types, discards, and robber movement. This check used a temporary database.

## Reproduce

From the project directory after setup, use a full clone with version tags.

```sh
export PYTHONHASHSEED=0 PYTHONPATH="$PWD/.upstream/catanatron"
.venv/bin/python -m unittest discover -q
.venv/bin/python -m evaluations.eval_opening_roads --reference v_13 --start 492000 --boards 160
.venv/bin/python -m evaluations.eval_strategy --baseline v_13 --candidate v_14 --start 493000 --seeds 320 --workers 6
.venv/bin/python -m evaluations.eval_promotion --reference v_13 --candidate v_14 --start 496000 --boards 240 --workers 6
```

Use `./review.sh` locally to find a finished game's ID and bookmark number. For example, use `./review.sh GAME_ID 236 --decision-move 225 --alternative working --samples 48` to compare the working bot's Monopoly decision with the move in the save.
