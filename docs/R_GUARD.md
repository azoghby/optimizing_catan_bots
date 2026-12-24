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
