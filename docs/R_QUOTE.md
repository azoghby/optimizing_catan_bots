# Prune prices our own closing policy cannot accept

[Quote](../evaluations/goal_rquote.py) changes one seller decision in frozen Auction V2. The ordinary bidder and closer value the same terms differently. The bidder gives balanced exchanges a 0.12 preference and considers any hand-value gain above 0.025. The closer removes that preference, penalizes payments that cost more cards than they return, and charges for the counterparty’s points and estimated gain.

## Test an optimistic upper bound

For each candidate price, remove the parity ranking bonus. Evaluate [the actual confirmation formula](../evaluations/goal_v2margin.py) as if the partner had the lowest visible score at the table and gained no value. Every ordinary partner penalty is at least this large. In the same state, a price below 0.01 cannot clear the standard confirmation threshold. Preserve numerical ties. This is a bound on that formula only. A counter, a changed state or a tactical exception can still be valuable.

The filter applies only below seven actual points and only inside the existing ordinary price window. It uses the public score floor even if that seat cannot supply the requested resources. Remaining quotes retain their original relative order. Skipped prices cannot extend the current decision’s menu. Winning and Monopoly tactics, actual confirmations, counteroffers, risk checks and the offline player remain unchanged.

## Discovery observations

The first six ranked games generated 781 original offers, 44 with at least one acceptance and 25 direct deals. The filter identified 26 ordinary posted terms, with 11 positive answers, no counters and zero executions. We reconstructed the hero’s hand, public bank, board and scoring state using each completed game’s event prefix. The point of this calculation is to evaluate recorded terms. It does not predict responses to a changed price.

[Game six](https://openhex.io/games/5a1305c596994a72) accounted for 15 flagged offers. Twelve of 119 original offers got a positive reply but only three closed directly. The filter identified eight of the nine accepted originals later canceled, namely 52–54, 66–68, 168 and 213. It would leave offer 103 for the confirmation checks. This is distinct from the subsequent resale problem documented in [the inventory review](R_RETENTION.md).

In 200 [frozen stress traces](../evaluations/v2stress.py), 25,309 original menus reproduced the recorded ordinary top price. The candidate flagged 797 of those posted terms, including 562 one-for-one, 124 two-for-one, 108 three-for-two and 3 one-for-two. These prices drew 231 positive replies at the proposal level and 380 counter proposals. None produced a direct deal or a completed counter. Two exact numerical ties were retained after recomputing their full-precision scores.

Skipping an unsuccessful exchange may still remove a useful hand observation or change another player’s future behavior. The win-rate experiment is needed to assess that cost.

## Validation status

Five unit tests cover the rank bonus, price units, lower score bound, finite menu and endgame guard. The initial matched smoke sample reproduced the control in the Normal, Mixed and transfer fields. The laptop slept during the second board, 2910801. The queue resumed from nine completed pairs after power was restored. The frozen source hash starts with `7f116fe6b487`.

## Follow-up games

In games seven through twelve, ten of 940 original quotes fell below the upper bound and reproduced as ordinary top prices. One received a positive reply and three drew counters. None closed. Game nine contributes decisions only up to the departure.

Reconstructing each flagged ordinary menu corrected the initial discovery estimate from 27 to 26. The raw formula would also flag game three offer 29 and game ten offer 46. Both came from the separate Monopoly tactic and bypass the ordinary menu. The [successful recovery in game ten](R_RETENTION.md) shows why projecting this bound onto all outgoing prices would be misleading.

## Matched pilot

**Keep frozen Auction V2.** Quote won 74 of 192 games against 77 for the frozen control. Six boards became wins and nine became losses. The estimated difference was −1.56 percentage points with a paired 95% bootstrap interval of −5.73 to +2.08 points and a two-sided exact McNemar p-value of 0.607. This sample does not support a strength improvement.

| 64 games per field | Frozen wins | Quote wins | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| Normal | 24 | 22 | 2 | 4 |
| Mixed | 20 | 18 | 2 | 4 |
| Transfer | 33 | 34 | 2 | 1 |

The filter reduced original offers from 128.68 to 126.05 per game, a paired change of −2.63 with an approximate 95% interval of −4.56 to −0.69. Own-turn completed deals changed from 11.58 to 11.80, with the interval for the difference spanning zero. The mean per-game hero p95 was 49.1 ms, with a maximum observed decision of 600.2 ms. The control was archived under different system load, so latency is descriptive only.

The pilot reused matched control boards 2910800–2910927, alternating four Normal and four Mixed games, and 3010128–3010191 for Transfer, with seats rotating every game. The first board in each field reproduced the control's outcome, actions, market counts and search statistics. Win intervals resample the 192 paired boards with replacement 5,000 times using seed 441. The simulator fixes separate dice, deck and theft streams. A change in proposal history may still change later search samples.

Games thirteen through fifteen added 354 original quotes. Five more ordinary prices would change, with no positive replies, one counter and no completed deals. Across the first fifteen games the reconstructed menu filter therefore identified 41 ordinary prices, twelve with a positive reply and none executed.

I reran both arms on all fifteen boards that changed our win result and on board 2910801. All 32 runs reproduced the archived winner, hero, turns, action counts, market totals, hero moves and search statistics. I aligned events through the last observed hero decision, ignoring unexecuted negotiation messages and normalizing the order of the two parties in a completed deal. On six of the fifteen changed boards, the first differing economic event involved a trade between two rivals. Five involved a deal with us, three a robber or theft action and one another purchase decision. Board 2910801 showed no economic divergence. These observations caution against attributing each win change directly to the value of the skipped offer.

Games sixteen through eighteen added 441 original quotes. Thirty more ordinary prices would change. Four drew positive replies and none closed. Game eighteen offer 36 was a separate Monopoly sale. It sold ore for wheat, recovered five ore and enabled a city on the seventh roll.
