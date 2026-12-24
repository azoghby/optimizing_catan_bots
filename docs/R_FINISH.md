# Auction V2 closing hands

This isolated experiment compares [Sites](../evaluations/goal_v2sites.py) with [Finisher and Candidate](../evaluations/goal_rfinish.py). Both inherit the existing opening, negotiation, opposition model and search. Only Candidate adds a filter for off-turn sales. Neither changes the offline game or registers a ranked policy.

## Why revisit closing moves

In the archived local game `mixed-563188`, before record 449, a sheep port could fund a settlement on a 3-for-1 port. The new port then let six brick pay for two wheat and a winning city. Sites opened another trade. On `mixed-563064` at record 491 a sheep exchange paid for the third road needed to win. Sites offered wood for two sheep instead. These are examples of opportunities to finish immediately. An offer can still lead to a win.

The new search considers a settlement that cuts the current road holder, port acquisition followed by a second payment, three paid roads and a route up to four edges long with Road Building. A playable Year of Plenty consumes two actual cards from the projected bank. Monopoly uses the total outside the bank and our own hand, without assigning individual cards to opponents. An eligible Knight can supply the remaining Army points. Each sequence uses at most one development play. A pre-roll Road Building line must win without buying anything. No draw, theft or unaccepted offer supplies a required card.

At an active trade confirmation, the planner compares the original hand with each available accepted price. It cancels an open offer if the original hand already wins. Every subsequent prompt starts fresh. It rechecks the actual cards, board, port ratios, available pieces and development timing. The inherited short-line detector handles ordinary finishes when this extra search is skipped.

The geometry search is incomplete. It visits up to 24, 96, 84 and 48 distinct networks at successive depths, prioritizing longer existing roads. It can miss unusual paths through multiple ports, some interleaved builds and deep road connections. Finding a legal line is conditional on the projected rules matching the server. A bounded search may also fail to recover the continuation after the state changes.

## Protecting a closing hand

The additional off-turn rule only examines acceptances or counteroffers selected by Sites at eight or nine actual points. It estimates the chance of being able to pay for at least one of the existing short winning lines by our next roll. It sums the union of successful roll outcomes to avoid counting overlapping routes twice. The forecast accounts for the number of turns until ours, production by dice number, the robber's current location, public bank stock and existing port ratios. It declines when the original funding chance is at least 30% and the sale removes at least eight percentage points or breaks a fully funded hand. These thresholds are hypotheses.

On the saved local OpenHex scenario `2910226`, White has nine points, three ore, three sheep, one brick and a general port. Orange asks for one ore in return for sheep and brick. Sites accepts. Candidate declines. Three rolls remain through White's roll. Conditional funding falls from 78.80% to 69.08% with that trade. This uses only the filtered history before the decision. The [earlier refusal replay](V2_VALUE_AUDIT.md) establishes what happened on one particular continuation.

The forecast measures funding conditional on a stable board. A seven contributes zero income. No discard, theft, rival bank draw, site loss, new trade or rival victory is simulated. It omits the new longer routes and most development tactics from the off-turn estimate. The more precise active search still runs on the actual turn.

## Verification

Run `python -m unittest tests.test_rfinish tests.test_v2win` with the [research environment](AUCTION_V2.md). The 26 focused tests passed. The frozen source digest is `03e275e5f90a0018d567a1ba81e0ce578df0334470f966c843bbbb41e6adf445` (SHA-256).

For the archive, follow the [Sites replay procedure](V2_WIN.md#verification) for both validation and test. Include free-road prompts alongside rolls, turn ends and trade confirmations. Use every four-seat turn owner at six through nine actual points. Call `finish(state, hero, actions, gap)` and the original `secure(Sites(hero), game, actions)` before applying the recorded action. If either returns a move, branch on a copy with independent RNG seed 274. Recreate Candidate on each prompt for up to 16 actions and stop at victory or the first speculative action. For each extra line repeat with Sites. No posterior was supplied to either policy. Replay the original record alone on the archive state.

| Archive split | Boards | Eligible prompts | Original proofs | Combined proofs | Extra boards with a proof | Sites used a speculative move on extra prompts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Validation | 250 | 18,317 | 589 | 691 | 51 | 41 |
| Test | 261 | 19,780 | 579 | 679 | 45 | 54 |

All 1,370 combined proofs reached a legal win, with a maximum of ten steps. Of 202 extra proofs, Sites also won directly in 107. In the other 95, Sites proposed a player trade 90 times, drew a card three times and rolled twice. Those 95 prompts came from 42 boards. Several are repeated decisions in the same turn. The results measure execution and proof coverage. They cannot estimate the change in win rate.

The extra check alone took 0.015 / 11.19 / 31.38 ms at median / p95 / p99 on validation and 0.016 / 10.76 / 28.91 ms on test. Maxima reached 303.5 and 254.6 ms on shared hardware. These are incremental times before any fallback, projection or networking.

## Local OpenHex execution stress

A separate check used 256 new standard boards from seeds 90581100 through 90581355. For each board shuffle the turn order with `Random(seed)`, run setup through Normal, set a non-seven roll (2, 2), supply the acting player with seven wood, seven brick, four wheat and six ore, upgrade both original settlements, then build a random zero through six legal roads. Debit or refund the bank for every hand adjustment. Reuse that board for a 4 by 4 grid of positions with one through four points to go and either no additional development card, Monopoly, Year of Plenty or Road Building. Use hidden points to fill the difference and remove every injected card from the deck. Sample two through thirteen own resources and two through eight for the next seat, uniformly with replacement by type. Both the adapter and planner see only filtered public events and the hero's own cards. The setup interventions make these artificial positions and can invalidate a trade posterior. No inferred opponent resources were required to execute the proofs.

Of 4,096 states the original detector covered 879. The combined policy covered 1,689. All 1,689 won legally in the local OpenHex engine within eight actions, including 810 extra proofs. The additional first actions were 306 Road Building plays, 277 Year of Plenty plays, 216 Monopolies, eight paid roads and three bank trades. The incremental planner took 0.44 ms at median, 19.09 ms at p95, 40.05 ms at p99 and 99.84 ms maximum. This stress test deliberately overrepresents development plays and tightly funded endgames.

## Fresh four-player games

The independent local pilot ran 160 matched boards using seeds 90582000 through 90582159, seat `i % 4`, and four-seat blocks cycling Normal, Mixed, Transfer and Ladder. It used the local Seat adapter, ordinary action validation and separate matched random streams. When Candidate returned a finish or declined a sale, a shadow Sites seat decided on the same filtered view and history. Agreement included the saved theft target. Until the first disagreement the two policies shared execution. Every divergent board was replayed in full with Sites. Nine additional identical boards, selected by `i % 19 == 0`, also matched on rerun after excluding timing and search counters. In total this ran 160 Candidate games and 25 separate Sites games. For a full independent rerun use `evaluations.goal_arena.play((name, 90582000+i, i%4, ("normal", "mixed", "transfer", "ladder")[i//4%4], True))` for names `v2sites` and `rfinish`.

| Field | Boards | Sites wins | Candidate wins | First decision differed |
| --- | ---: | ---: | ---: | ---: |
| Normal | 40 | 12 | 14 | 5 |
| Mixed | 40 | 14 | 14 | 1 |
| Transfer | 40 | 22 | 22 | 7 |
| Ladder | 40 | 16 | 16 | 3 |
| Total | 160 | 64 | 66 | 16 |

The gain was 1.25 percentage points with two favorable flips and no losses. The two-sided exact paired binomial p-value is .50. Both gains were in Normal games where an immediate Monopoly replaced a proposal. On 90582096, turn 49, Red took brick instead of offering sheep for wheat. On 90582147, turn 60, Orange took wheat instead of offering three wheat for sheep. Eleven first divergences were finish actions and five were sale refusals. None of the five sale refusals changed whether the hero won. The median game p95 decision time was 37.76 ms and the slowest hero action took 444.07 ms, including shadow checks. The pilot does not establish an improvement in win rate or justify promoting the sale rule.

### What if the old offers are answered?

For the 95 archived prompts where Sites first needed an uncertain action, fork Sites twice. In one branch reject all new player offers. In the other accept each affordable offer and reject unaffordable ones. Do not send counters. Keep decisions at a pending confirmation legal in both branches. Stop upon victory, a development draw, a roll, passing or 100 actions. No branch hit the cap.

Sites still won directly under both responses on 64 of the 95 prompts. It won only with acceptances on 17, only with rejections on four and in neither branch on ten. Deduplicating by the earliest such prompt on each board gave 26, 11, one and four respectively across 42 boards. Those four could still have won with a lucky draw or roll. This check explains why extra tactical coverage translates to fewer additional wins than the raw proof count might suggest.
