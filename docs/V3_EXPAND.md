# Testing an early pause before buying development

**Two separate research policies.** [V3expand](../evaluations/goal_v3expand.py) changes only the first draw. [V3expand2](../evaluations/goal_v3expand2.py) changes only the second, even if the first was on the same turn. Both inherit Auction V2.2 unchanged outside that purchase. Neither has full-game validation.

## Question

[The style audit](V3_STYLE.md) found that Auction frequently bought development first despite having wood, brick, wheat and ore production. On those starts, just one of the six Auction seats that bought development first built a settlement or city by turn six. Twelve of 15 comparison seats did. Would preserving the second bundle of sheep, wheat and ore be enough to recover growth while retaining the first card? These openings include Auction wins. The comparison motivates a test and does not diagnose the losses.

[The V2 growth experiment](V2_GROWTH.md) lost 13 paired wins and gained nine on 384 boards. It changed incoming trade decisions, bidding, bank actions and spending together. The separate [V3growth experiment](V3_GROWTH.md) bought more cards on closed boards. The two challengers here leave the offer process and all bank choices alone.

## Rule

- Start with an actual direct draw selected by V2.2 in a standard four-player game. Require two visible points, no rival at six visible points, at most six own rolls, and the right number of cards held plus played. Only our own cards and public information enter the score.
- Identify productive upgrades with at least eight unblocked pips and expansion sites with at least five. Check connectivity, edge ownership, remaining pieces and the settlement distance rule. Count new resource types up to two extra pips. For a build deferred to next turn, multiply site value by 0.35 if a rival can build on the site or next to it now, or 0.75 if one more road is needed. These are heuristic race discounts. A city does not need a race discount.
- Leave the draw alone if both the card and a qualifying project are already affordable. When only the project is affordable, build directly if all ingredients are in hand. For a linked expansion the first action is the road and both recipes must be funded. Reevaluate the next prompt. Never substitute an unverified bank action or a speculative road.
- Otherwise compare saving and drawing through four ordered fair rolls. Use public simultaneous claims, bank depletion, whole port lots, current robber and the returned cards from each payment. Paying for the first road can return the wood or brick needed for an import before settlement. Stop credit on forced discard. For each outcome count only the most valuable feasible project. A project one card short receives 30% credit if another player has that input in aggregate and we could trade a spare card one for one. This is a sensitivity assumption about future negotiations. No new offers are emitted.
- Hold only if the saving score reaches 2.0 adjusted pips and exceeds the draw score by at least 1.8 pips. These cutoffs are exploratory. An initial stricter screen without trade credit and thresholds 3.0 and 2.7 changed zero of the 16 ranked first draws and one of 118 stress first draws. The final thresholds and credit were selected after inspecting those development positions.
- Never pass with a playable card, already funded building path or hand at the discard limit. The first-draw hold is confined to turn one or a turn with a paid road. The second-draw hold is confined to the draw turn, the following turn or a turn with a paid road. After one unspent turn the hold must therefore release. Playing Road Building cannot reopen the paid-road exception. Incomplete calculations keep the incumbent under a cooperative 40 ms additional budget.

## Conditional coverage

The [audit](../evaluations/goal_v3expand_audit.py) reconstructs first and second purchases before any city or settlement, preserving original decisions between probes. It uses the [20 ranked V2.2 games](AUCTION_V22_RANKED.md) and [200 old Sites traces](V2_STRESS.md), seeds 96230000–96230199. The reconstructed ranked state is filtered to the acting seat. The audit reestablishes the cooldown of cards bought on this turn before generating legal actions. With public memory and search disabled, V2.2 chose the recorded draw at every reported prompt. The old comparator is V2growth's purchase guard on the identical draw with new bids disabled. The incremental column counts new holds where that guard kept the draw. No-swap sets the prospective trade credit to zero.

| Archive and purchase | Probes | V2growth holds | New holds | Incremental | No-swap holds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ranked first | 16 | 2 | 3 | 2 | 2 |
| Ranked second | 10 | 1 | 3 | 2 | 3 |
| Sites first | 118 | 14 | 26 | 13 | 9 |
| Sites second | 58 | 3 | 4 | 3 | 1 |

The ranked first-draw rule paused in games 2, 8 and 20. The second-draw rule paused in games 8, 11 and 20. Game 8 illustrates why they are separate. White could keep a hand of one sheep, four wheat and one ore on its first draw or buy one card and pause before its next draw on the same turn. Each recommendation assumes its recorded prefix. Neither presumes the second opportunity would survive a changed first move.

All archived interventions were legal turn ends. No immediate build substitution occurred on those paths. Unit tests exercise that branch, including an engine-checked road followed by a connected settlement. The largest sensitivity is future trade availability. Of the 26 first-draw holds in Sites, 17 depended on credit for a potential exchange. Compare against zero credit in a trade-resistant field before interpreting a gain. The estimate omits actual rival willingness, future theft, changes to board ownership or robber, new card effects and the value of an earlier Army. It is neither a calibrated probability nor a validated win improvement.

One local diagnostic measured added calculation time in milliseconds without the deadline. Across Sites first purchases, p50/p95/p99/max were 6.25/16.04/18.70/22.19. Second purchases measured 0.45/13.95/16.72/28.39. These timings exclude action generation, observation and incumbent search. Other runs under contention exceeded 40 ms, so measure live fallbacks in any paired screen.

## Reproduce

Use the [patched local environment](OPENHEX.md) with existing caches. The second command reads both archives and never runs a continuation.

```sh
python -m unittest tests.test_v3expand tests.test_v3_style
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m evaluations.goal_v3expand_audit
```
