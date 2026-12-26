# When delaying a development draw changed the game

**The first-draw pause moved construction forward on five of eight affected boards. All five kept the same winner status for Auction.** The three additional wins came from two unchanged first-build dates and one slower opening. The four-turn income comparison offers no simple explanation for those wins. Treat the pause as a separate experiment.

## Three comparisons against the same control

The completed panel2 archive used revision `fd50d730`, seeds 131005000–131005127. Auction V2.2 won 47 of 128 controls. Every first difference changed a direct draw into an end turn. We checked the manifests, reports, trace digests, first differences, seat assignments and common controls. Exact paired two-sided probabilities are unadjusted. These small counts came from a larger screen.

| Policy | Wins | Gains / losses | First build earlier / same / later | Added buildings | Draw difference | Production difference | Paired p |
|---|---:|---:|---:|---:|---:|---:|---:|
| [First draw](V3_EXPAND.md) |50|3 / 0|5 / 2 / 1|+2|−4|+7|.25|
| Second draw |48|1 / 0|3 / 1 / 1|+3|−7|+6|1.00|
| [First turn, no trade credit](V3_PATIENT.md) |49|2 / 0|1 / 2 / 0|0|−1|−8|.50|

First build means the first settlement or city after the decision, even outside the measurement window. Added buildings, development purchases and hero production are totals over matched windows from the decision through the next 16 table rolls, including subsequent actions on the sixteenth roll's turn. The player has four more ordinary turns in that window. A city counts once as an upgrade. Production counts actual resources paid by the bank on rolls. It excludes trade, theft and development effects. The separate net column below counts player trade receipts minus payments. The same rolls can pay differently after a robber move or a different expansion.

All three v3patient traces exactly matched the corresponding v3expand traces on 030, 047 and 051. The two gains are the same games. The first and second experiments share two boards at different prompts, 021 and 113. In total there are 13 different interventions on 11 boards. Do not add the wins or treat the 16 changed comparisons as independent trials.

## What changed in the wins

- **047, first draw.** Both arms built a city on turn 8 and a settlement on 20. The pause produced four fewer cards in the measured window. Later Orange reached four upgrades instead of two and took Longest Road on 44 to finish.
- **051, first draw.** Both arms settled on 8 and gained Largest Army on 20. The pause added a settlement on 16 instead of waiting for the upgrade on 20. Production was one card lower. Both eventually built three settlements and two cities. Only the winner drew a hidden point.
- **064, first draw.** The retained hand went into a draw on 5. The first settlement slipped from 9 to 13, with no difference in early production. Red later secured Largest Army on 53 and completed two upgrades. The control never took Army and upgraded once.
- **108, second draw.** Red settled on 13 instead of 33. It still collected the same production over the measured window. The trial finished with three settlements beyond setup, one upgrade and two drawn VP cards. The control added one settlement, two upgrades and no hidden points. Both reached Army, earlier in the control.

The divergent paths redistribute cards from shared purchase and theft streams. Public award history and the hero's later purchases are outcome labels only. They cannot prove that waiting caused a favorable later draw.

## All changed prompts

Board suffixes follow seed 131005000. The letters D, R, S and C denote a development purchase, road, settlement and city. Numbers are table turns. The two versions show only those purchases. Income and net show trial minus control. “Same” includes both joint wins and joint losses.

| Draw | Board | Turn | Control | Pause | Income | Net | Outcome |
|---|---|---:|---|---|---:|---:|---|
| 1 | 021 | 6 | D6 D10 D18 | S10 D14 R18 D18 | 2 | 3 | Same |
| 1 | 030 | 3 | D3 R11 R11 S11 S15 D19 | R7 S7 C19 | -3 | 1 | Same |
| 1 | 047 | 4 | D4 R4 C8 R12 S20 | C8 R12 D12 S20 R20 D20 | -4 | 3 | Gain |
| 1 | 051 | 4 | D4 S8 D12 D12 C20 | S8 D8 D12 D16 R16 S16 | -1 | -1 | Gain |
| 1 | 064 | 1 | D1 R5 S9 R17 | D5 R9 S13 | 0 | 2 | Gain |
| 1 | 113 | 2 | D2 R10 D10 S18 | C6 R14 R18 R18 | 6 | -1 | Same |
| 1 | 118 | 3 | D3 S15 D15 R19 | S7 D11 R15 D19 | 2 | -2 | Same |
| 1 | 120 | 1 | D1 R9 C9 | C5 C9 R13 D17 | 5 | -1 | Same |
| 2 | 021 | 10 | D10 D18 S26 | D14 D22 | 0 | 3 | Same |
| 2 | 091 | 8 | D8 S12 C16 D20 R24 S24 D24 | S12 C12 D16 D20 C24 R24 | -2 | 0 | Same |
| 2 | 108 | 5 | D5 D9 D17 R21 | D9 R13 S13 R17 | 0 | 2 | Gain |
| 2 | 110 | 7 | D7 D11 D15 D23 | C15 D19 C23 | 5 | -1 | Same |
| 2 | 113 | 10 | D10 S18 R22 S26 | S14 R18 S22 C26 | 3 | 1 | Same |

The largest early production gain came on 113's first draw. Five more cards were discarded in the same window. On 120 the pause produced five extra cards and two early cities, yet Red still lost. Board 021's first-draw pause moved the first settlement from 26 to 10. Pausing the second draw instead pushed it back to 30. Delaying a draw is sensitive to the current recipe and to the timing of the first expansion.

## One isolated extension

The [territory candidate](../evaluations/goal_v3territory.py) tests whether the opening opportunity begins when the first recipe is in hand, even if the first roll alone did not provide it. It extends the patient rule through four own rolls. It checks a filtered resource ledger, verifies that the reconstructed hand equals the acting seat's current hand and closes the window after any earlier own turn ended with the recipe intact in a hand below seven. This also releases the rule after one pause when the bot is recreated on every decision. A natural pass with seven or more cards cannot have been caused by this rule. No repeated passes are possible given a complete history.

Only a V2.2 first draw at two visible points can change. Keep the prior public threat veto, require a hand below the discard threshold and suppress a hold if already able to finance a production project. Compare the expected best productive settlement, connected road and settlement, or city on the next turn under four ordered fair rolls. Use current robber, simultaneous stock claims, integer port rates, race discounts and no credit for hypothetical player trades. Require at least 1.5 additional adjusted pips from saving, equivalent in scale to half a card across the next 12 rolls if the gain persists. This is a heuristic, not expected card income. The score includes adjusted site quality and future plans may change. Timeouts keep the original action under a cooperative 40 ms extra budget.

Across the 84 first draws before growth on panel2 controls, the frozen no-search bot reproduced every proposed intervention and the candidate returned seven legal pauses. Three are the patient cases, four are new. On 017 and 049 the control already grew on its next turn. On 095 it bought three more cards before a road on 36, then drew again and settled on 52. On 107 it bought another card on 16 and first upgraded on 28. This is better coverage of delayed openings than the three opening-only pauses. Its exposure is still below v3expand's eight changes, with only three cases in common. The rule and threshold were designed using these same histories. No win gain is estimated. Do not promote without independent matched games.

The diagnostic's additional forecast time over the 84 first prompts was 5.68 ms median, 12.77 ms p95, 30.98 ms maximum, excluding the base decision and reconstruction, with the cooperative cutoff disabled for measurement. These are local timings. No policy games were run.

## Reproduction

Use the [patched environment](OPENHEX.md) and only the three completed comparison directories in panel2.

```sh
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m evaluations.goal_v3territory_audit
python -m unittest tests.test_v3territory tests.test_v3expand tests.test_v3patient
```
