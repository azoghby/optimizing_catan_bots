# Defending against a second award

This study asks when an opponent can add Longest Road to Largest Army, or vice versa, and whether we can actually change that outcome. [Guard](../evaluations/goal_rguard.py) inherits Sites and remains isolated from offline and ranked play.

## Two frozen Auction V2 losses

On [1146ff3a3114422a](https://openhex.io/games/1146ff3a3114422a), Nimbus took Army with its third Knight between rolls 37 and 38 and then added settlements on rolls 42 and 46. By our turn on 47 it needed only one road to claim the vacant award. Orange claimed Road on 48. Our Knight targeted Nimbus before roll 51. The seven then led to a theft from Blue and our city. On that board Orange had five contiguous roads, Nimbus four, and our longest length was two. Nimbus had **nine distinct two-edge routes** to take the award. We had no available settlement and needed at least four new edges to claim Road ourselves. A second theft from Nimbus could not have taken away the Road Building card it later used to win after roll 54. That identity was hidden before play. Targeting Blue was defensible because the stolen ore helped our city.

On [48fa4adb44cb4c4c](https://openhex.io/games/48fa4adb44cb4c4c), White secured Army after roll 52. On roll 65 Red held length six, White had length four and we had length two. The geometry search found twelve three-edge captures for White. Our two free roads could not raise Red's six. White eventually combined two free roads with a 4-for-1 wheat exchange and a paid road. An extra development card opportunity came from our ore sale after roll 61. The replay cannot establish that a specific purchased card caused the winning line.

These are examples of early warning opportunities. Neither replay supports a claim that the last robber or road decision could reliably have prevented the loss.

## Completed replay audit

The local sample contained 100 distinct completed standard four-player games with a ten-point target and no departures in the cached competition directory. The sample includes historical games and multiple appearances by the same bots. It does not represent every leaderboard opponent.

Of the 100 winners, 42 held only Road, 23 only Army, 23 both, and 12 neither. Seventeen of the 23 dual holders earned Army first. At the end of their previous turn, 12 of those 23 winners held Army within three length units of taking Road. Three held Road one Knight from Army with at least one development card down. Six already had both. The two new baseline losses both involved Road Building in the last turn. That happened in only two of the 23 archived dual-award wins.

For each seat, use its first completed turn at six to eight public points with exactly one award. The warning is public. An Army holder is near if its road length is within three of the higher of five or one beyond its strongest rival. A Road holder is near if it needs one additional Knight to lead outright with at least three and has a card down. Count longest trails by distinct edges, stopping at opposing buildings. No future card identity contributes. This simple warning omits road joins and inventories.

| At the first qualifying turn | Seats | Won with both | Won overall | Won within two rounds |
| --- | ---: | ---: | ---: | ---: |
| Near the other award | 58 | 12 | 18 | 9 |
| Further away | 161 | 6 | 53 | 20 |

The warning predicted how a seat could win. Overall win rates were similar, 31.0% and 32.9%. The average visible scores were 6.41 and 6.61. Seats on the same board are correlated. Avoid a general embargo or automatic robber priority solely because the other award is accessible.

## Interventions under study

Patrol protects an existing Road lead with an extension if a credible Army holder's shortest capture grows. It also checks whether a comparable settlement can cut such a threat. A tied Knight count can justify playing a Knight before ending when the opponent already holds Road. The local geometry check distinguishes a one-edge capture, a two-edge capture and no witness within two edges. It is bounded and cannot certify that every path is closed.

Candidate adds a price check for wood and brick sales to the Army holder. It compares the same sampled rival hands under the original and exchanged prices, conditioning on ability to pay. A multinomial forecast runs through the rival's next roll, using current production, bank inventory and port ratios. Hidden point and Road Building or Year of Plenty probabilities come from the unseen deck composition, the hero's own cards, public plays and rival card count. It scores a winning capture as 1, a capture one short at 0.45 and one further away at 0.15. This is a weighted exposure measure. It assumes no interim theft, discard, build, fresh purchase or exchange and suppresses sales only for a material increase. A favorable card margin or a newly funded purchase of our own increases tolerance. A known immediate win takes precedence.

### Which exchanges funded a road?

Of 1,619 completed player trades in the same sample, 193 involved the Army holder while it had six or more visible points and did not already hold Road. In 77 it received wood or brick. Holding later transfers and purchases fixed through each party's next turn, removing those exchanges first caused a shortfall on an Army holder purchase 37 times. Its partner depended on the same trade for a purchase 22 times. The holder's 37 dependencies included 25 paid roads, ten settlements and two development purchases. Nevertheless, only 16 of those 77 trades were followed by that seat claiming Road at any later time in the game. Some belong to the same game. These counts motivate a marginal price check and give no reason to reject every such trade.

For reproduction, use the sixteen-character JSON game IDs in `.local/openhex/competition`, filter completed four-seat games with `victoryPoints == 10` and exclude `playerLeft`. The SHA-256 digest of the sorted IDs joined by a newline with no final newline is `723aeb82bf514fa7029fcb0f6690b2da88feb8affff4b95fb98eda46057da767`. Track public award events, played Knights, development purchase and play counts, building points, and road edges. At each turn end record the first qualifying observation for its actor. For trades, call [audit](../evaluations/goal_dependencies.py) once per seat, match each trade by its identifier and inspect the first shortfall. The retrospective purchase labels never enter the policy.

## Independent local pilot

The frozen Guard file had SHA-256 `8de5ff14db0d56d0de73bbbfecc7e17bf1fbe604e97766aa39c4173f1f0ebd52`. Use the [Finisher pilot procedure](R_FINISH.md#fresh-four-player-games) with `rguard` and `v2sites`, starting at 90583000 for 256 seeds. This used the same rotating seats and blocks of Normal, Mixed, Transfer and Ladder. Candidate played 312,774 engine actions across the 256 games including opponent moves. A shadow Sites seat checked the first potential divergence in defense or pricing until a difference appeared. Every changed board ran again with Sites, as did 13 unchanged checks. All 13 checks matched. The median game p95 was 34.96 ms and the maximum was 370 ms, including the shadow decision overhead.

Sites and Guard each won **109 of 256**. Guard lost one Normal board and gained one Ladder board. Both were extensions before passing. On 90583128, Red's extra road with three wood and one brick on turn 57 was followed by an Orange win instead of a Red win. On 90583190, White's extension with three wood and a brick on turn 43 preceded a White win instead of a Red win. Another extension on 90583218 and a rejected wood sale on 90583149 left the hero's result unchanged. The signal is sparse, with four changed boards and two opposing flips. Keep the policy experimental.

## A different defensive opportunity

In [game 7f327bb4b00c4b2d](https://openhex.io/games/7f327bb4b00c4b2d), Blue held Road at five on roll 55. Nimbus held Army, showed five points and had three face-down development cards and length four. The visual score alone hid its risk. Sites and Guard both bought a development card after production at record 1047. Blue then played a Knight, stole ore from White and built a city. Nimbus won after roll 58 with two free roads and a settlement.

The separate [Shield experiment](../evaluations/goal_rshield.py) recognizes a second award at lower public scores when hidden points can matter. An immediate city was already funded with three ore, three wheat and three sheep. Fresh Seat instances built that city, took wood and brick with Year of Plenty and extended Road from five to six. The [reference-engine fixture](../tests/test_rshield.py) checked the three actions. The rival now needed at least three more roads. On the original path Nimbus reached its final development play holding one wood, two brick, wheat, ore and sheep. With those cards a third paid road and the settlement would have needed another wood. This is a fixed-hand counterfactual. Changed negotiations, thefts or purchases might have supplied it. See [local forks](R_POSITION.md) for the decision boundary.

### Replaying the defensive decision

From that same event offset, 128 matched continuations used seat-filtered prefixes and compatible hidden hands. The two policies used identical sampled starts and paired future random streams. Both won 15, Sites alone won 31, Shield alone won 12 and neither won 70. Sites thus won **46 of 128** against **27 of 128** for Shield. All four opponent groups favored Sites.

| Opponents | Paired continuations | Sites wins | Shield wins |
| --- | ---: | ---: | ---: |
| Normal | 32 | 16 | 6 |
| Mixed | 32 | 10 | 6 |
| Transfer | 32 | 10 | 8 |
| Rival | 32 | 10 | 7 |

This is evidence against forcing the defensive extension in the very position that motivated it. The sampled development cards usually differ from the cards eventually revealed in the ranked game. The continuation also changes purchases, Knight use and trades. This cannot identify which part of the defensive line was costly or what Nimbus itself would have chosen. Keep Shield experimental.

To reproduce, follow [the branch example](R_POSITION.md#example) with seeds 90585000 through 90585127. For seed offset `i`, choose `(Normal, Mixed, field_for(seed, 2), Rival)[i % 4]`. Import `Mixed` from `evaluations.goal_arena`, `field_for` from `evaluations.v2field`, and `Rival` from `evaluations.goal_opposition`. Use the default sampled branch, with Sites and Shield as the two policies.
