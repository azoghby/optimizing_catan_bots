# Prune prices our own closing policy cannot accept

[Quote](../evaluations/goal_rquote.py) changes one seller decision in frozen Auction V2. The ordinary bidder and closer value the same terms differently. The bidder gives balanced exchanges a 0.12 preference and considers any hand-value gain above 0.025. The closer removes that preference, penalizes payments that cost more cards than they return, and charges for the counterparty’s points and estimated gain.

## Test an optimistic upper bound

For each candidate price, remove the parity ranking bonus. Evaluate [the actual confirmation formula](../evaluations/goal_v2margin.py) as if the partner had the lowest visible score at the table and gained no value. Every ordinary partner penalty is at least this large. In the same state, a price below 0.01 cannot clear the standard confirmation threshold. Preserve numerical ties. This is a bound on that formula only. A counter, a changed state or a tactical exception can still be valuable.

The filter applies only below seven actual points and only inside the existing ordinary price window. It uses the public score floor even if that seat cannot supply the requested resources. Remaining quotes retain their original relative order. Skipped prices cannot extend the current decision’s menu. Winning and Monopoly tactics, actual confirmations, counteroffers, risk checks and the offline player remain unchanged.

## Discovery observations

The first six ranked games generated 781 original offers, 44 with at least one acceptance and 25 direct deals. The filter identified 27 posted terms, with 11 positive answers and one counter but zero executions. We reconstructed the hero’s hand, public bank, board and scoring state using each completed game’s event prefix. The point of this calculation is to evaluate recorded terms. It does not predict responses to a changed price.

[Game six](https://openhex.io/games/5a1305c596994a72) accounted for 15 flagged offers. Twelve of 119 original offers got a positive reply but only three closed directly. The filter identified eight of the nine accepted originals later canceled, namely 52–54, 66–68, 168 and 213. It would leave offer 103 for the confirmation checks. This is distinct from the subsequent resale problem documented in [the inventory review](R_RETENTION.md).

In 200 [frozen stress traces](../evaluations/v2stress.py), 25,309 original menus reproduced the recorded ordinary top price. The candidate flagged 797 of those posted terms, including 562 one-for-one, 124 two-for-one, 108 three-for-two and 3 one-for-two. These prices drew 231 positive replies at the proposal level and 380 counter proposals. None produced a direct deal or a completed counter. Two exact numerical ties were retained after recomputing their full-precision scores.

Skipping an unsuccessful exchange may still remove a useful hand observation or change another player’s future behavior. The win-rate experiment is needed to assess that cost.

## Validation status

Five unit tests cover the rank bonus, price units, lower score bound, finite menu and endgame guard. The initial matched smoke sample reproduced the control in the Normal, Mixed and transfer fields. The laptop slept during the second board, 2910801. The queue resumed from nine completed pairs after power was restored. The frozen source hash starts with `7f116fe6b487`.

In the next three ranked games after discovery, seven of 515 original quotes fell below the upper bound. No flagged price received a positive reply or completed via counter. Among the remaining 508, 21 received an acceptance, 19 closed directly and four led to successful counters. The sample includes only decisions before the departure in game nine.
