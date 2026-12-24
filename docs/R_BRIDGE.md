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
