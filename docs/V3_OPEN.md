# V3 opening experiment

`evaluations.goal_v3open.Candidate` changes settlement choices during setup only. It inherits Auction V2.2's road directions, trades and later play. Run the checks in the patched OpenHex environment with the local replay and stress archives present.

```sh
python -m unittest tests.test_v3open
PYTHONHASHSEED=0 python -m evaluations.goal_v3open --stress
```

## Why measure the cost of concentration?

Auction already estimates production, build readiness, number variety, ports and plausible rival replies. A specific risk remains when one resource supplies most income and its surplus can only be exchanged at a poor rate. For each pair, charge the portion of one resource exceeding half of all expected production, multiplied by one minus two divided by its exchange rate. This gives a matching 2:1 port full credit, a generic port partial credit and other specialized ports none.

For the first pick, average the adjustment across the incumbent's projected replies and return choices. For the return pick, use the actual first home and road. A better port within zero or one paid roads can reduce the penalty in proportion to the model's probability of funding that road plus settlement in 12 rolls. A rival with a short route to the same site halves the rebate. It is an optimistic approximation. Remaining picks can close a corridor, and a player may need to spend elsewhere first. The redistribution of dice and trades after an intervention is unknown.

## Historical decision coverage

Unadjusted scores reproduced 440 of 440 original settlement picks. Each comparison used the actual prefix before that pick. No new games were played.

- In [game 3](https://openhex.io/games/f419aa06b5b94ba5) all 13 first-site pips were wood. Node 16 with four sheep and eight wheat pips replaces node 6. The original pair included a generic port and spent 57 cards at the bank.
- In [game 9](https://openhex.io/games/370c3a2dcdab49ec) the original pair yielded six wood, two brick and fourteen wheat pips. It lacked a matching port and spent 64 cards at the bank. The experiment switches the first pick to node 11, an eight-pip ore/sheep site. Given the *historical* first pick, it also prefers node 11 on the return. These are separate comparisons. A real game can take that node only once. Giving up three first-pick pips may be expensive.
- In [game 15](https://openhex.io/games/f81a6d9382574860) the new first pick sacrifices two pips for ore and wood. That game spent just four cards at the bank. Concentration alone cannot predict costly imports.
- The winning ore-heavy opening in game 5 and wheat-port opening in game 14 both survive. All three changed games were losses. These examples helped motivate the intervention and cannot establish a win-rate improvement.

On the older 200 stress boards, seeds 96230000–96230199, only five games changed. Three first picks and two second picks changed, with no overlap. Seats zero through three accounted for two, two, zero and one changes. Across 400 picks the last local run took 15 ms median and 49 ms p95 for scoring, excluding projection and replay reads. Timings fluctuate with local contention.

**Keep experimental.** Compare complete paired continuations on unseen boards with changed decisions, accounting for the entire scheduled denominator. The 2.5% local exposure implies few opportunities for improvement and high variance even across hundreds of games. Analyze expansion delays, build timing and bank spend as secondary outcomes. Keep same-turn linked builds in a separate intervention.
