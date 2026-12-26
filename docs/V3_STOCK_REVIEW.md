# Independent staged-payment review

**Keep Stock experimental.** The bounded solver found legal winning steps in the two reference-engine fixtures. The [historical scan](V3_STOCK.md) found no new staged witnesses on 200 stress boards. These regressions demonstrate a specific capability and leave its effect on win rate unknown.

## Road and settlement

The [additional regression](../tests/test_v3stock_review.py) uses the local OpenHex engine and the setup and road geometry of `tests.test_rconvert_review.position`. Inventories, cards, timing and Army ownership are synthetic. The prefix describes the placements and roads. It omits the intervening economic history. This tests an isolated decision with filtered state and fresh actors at each prompt.

Red has nine actual points, one wood, two brick, five sheep, one wheat and no ore. No wood is left in the bank. The engine rejects an immediate exchange of four sheep for wood. With one fewer sheep, Stock finds no staged proof. On the funded hand, the engine accepted each step below.

| Action | Wood in bank afterward | Result |
| --- | ---: | --- |
| Build a road | 1 | The wood payment makes an import possible |
| Trade four sheep for one wood | 0 | One sheep remains for the settlement |
| Build a settlement | 1 | Red wins with 12 points after taking Longest Road |

I repeated the sequence after swapping a rival wood and brick and exchanging two rivals' held Knight and Monopoly. Public hand sizes, total supply and the hero's information stayed fixed. Both assignments produced identical filtered views and actions at all three prompts. The [existing accepted-offer test](../tests/test_v3stock.py) also passed with fresh actors through confirmation, first upgrade, bank import and winning second upgrade.

## Arithmetic and limits

At revision `4a9306a`, I separately compared `goal_v3stock.payments` for two city actions against `goal_v3stock_audit.oracle` over the same 31,500 inputs as `check()`. The existing audit compares the Reserve predicate with that oracle. The direct Stock check agreed in every case. Replaying each of the 9,901 successful schedules arithmetically maintained nonnegative hands and bank stock, conserved each resource and respected the donor's exchange rate. This grid excludes excess wheat and ore as donors.

The solver reserves the unbuilt recipes, returns each build cost to stock and skips intermediate port settlements. It uses the acting hand, visible awards, buildings, bank and available confirmations. I found no new access to private rival information. The candidate checks the first step against the menu and re-evaluates after each action. Its bounded line generator, timing and preference for existing proof routines can change the continuation. Requiring an entire sequence to succeed under fresh prompts remains important. Include separate fixtures for changing port rates and multiple pending trade responses before expanding scope.

The patched environment passed all ten tests from `python -m unittest tests.test_v3stock_review tests.test_v3stock tests.test_v3reserve`. This review ran no complete games or ranked actions.
