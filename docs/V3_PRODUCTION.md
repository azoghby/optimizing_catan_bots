# Is production the key?

**Production growth by the sixth turn is a useful signal. Starting pips alone are much less informative.** In 384 local Auction V2.2 controls, seats above their three rivals’ average production at the end of each seat’s sixth turn won 104/189 games (55.0%). The rest won 52/195 (26.7%). The same comparison at setup was 43.5% vs 38.0%. The gap describes the position already reached. More buildings also score points, and good rolls can pay for more buildings.

## Where the production comes from

A pip means one expected card per 36 fair rolls, ignoring the robber and stock limits. A new settlement adds its entire gross yield. A city adds one extra copy of the upgraded settlement's yield, leaving the original copy under setup or new settlements. Rows are averages among seats reaching the specified own turn. Setup in each row uses the same surviving seats.

| Seat sample | Own turn | Seats | Setup | Added by cities | Added by new settlements | Total pips |
|---|---:|---:|---:|---:|---:|---:|
| Public leaders | 6 | 72 | 20.26 | 5.08 | 4.33 | 29.68 |
| V2.2 ranked | 6 | 20 | 20.50 | 3.85 | 4.10 | 28.45 |
| V2.2 local | 6 | 384 | 20.43 | 3.33 | 5.19 | 28.95 |
| Public leaders | 12 | 69 | 20.26 | 9.90 | 9.16 | 39.32 |
| V2.2 ranked | 12 | 18 | 20.50 | 8.89 | 8.00 | 37.39 |
| V2.2 local | 12 | 350 | 20.41 | 8.31 | 10.46 | 39.18 |

The leaders' turn-six gross production advantage over ranked V2.2 was 1.23 pips, about 0.14 cards over the next four rolls if buildings stay fixed. About the entire gap came from upgrades. Local V2.2 had more expansion yield, nearly catching the leaders by turn twelve. A [first-city experiment](V3_CITY.md) should count foregone expansion income as a cost. A city that merely shifts the production mix can still matter if it doubles scarce inputs, frees a piece or protects access, but the aggregate figures cannot price that.

| Eventual wins / losses | Setup pips | Turn 6 pips | Turn 12 pips | Turn 12 seats |
|---|---:|---:|---:|---:|
| Public leaders | 19.75 / 20.52 | 31.88 / 28.58 | 42.74 / 37.61 | 23 / 46 |
| V2.2 ranked | 19.17 / 21.07 | 27.67 / 28.79 | 38.50 / 36.83 | 6 / 12 |
| V2.2 local | 20.59 / 20.32 | 30.94 / 27.59 | 42.29 / 37.09 | 141 / 209 |

Leader winners added 7.04 city pips vs 4.10 for losses by six. Local winners gained more from settlements (6.47 vs 4.32) and cities (3.88 vs 2.95). At six, public leaders above their rivals’ mean won 17/36 vs 7/36 for everyone else. V2.2's 20 ranked games split 3/10 vs 3/10. The ranked sample has only six wins, so the strong local association should not be transferred directly. At twelve only games where all four seats reached that checkpoint support a relative comparison. The counts were 16/35 vs 6/32 for leaders, 4/8 vs 2/10 for ranked V2.2 and 85/155 vs 51/189 locally. Faster finishes can drop out. These descriptive checkpoints include turns that ended in victory. For a predictive check, requiring the game to be ongoing after all 48 table turns leaves 339 local boards. Auction won 80/150 above the rival mean and 51/189 otherwise. In all 384 live boards at round six, tying or beating the strongest rival on pips yielded 65/110 wins compared with 19/106 when trailing by at least 11 pips. The latter extremes omit intermediate gaps.

## What the dice actually paid

The following are cumulative cards per table roll through the seat's own checkpoint, averaged equally across seats. Expected yield uses the buildings present **before each roll**, including any upgrades actually paid for on prior turns. Dice surprise equals gross claims on the realized dice minus that expected yield. Blocked claims count the cards on a matching robber hex, including doubles for cities. The remaining unpaid claims measure the gap between unblocked claims and recorded payouts. These are accounting terms, not an alternate game without the robber.

| Public sample | Turn | Expected | Dice surprise | Blocked | Other unpaid | Paid |
|---|---:|---:|---:|---:|---:|---:|
| Leaders | 6 | .6480 | +.0087 | .0477 | .0000 | .6090 |
| V2.2 | 6 | .6348 | −.0113 | .0402 | .0000 | .5834 |
| Leaders | 12 | .8022 | −.0099 | .0640 | .0006 | .7277 |
| V2.2 | 12 | .7634 | −.0003 | .0576 | .0000 | .7055 |

Leader winners earned .644 vs .591 cards per roll through six. They had .012 more expected yield, .050 more favorable dice surprise and .010 more blocked claims. By twelve their advantage was .804 vs .690. Ranked V2.2 winners earned .543 vs .601 by six, then .787 vs .665 by twelve. These figures exclude starting cards, steals, trades and card effects. Gross-roll surprise is a descriptive deviation from a fair roll on each realized position. Conditioning on winning or survival selects for favorable rolls, and earlier production can finance the later exposure itself.

## Reproduction

Run `python -m unittest tests.test_v3_production` and `PYTHONHASHSEED=0 python -m evaluations.v3_production` in the local OpenHex research environment. The script verifies the [pinned public archives](V3_SHIFT.md), 72 seats from five leaders across 39 games and V2.2's 20 disjoint ranked games. It validates completed panel1/v3trade and trade256 comparisons and uses their 384 V2.2 controls once. Local traces contain builds but omit dice and payouts. The script reconstructs only initial board layouts and public building histories there. It performs no game simulations or hidden draw reconstruction. The same player can appear repeatedly and several leaders may share one game. Cohorts differ in opponents and board mix. These are descriptive comparisons, with no claim that forcing a particular upgrade would cause a win.
