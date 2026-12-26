# Two-city reserve

**Keep experimental.** The new off-turn guard changes one of 75 reconstructed acceptances in the 20-game V2.2 archive. The only change is the motivating example. This demonstrates a missing decision mechanism with no independent evidence of a stronger player.

## Game 13, roll 76

[Red offered two wood for one ore](https://openhex.io/games/3e1ee5b9219e4ee4) twice. Blue had eight actual points, two cities, three settlements, a 2:1 sheep port and no route to a direct or one-road settlement. The development deck was empty. Before trade 260 Blue held two brick, ten sheep and three ore. Two cities would win. Both upgrades must come out of the same hand, with stock for every required bank import.

| Original prefix | Frozen V2.2 | V3 trade | V3 learn | Two-city reserve | Discard-free finish mass before → after |
|---|---|---|---|---|---|
| 260 | Accept | Accept | Accept | Reject | 8/36 → 4/36 |
| 261 | Accept | Reject | Accept | Accept | 4/36 → 4/36 |

The trade model estimates which project a rival newly funds. It found no qualifying progress on 260 and returned a positive margin of .26 on 261. The learned confirmation model only intervenes on the active player's confirmations. Neither values the lost double upgrade at the first acceptance. The end-turn banking experiment has no opportunity to act between Red's two offers.

Each row uses the original public prefix immediately before Blue accepted that offer. The second row assumes the first trade executed. Rejecting the first deal may change whether the second is even offered. The actual next roll did not fund the two cities. The lost opportunity is an estimate at decision time and does not establish that the sale cost Blue a win.

## Other losses

[Game 18](https://openhex.io/games/b4d7774097e649a1) had its last executed domestic deal involving our seat on roll 50. The three executed incoming original acceptances occurred at two, two and four actual points. [Game 20](https://openhex.io/games/78bf3e72665f433e) had its last domestic deal on 41, with three analogous acceptances at three, six and six points. All four policies accepted those six incoming offers. Neither loss included such an acceptance in the final race to ten. The [turn-end reserve](V3_PLAN.md) identifies a different opportunity in game 18, when banking excess wheat could reduce discard exposure. Game 20's hand grew from six to nine on a single production roll before a seven.

## Decision rule and limitations

`evaluations.goal_v3reserve.Candidate` inherits V2.2. It examines incoming acceptances and counteroffers when the acting seat has exactly eight points and can upgrade twice. It abstains if a held supply card or Army takeover would require additional modeling. It counts production until the next own roll, conditional on unchanged board, bank activity limited to production, no theft, and no intervening domestic trades. A forced discard removes that path from the protected mass. It compares both hands against the **union** of affordable finishing costs, including alternative placements, awards and up to two roads. A held Road Building card can pay for those roads. Competing paths never add two wins for one dice outcome.

Only when two-city funding falls and total finish mass falls by more than five percentage points does the candidate reject. It adds no second penalty for the rival's gain. The 40 ms cooperative budget preserves the incumbent on incomplete comparisons. This approximation omits speculative development draws, changing port access, longer road lines, how opponents may respond, and wins after forced discards. A future test should compare novel late-game positions where the two-city and rival-purchase checks disagree.

## Reproduce

```sh
python -m unittest tests.test_v3reserve tests.test_v3plan
PYTHONHASHSEED=0 python -m evaluations.goal_v3reserve_audit
```

Use the patched environment and local live22 replay archive. The audit reconstructs the active dice state from each prefix and projects a filtered observer view with the original offer and prior replies. It isolates that offer and excludes pending counters, unexecuted offers and confirmations. V2.2 reproduced all 75 sampled accepts. The model never receives future events or opponents' hidden cards. The audit selects executed trades retrospectively, so it cannot estimate live acceptance rates.

## Independent review correction

Two upgrades happen sequentially. With four wheat, five ore, two sheep, a sheep port and no bank ore, the first city returns three ore. The port can then supply the sixth ore. The corrected test reserves both payments and credits the bank with one city cost for the second exchange. If fewer than three ore are available from the starting hand and bank together, the test still fails. The historical replay check used the original calculation. Repeat the audit before any strength claim.
