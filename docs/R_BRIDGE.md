# Planning past a Longest Road capture

## Ranked game eight

At roll 79 of [game cf012113a911409c](https://openhex.io/games/cf012113a911409c), Blue had six points, nine connected roads, four road pieces remaining, three wood and one brick. White held Longest Road at 11. Blue built one road, played Monopoly on brick and received seven brick. Both branches below reconstruct the same production checkpoint with the [local replay harness](R_POSITION.md). Each policy decision receives only Blue's filtered seat view. The official local rules engine accepted every action through the next offer.

| After the first road and Monopoly | Frozen Sites | Bridge |
| --- | --- | --- |
| First paid edge | 36–37 | 2–3 |
| Second paid edge | 2–3 | 14–37 |
| Longest Road captured | 12 | 12 |
| Could the fifteenth piece extend that line? | No | Yes |
| Next action | Propose a trade | Swap three brick for one wood |
| Final road | — | 13–14 |
| Resulting length and points | 12 and eight | 13 and eight |

White reached 13 on roll 82 in the recorded game. That length would have tied Blue's extended line. The branch changes Blue's resources, occupied edges and potential opponent reactions, so it does not establish that White would have made those moves again. It certainly does not prove that Blue would have won.

The risk compounded over the following rounds. Once White took Road, Blue had two settlement options at 36 and 37. Orange settled on 36 on roll 85 and eliminated both. The development deck was empty by then. Blue used its last road on roll 91 without extending past 12 and had no remaining settlement site. The five existing buildings could yield at most nine building points even after four city upgrades. A rival's road being cut could still change the outcome. A plan relying entirely on more of Blue's own buildings was no longer enough.

## Isolated decision change

[Bridge](../evaluations/goal_rbridge.py) keeps Sites' choice unless one of two concrete possibilities arises on a standard own turn.

* **Racing.** When Sites already wants a paid road, test up to three affordable, length-increasing placements. Prefer the original first edge on ties. Change it only if an alternative could reach at least two beyond the opposing holder's length. This preserves an extra point of length against a reply. The search skips immediate two-point winning positions.
* **Holding.** If a rival is at most one length unit behind and could retake Road in two legal extensions, improve the existing lead by one when affordable. Preserve a bank-funded city or immediately reachable settlement. Leave a one-point finish alone. This considers rivals whether or not they hold Largest Army.

The search respects the remaining piece count, uses ordinary hand and bank resources, and caps explored edge sets at 256. It never assumes a future domestic exchange or an extra development-card play. Every successive prompt replans. The branch can be interrupted, and the method misses longer connections that require an intermediate road which adds no length. Its defensive check concerns legal geometry. It does not estimate how likely an opponent is to pay for those roads.

## Reproduce

Use the [Auction V2 runtime](OPENHEX_RESULTS.md). The exact action trace uses the historical simulator position. For counterfactual outcomes, the harness instead samples compatible hidden histories using Blue's prefix, supplies the same seed to both policies and alternates Normal, mixed and transfer opponents. The archived screening check reads the 200 filtered [stress trajectories](V2_STRESS.md) until a policy change appears, then replays the affected seeds from the start. A matching trajectory has zero policy difference by construction, subject to search timing. These are local tests. No account is needed.

```sh
python -m unittest tests.test_rbridge
python -m evaluations.r_bridge
mkdir -p .local/ladder/relite-audit
python -m evaluations.r_bridge --changes .local/ladder/v2stress > .local/ladder/relite-audit/bridge-changes.jsonl
python -m evaluations.r_bridge --replay .local/ladder/relite-audit/bridge-changes.jsonl > .local/ladder/relite-audit/bridge-stress.jsonl
python -m evaluations.r_bridge --games 96 > .local/ladder/relite-audit/bridge-case.jsonl
```

## How often does this matter?

The first 15 ranked games included one departure. In the remaining 14, Auction V2 acquired Road ten times. Two claims were lost before its next roll. On both, the player had the resources for another road when it took the award but no legal single edge would have extended the length. In [game 12](https://openhex.io/games/89aa9421916846ce), White answered Blue's length seven with eight on roll 54. Starting before Blue's first paid road on roll 52, I found no three-road sequence that increased length on each placement and reached eight. Game eight offered a stronger case for changing the path.

The 55 uninterrupted comparison games had 108 Road claims. At the instant of acquisition, 64 involved an opponent within one length unit who could retake in two legal placements. Of these, 44 held through the next roll by the claimant and nine were lost first. The game ended before resolution in the other 11. Among the 44 remaining claims, 37 held and two were lost, with five unresolved. The 14 uninterrupted ranked games had 38 claims across all seats, 27 held and seven lost with four unresolved. Claims repeat within games and many come late. This is descriptive evidence about the possible risk window.

The archive scan found **zero changed decisions in 200 local games**. It checked the first possible deviation along each recorded Sites trajectory. No affected seed needed a full replay. A specific geometric fix can be rare enough to make general improvement hard to measure.

```sh
python -m evaluations.r_bridge --awards .local/ladder/live2/opponents
python -m evaluations.r_bridge --awards .local/ladder/live2/replays --through 2026-12-24T18:18:45.707497+00:00
```

## When the last route to ten disappears

[The ceiling audit](../evaluations/r_ceiling.py) checks completed turns once the development deck is empty. It skips players with more than two road pieces left or any settlement site within those remaining placements. With rival pieces fixed, it then grants all possible city upgrades, credits the seat's own hidden points and allows all its held knights to be played. It enumerates legal remaining road sequences at no resource cost, including roads that fail to extend the longest line immediately. A ceiling below ten means even unlimited resources would be insufficient unless a rival changes the board in the player's favor. The calculation uses no opponent card identities or future game events.

Across the same 55 comparison games, 12 exhausted the deck. Of 118 completed turns after the last draw, only two met the strict geometry conditions. Both players could still reach ten under these optimistic assumptions. In the 14 uninterrupted ranked games, seven exhausted the deck. Nine of 59 eligible turn ends met the geometry conditions. The only four with a ceiling below ten all belonged to Blue in game eight, on rolls 87, 91, 95 and 99. **The crucial decision came earlier.** At roll 83 two sites remained reachable. Once Orange settled on 36, Blue's last road could no longer beat White's 13 and the ceiling fell to nine. The later road spend did nothing to restore a winning path. This diagnosis applies to one game and does not justify a broad late-game policy change.

```sh
python -m unittest tests.test_r_ceiling
python -m evaluations.r_ceiling .local/ladder/live2/opponents
python -m evaluations.r_ceiling .local/ladder/live2/replays
```

## Paired continuations from roll 79

I fixed 96 paired continuations at the post-production checkpoint before inspecting the win counts. Each pair sampled one compatible hidden history. Both policies started from that history and used the same random streams. Each opponent field supplied 32 pairs.

| Opponents | Sites wins | Bridge wins | Gained wins | Lost wins |
| --- | ---: | ---: | ---: | ---: |
| Normal | 3 | 12 | 10 | 1 |
| Mixed | 2 | 7 | 6 | 1 |
| Transfer | 5 | 13 | 10 | 2 |
| All | 10 | 32 | 26 | 4 |

The change improved conversion by **22.9 percentage points on this one position** (two-sided exact paired p = .0000595). Bridge spent more road pieces across the continuations, 384 versus 316. It built fewer settlements, 44 versus 87, and confirmed fewer trades, 46 versus 179. These totals depend partly on how quickly a continuation ended. The maximum recorded hero decision took 849 ms for Bridge and 683 ms for Sites. The mean of game-specific hero p95 times was 92 and 99 ms, respectively.

Both the puzzling loss and its correction came from the same game. These independent future streams validate a tactical counterfactual under local opponents and feasible histories. They cannot establish how often the opportunity occurs or how the rule transfers. Given zero changed games in the separate stress archive, keep Bridge isolated until there is broader evidence.

```sh
python -m evaluations.r_elite --report .local/ladder/relite-audit/bridge-case.jsonl
```
