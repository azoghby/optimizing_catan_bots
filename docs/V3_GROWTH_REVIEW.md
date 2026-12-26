# Independent review of early growth candidates

**Keep all three experimental.** I found no new access to private rival information or an illegal action in the reviewed paths at `09e5550`. The main risks are repeated delays, speculative trade credit and scoring a route that may be blocked.

## First and second draws

[Expand](../evaluations/goal_v3expand.py) and [Expand2](../evaluations/goal_v3expand2.py) intervene only when V2.2 chooses a direct development purchase. The action menu must contain both the draw and a turn end. Immediate construction requires the full recipe in hand and the first action in the menu. A linked settlement still depends on the next decision after buying the road. A missing forecast or expired 40 ms cooperative budget preserves the selected draw.

- **Delay can repeat.** Expand can pause on turn one. Expand2 can pause both on the first draw's turn and on the following turn. Either can pause again after a paid road through the sixth own roll. The free-road play marker blocks that exception. A full unspent turn closes the ordinary window. Track consecutive holds, elapsed turns to the first build and total interventions per game. Compare with a one-pause cap.
- **The threat gate uses visible points.** A rival at six stops the intervention. At five, even four private victory points do not change the answer. This protects information boundaries but leaves the risk from visible down-card counts unpriced. Test a separate guard based on public card counts and award proximity.
- **An exchange can drive the entire decision.** In a synthetic no-harvest case, one sheep, two wheat and two ore with an external ore and a ten-pip city score 3.0 for saving and zero for drawing. The rule ends the turn. Removing trade credit preserves the draw. No rival has promised that ore. Include the zero-credit variant and a trade-resistant field.
- **Stock arithmetic passed.** The linked recipe matched 405 explicit before-road and after-road import schedules using a 2:1 sheep port. This covers zero wood or brick supply, repayment into the bank and donor competition. The four-roll forecast holds the board fixed, drops forced-discard paths and discounts contested sites. It gives no direct credit for the new card's effect.

## Return placement

[Draft](../evaluations/goal_v3draft.py) scores legal second settlements using a fixed roll bank, the first site and visible placements. Only the return site grants startup resources. Seat order correctly includes roll 16 only for the fourth seat's fourth turn. The added score assumes one paid road to expand and sufficient bank stock. A funded recipe can lack a reachable destination. Check actual distance after the free road, later blocking and time to completed production. Compare the timing-only and scarcity variants separately. Draft has no local deadline check, so measure full setup latency and fallbacks under load.

Six synthetic checks passed with `python -m unittest tests.test_v3_growth_review`. This review ran no game simulations or ranked calls. The checks validate boundaries and payment arithmetic. Winning strength still requires paired games on fresh boards.
