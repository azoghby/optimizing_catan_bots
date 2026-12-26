# One round toward a first city

Two opt-in policies compare a one-time pass with carrying a plan into the next turn. Neither changes Auction V2.2 or offline play.

## Why this decision

In the first six own turns of the 384 completed V2.2 controls from panel1 and trade256, 246 reached a third settlement compared with 44 of 72 archived public leader seats. Only one of those 384 controls chose a city and none chose a development purchase when an additional settlement was already funded with bank and at most one connected road and remained unbuilt that turn. A universal settlement priority has little room to help.

The larger difference was opening purchase order. For each leader seat, take the eight closest control boards by summed absolute differences in initial pips by resource, twice the second settlement grant by resource, seat index and best gross expansion pips within one road. Count purchases by own turn six. Matched controls bought a development card as their first non-road investment 68.2% of the time against 44.4% for leaders. They built a city by turn six 26.6% of the time against 41.7%. Resampling the 39 public games 3,000 times with fixed local matches gave a local minus public interval of −26.9 to −4.1 percentage points for the city comparison. These selected samples differ in opponents, resources and trading conditions. Matching does not establish that changing the purchase improves winning chances.

Before the first settlement or upgrade, 119 of 384 controls bought a development card while within two inputs of a city and did not grow on that turn. Of those, 93 had fewer than seven cards, a home with ten gross pips or more, and an increase of at least two in the city shortfall after buying. Some were later purchases. The intervention below has tighter conditions. These historical counts are for exploration only.

## Two matched entries

Both policies consider replacing V2.2's first development purchase with end turn, once, during the first six own rolls. Require exactly two actual points, no held or played development cards, a normal four-player ten-point post-roll prompt and no rival with seven plausible points counting all unplayed cards. Check that the hand holds a development recipe, is below both seven and the discard limit, and lacks one or two raw city inputs. Spending on the card must increase the city shortfall by at least two after current port prices and bank stock, including the recipe returned to the bank.

Require a settlement with at least ten **unblocked** pips, no funded production build, and no qualifying contested expansion within one input of payment. Contested sites use the [expansion evaluator](V3_EXPAND.md) with at least five unblocked pips and a rival occupying distance within one road. A pass can still lead to discarding after further production. The rule gives up other actions this turn and assumes no benefit from a particular hidden draw.

- **v3hold** leaves everything after that one pass to V2.2.
- **v3city** uses the same entry. On intervening turns, it can reject a sale or counter that increases the city shortfall. It preserves deals funding a settlement and does not veto a trade when already over the discard limit. On the next turn, it can prioritize a proven city payment, including a legal bank import, or make one equal-size offer from spare cards for the exact one or two missing inputs. The [growth offer](V2_GROWTH.md) requires a single supplier in at least half of that supplier's sampled worlds and a gain in the base valuation. It must be the first bid of the turn. Auction handles acceptance, confirmation and subsequent offers. The plan can replace a draw, pass, bid or bank payment. A selected build, development play, forced move or trade confirmation stays intact. Every decision checks current conditions again.

The bridge recreates seats. An observer cannot tell whether an earlier end turn was a forced policy change. Both policies consume the first own turn end with the small recipe and raw shortfall above. A natural pass satisfying those hand conditions can therefore start a continuation, even if earlier board conditions would have precluded changing a purchase. The next own turn end irreversibly closes the window. A development purchase, settlement or city also closes it. There is no second forced pass. Compare full games including natural starts and separate their frequency when interpreting a paired outcome.

## Reliability and scope

Use the filtered OpenHex prefix and require V2.2's own validated observer memory to match the current game and action count. The observer reconciles public transfers against bank stock, hand totals and the acting hand. A separate opening ledger checks two setup homes, roll and turn-end ordering, received and paid resources, both sides of exchanges, Monopoly losses and involved thefts. A missing theft identity, negative holding, unavailable memory, mismatched hand or incomplete turn fails closed. The rule reads no hidden rival identity or deck order. Two points, no development plays and a maximum of twelve cards on follow-up keep immediate winning lines outside the intervention. A 20 ms cooperative allowance after V2.2 preserves the original move when exhausted. This is a fallback, not a hard limit on total latency.

## Dry replay

In the standard OpenHex research environment run

```sh
nice -n 12 python -m unittest tests.test_v3city
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 nice -n 12 python -m evaluations.goal_v3city
```

The command preflights completed controls, replays their recorded actions only and reproduces V2.2's decision on eligible filtered prefixes. It checks the first changed action with the reference validator without executing it. It stops at the first change, purchase or growth, or at the end of the continuation window. Forced pending prompts are excluded. A new isolated seat cannot reconstruct the remembered target from a preceding robber move. Timing covers the extra rule at checked prompts, excluding V2.2's decision and archive processing.

| Control sample | First draws with hand condition | Changed to pass | Natural qualifying passes | Extra first changes after natural pass | Extra median / p95 / peak ms |
|---|---:|---:|---:|---:|---:|
| panel1, 128 | 27 | 22 | 3 | 2 | 0.307 / 0.859 / 3.568 |
| trade256, 256 | 50 | 41 | 7 | 3 | 0.148 / 0.753 / 3.282 |

No checked prompt lacked observer memory, no reproduced incumbent differed and all proposed first changes passed reference validation. The common entry changed **63/384** boards (16.4%). The continuation added two original bids, two direct city purchases and one rejected offer on otherwise unchanged histories, bringing **v3city to 68/384** (17.7%). The archived paths cannot reveal whether a follow-up after a newly forced pass succeeds. Evaluate that with future paired games against V2.2 and the bare-pass comparator, measuring same-board changes in wins, paid upgrade timing, settlement access, discards, trade volume and development timing. No win improvement is inferred.
