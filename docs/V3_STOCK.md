# Staged bank payments for proven finishes

**Keep isolated.** `evaluations.goal_v3stock.Candidate` corrects a real proof gap in a constructed position. The 200 archived stress boards yielded no affected prompts. There is no evidence yet of a measurable improvement in game wins.

## The missed line

The V2.2 finish checks in `goal_v2win` and `goal_rfinish` usually reserve the combined price of a sequence and require every bank import before any purchase. The first build may replenish the missing resource. An existing special case handles a new port or road cut, but ordinary restocking can occur without either.

The regression starts from the reference-engine geometry in `tests.test_rconvert_review.position`. Setup and roads use real actions. Points, cards and turn timing are set to isolate the issue. Our seat has eight actual points, two upgradeable settlements, one wood, three sheep, four wheat and five ore. A rival holds the remaining fourteen ore. The bank has none. Our offer of one wood for one sheep has been accepted.

- With new offers disabled, frozen V2.2 cancels, upgrades once and ends its turn. With offers enabled it cancels, upgrades and proposes another exchange. The latter continuation has no guaranteed result.
- With either setting the challenger confirms, upgrades, exchanges four sheep for one newly returned ore, then upgrades the other settlement. The reference engine recognizes ten points. A fresh actor is created after every action. No later roll or opponent cooperation is required once the offer is accepted.
- A second test starts at nine points with one wood, two brick, five sheep, one wheat and no wood in the bank. A legal road opens a settlement site and releases one wood. The actor imports it for four sheep and settles. Both frozen proof detectors miss the initial step, although the regular heuristic can still discover it.

## Scope

Use only actual legal confirmation terms, the current player's hand, public board and bank, and the existing bounded construction lines. Reserve the remaining recipe before spending surplus bundles. Import each resource only when needed and return each purchase's cost to stock. A successful payment schedule is a concrete sequence, including bank actions. On a confirmation prompt prefer a funded no-trade line if available. Preserve an existing frozen proof. Recompute after every action.

The experiment supports at most two paid roads followed by up to two buildings. It skips lines with development actions or an intermediate port settlement whose prices could change. It does not enumerate all build orders, so absence of a proof is inconclusive. Its added 35 ms clock is cooperative. The line generator and incumbent proof routines can consume time between checks. Expiration keeps V2.2.

## Cross-checks

- Compared the corrected `two_cities` predicate with an independent oracle enumerating feasible wheat and ore import quantities before each upgrade. All 31,500 combinations agreed. The grid varies wheat, ore, spare wood and sheep, port rates and bank availability. The grid restricts wheat and ore holdings to at most the combined purchase requirement.
- Re-ran the [reserve audit](V3_RESERVE.md) after the correction. Frozen V2.2 reproduced 75 of 75 incoming original acceptances that executed. Only game 13 trade 260 changed. The separate [plan audit](V3_PLAN.md) reproduced the same two-city funding counts. Trade 260 reduced favorable next-roll combinations from eight of 36 to four. Trade 261 held at four of 36 on its original prefix.
- The stress scan checked 18,911 post-roll prompts at six to nine actual points on seeds 96230000–96230199. In 553, at least one resource's stock was below the maximum combined bounded recipe. None had a new staged witness. Repeated prompts on the same board are dependent.
- Twenty focused tests passed, including the direct construction and accepted-offer regression sequences.

Run in the patched local OpenHex environment with the stress and live22 caches.

```sh
python -m evaluations.goal_v3stock_audit
python -m evaluations.goal_v3reserve_audit
python -m evaluations.goal_v3plan_audit
python -m unittest tests.test_v3stock tests.test_v3reserve tests.test_v3plan tests.test_rproof
```

Under concurrent simulator load the 35 ms budget initially expired while enumerating roads in the no-trade case. The staged proof now skips those extensions when at most two points remain and the only potentially stock-limited recipe is two city upgrades. Two upgrades require already owned settlements. Extra roads cannot create another city upgrade target in this bounded recipe. The complete reference route passed three consecutive loaded checks after pruning.
