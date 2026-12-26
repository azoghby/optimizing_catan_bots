# Could late rivals get the cards elsewhere?

In the [first 20 V2.2 games](AUCTION_V22_RANKED.md), **23 of 101 first late refusals** were followed by the active rival acquiring the full requested bundle from elsewhere before its first paid purchase or turn end. Fourteen used other players and nine used ports. Eighteen of those 23 rivals then bought something whose recipe included a requested resource. These observations support testing the [project-access hypothesis](V3_TRADE.md) with an explicit estimate of the cost of replacement. They cannot tell us what would have happened if we had traded.

## Incoming original proposals

Take the first explicit V2.2 response to an original proposal by a rival showing at least six points in each active turn. Count a counter once even if an explicit rejection followed. This reduces 825 responses to 135 turn observations. Silence and responses to counters are excluded. Visible points use buildings and the current award holders. Private card identities never enter the analysis.

| First response | All eligible responses | Turns | Games | First road | First settlement | First city | First draw | No purchase | Rival eventually won |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Reject | 764 | 101 | 19 | 12 | 2 | 5 | 17 | 65 | 41 |
| Accept | 43 | 19 | 9 | 3 | 3 | 0 | 3 | 10 | 7 |
| Counter | 18 | 15 | 10 | 2 | 1 | 0 | 3 | 9 | 3 |

Only **11 of 19** initial acceptances executed directly with us. In 10 of 101 refusal turns someone else filled the original order or a linked counter before the rival's first purchase. Broader replacement includes subsequent offers. In 16 refusal turns another player supplied at least one requested type and in 10 a port did so. No four-for-one bank import matched a request in that window. We ourselves subsequently supplied a requested type on three refusal turns.

| After first refusal | Turns | First purchase shared a requested type | Any settlement or city | Any draw | Rival eventually won |
|---|---:|---:|---:|---:|---:|
| Full bundle from others or maritime imports | 23 | 18 | 6 | 9 | 11 |
| Less than full from those sources | 78 | 10 | 2 | 8 | 30 |

Replacement sums gross imports and ignores subsequent exports. Port use means an observed two- or three-for-one import. Merely owning a port does not qualify. Paid purchases exclude free roads. Any building and draw columns overlap. The eventual winner repeats across turns, so these are counts of observed decisions involving the winner. They cannot be read as independent game outcomes.

## Executed trades

All 253 executions reconcile with the ledger. Of 164 on our turn, 28 involved a late rival. Two were censored because the game ended before that rival's next turn. Of 89 on rival turns, 26 involved a late rival and 24 were first fills for that turn. For each rival, start with the first late execution per table turn and observe through the end of that rival's current or next turn. This is a second view of overlapping transactions.

| Window | Observed | First road / settlement / city / draw / none | First cost overlaps supplied types | Any settlement or city | Any draw | Rival eventually won |
|---|---:|---|---:|---:|---:|---:|
| Our turn through rival's next turn | 26 | 8 / 3 / 2 / 5 / 8 | 15 | 6 | 10 | 6 |
| Remainder of rival's turn | 24 | 3 / 3 / 1 / 10 / 7 | 14 | 4 | 11 | 8 |

### Three previously identified losses

- **Game 3, trade 217.** Red showed eight points. We sold wood for brick and ore on turn 65. Red's next paid project was a road, with no maritime import before it. Red eventually won. V3trade would retain this price. A road opening an endpoint can still matter even when both sides gain.
- **Game 6, trade 664.** Red showed eight points. We sold sheep for two wood on turn 64. Red used a two-for-one port for wheat and built the winning settlement. Earlier, on turn 55, we had refused Red's ore request and Red imported ore at two-for-one and built a city. V3trade flags the sheep sale. A port may complete a different part of the same project.
- **Game 8, trade 156.** Orange showed six points. We sold ore for two wood on turn 67. On turn 70 we declined Orange's sheep request. Red supplied the sheep for two wheat on trade 164. Orange bought a development card, built two roads and eventually won. V3trade flags the ore sale. A rival who lacks one ingredient may trade for it later.

These cases helped motivate the rule. They provide no held-out evidence of its performance. Offers reflect selected prices, inventory, available projects and turn timing. Rejections can include unaffordable requests. A matching recipe cannot identify the individual card spent. Rolls, theft and other plays can intervene. Replacement itself is a later outcome and cannot serve as a decision-time feature. A useful future test would estimate alternative supply and the rival's cheapest achievable port payment from the public prefix, then compare that policy directly against V3trade on new boards.

## Reproduce

Run in the repository root with the cached public replays. Add `--rows` for per-observation records.

```sh
python -m evaluations.v3_ranked_supply
python -m unittest tests.test_v3_ranked_supply
```
