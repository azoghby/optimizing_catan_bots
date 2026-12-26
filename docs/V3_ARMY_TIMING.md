# Buying development cards during the army race

**The strongest public seats bought more in close army races as the game progressed.** On own turns 7–12 they bought .410 cards per turn when close and .264 when three or more Knights behind. From turn 13 onward those rates rose to .667 and .378. Auction V2.2 already slowed down when far behind late. Whether it should redirect more midgame spending toward a contested award deserves testing. The data cannot distinguish buying for Knights from buying for hidden points, tactical cards or hand management.

## Timing and controls

The table gives purchases divided by own turns starting with development stock. Multiple buys count. Race state is fixed **before** the active player's first move, including a possible pre-roll Knight. Close means at least one Knight has been played at the table, the seat does not own Largest Army and it is at most one Knight behind the maximum. This includes an unawarded leader. The other categories are disjoint.

| Public seats | No Knights yet | Close | Two behind | Three or more behind | Holds army |
|---|---:|---:|---:|---:|---:|
| Five leaders | 63/292 | 158/413 | 50/172 | 48/143 | 35/78 |
| V2.2 opponents | 38/282 | 111/319 | 44/127 | 55/167 | 30/61 |
| V2.2 | 31/97 | 40/107 | 16/40 | 8/34 | 15/41 |

Pooling across game stages hides the gap. Large deficits occur later when players typically have greater income.

| Cohort and phase | Close | Three or more behind |
|---|---:|---:|
| Leaders 7–12 | 89/217 | 14/53 |
| Leaders 13+ | 40/60 | 34/90 |
| V2.2 opponents 7–12 | 73/172 | 23/61 |
| V2.2 opponents 13+ | 25/47 | 31/93 |
| V2.2 7–12 | 21/58 | 4/6 |
| V2.2 13+ | 6/14 | 4/28 |

One sensitivity check uses each far-behind turn once. It takes the mean of close turns at the same own-turn index, with the same presence or absence of earlier unplayed development cards, across at least four other games. On 117 of 143 qualifying leader turns from 24 games, the close rate was .639 versus .316 behind. Removing purchases made **after already taking the award that turn** from the close numerator leaves .550. For V2.2's opponents, 121 of 167 turns yielded .580 vs .380, or .518 close with those purchases removed. Only six V2.2 turns had comparable support. No reliable V2.2 matched estimate follows. Reused controls, income, score, ports and which games survive to later turns all limit interpretation.

## What a purchase visibly became

Ignore all archived purchase identities, including those exposed by replay serialization. Only attribute a Knight to a particular draw if the player bought exactly one card, ended that turn holding only that card and visibly played a Knight on the next own turn. This remains valid if an older card was played during the buying turn or another card was bought the next turn. A fresh purchase cannot be played immediately. A held card could still be a Knight.

| Cohort | All draws | Game ended before next own turn | Mixed or multiple cards | Isolated with follow-up | Knight played | Of those, took army |
|---|---:|---:|---:|---:|---:|---:|
| Leaders | 354 | 31 | 191 | 132 | 47 | 7 |
| V2.2 opponents | 278 | 20 | 146 | 112 | 45 | 6 |
| V2.2 | 110 | 8 | 65 | 37 | 17 | 2 |

For leaders, 47/132 isolated draws (35.6%) produced an observable next-turn Knight. Another 15 revealed other plays and 70 remained unknown. This is a selected play rate, not a Knight draw probability. Of 51 isolated leader draws bought while close, 17 showed a Knight and seven took army. Of 14 while far behind, four showed a Knight and none took army. The latter award is mechanically unreachable with a single play. Across all turns leaders took army 25 times, including 18 that cannot be attributed by this one-turn rule.

## Wins and losses

| Cohort | Close draws/turns | Three or more behind | Next-turn Knights/isolated draws | Immediate awards from those Knights |
|---|---:|---:|---:|---:|
| Leaders, 24 winning seats | 57/145 | 12/43 | 17/51 | 2 |
| Leaders, 48 losing seats | 101/268 | 36/100 | 30/81 | 5 |
| V2.2, 6 winning seats | 21/46 | 3/9 | 9/16 | 1 |
| V2.2, 14 losing seats | 19/61 | 5/25 | 8/21 | 1 |

Leader winners and losers bought at similar rates while close. Their confirmed next-turn Knight plays were also similar. V2.2's winning seats bought more during close races, but six winning seats are too few to separate strategy from production advantages. A useful future comparison would isolate an affordable next-turn army challenge against the best available production build, accounting for an already playable Knight and the rival's opportunity to increase its lead. A blanket boost to purchases or a ban on drawing from behind is unsupported.

## Reproduction

Run `python -m evaluations.v3_army_timing` in the research environment. The script verifies the [pinned public replay groups](V3_SHIFT.md), covering 72 leader seats in 39 games and 20 separate V2.2 games with 60 opponents. All own turns through game end count here, including terminal turns. Purchase rates exclude 43 leader, 46 opposing and 16 V2.2 turns with empty stock at the start. Follow-up can occur after the deck empties. Public plays and award events alone determine the revealed outcomes. Games, seats and turns are correlated. The analysis is descriptive and uses no simulations.
