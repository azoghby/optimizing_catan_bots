# V3 next-turn reserve

**Experimental.** `evaluations.goal_v3plan.Candidate` examines one last bank exchange only when frozen Auction V2.2 would end its turn. It changes seven of 329 historical turn ends in the 20-game V2.2 archive under an unlimited diagnostic clock. No win-rate effect has been established.

## Mechanism

When holding at least the discard limit, consider legal bank moves that leave the hand at or below the limit. Keep the incumbent if a city, direct settlement, or road plus settlement can already be paid for, or if a bank trade already occurred since rolling. Only consider linked builds with spare pieces, a connected legal edge and an unoccupied site satisfying the distance rule. Price both pieces together. The selected 4710156 case from revision `7e29567` motivated this check. It receives no validation credit. That historical trade veto experiment had zero flips on 352 new boards.

For each eligible option and for waiting, propagate the next four rolls with exact dice weights in order. Track bank stock, simultaneous production, robber blocking and the single-claimant shortage rule. A seven terminates the forecast only when the hand exceeds the limit at that instant. The forecast assumes a fixed board and no other spending, theft, player trades, development effects or robber movement. A branch with a forced discard contributes zero to the protected purchase metric even though some purchases may still be possible after discarding.

Require a higher probability of avoiding a discard, no reduction in the probability of avoiding a discard **and** funding a building, and a gain above 3.5 percentage points in the probability of avoiding a discard **and** funding any project. An available development card counts as a project. The building metric takes priority. When the added 80 ms budget expires, discard the entire comparison and keep the incumbent. The budget is checked between options, every eight states during propagation and every sixteen states during scoring. It is a cooperative deadline. The policy replans after each legal exchange, so later spending can differ from the static forecast.

## Four losses

- [Game 13](https://openhex.io/games/3e1ee5b9219e4ee4) had four discard events costing 18 cards. At eight actual points before deal 260 on roll 76, our hand had two brick, ten sheep and three ore with a sheep port. Selling an ore for two wood cut next-roll funding of two cities from 8/36 to 4/36. The second identical deal left it at 4/36. The development deck was empty. We had no direct settlement or one-road expansion available. The observed next roll did not produce the missing resources. This is an off-turn pricing issue, outside the current intervention.
- [Game 17](https://openhex.io/games/48ad833ca6b946a6) ended roll 22 with one wood, one sheep and five wheat. A later seven cost four cards. No bank option cleared the reserve rule at that turn end. On roll 3, a three-for-one purchase of sheep from the eventual winner made a development draw possible but spent the only brick and two wheat. We drew a point on roll 6 and never expanded. This deserves a separate matched counterfactual.
- [Game 18](https://openhex.io/games/b4d7774097e649a1) ended roll 6 with three wood, one sheep and five wheat. The reserve selects four wheat for brick. Holding its resulting hand through four rolls raises modeled discard-free probability from 48.2% to 84.9% and discard-free building readiness from 25.7% to 32.3%. The historical seven on roll 8 cost five cards. Subsequent losses to theft and back-to-back discards also mattered.
- [Game 20](https://openhex.io/games/78bf3e72665f433e) ended roll 53 with six cards, two each of wood, brick and ore. Two ore and a wood arrived on 54. The seven on 55 cost four cards. The seven-card eligibility threshold misses this case. A city on 57 brought us to nine, then a rival won on 62. Forecasting sudden three-card production from smaller hands is a possible extension.

The archive also flagged games 3, 5, 8, 9, 16 and 19. Games 5 and 16 were wins, so this intervention may disrupt successful lines. Only 23 of 329 turn ends reached the high-hand check without an earlier bank exchange. The measurements use fixed historical prefixes. They cannot establish that selling earlier would have avoided any specific defeat.

## Reproduce

Use the patched OpenHex environment with `.local/ladder/live22/replays` available. The audit projects each actor-filtered event in order and checks all eligible turn ends. The minimal ledger supplies the hand, bank and board. The audit explicitly sets the current seat, discard limit, setup flag and public deck size, and skips any turn with a bank trade before passing an empty action log. The game 13 probe uses executed terms from the observer’s perspective regardless of whether a proposal was a counter. Its game 13 diagnostic conditions on the observed bank, two existing upgradeable settlements, current ports and one additional roll.

```sh
python -m unittest tests.test_v3plan
PYTHONHASHSEED=0 python -m evaluations.goal_v3plan_audit
```
