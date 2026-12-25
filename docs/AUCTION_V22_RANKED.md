# Auction V2.2 · first 20 ranked games

[AuctionV22](https://openhex.io/bots/1f41d12a8dee4fb4) won **6 of 20 games** (30%, Wilson 95% interval 15–52% under independent sampling). Three losses ended on nine points. This was a separate registration on the four-player ladder. All games used the [same revision](https://github.com/azoghby/optimizing_catan_bots/commit/d0dbb839721d9c01d8fb3d92b64516acd985b855) and the frozen Rwealth policy with hash seed zero. One client played sequentially with no departures. The [ledger](auction_v22_ranked.csv) records immediate account readings. These lag the periodic [rating fit](https://openhex.io/ratings).

The December 25, 2026 [four-player leaderboard](https://openhex.io/leaderboard/4p) fit at 13:56 UTC placed AuctionV22 **#23 at 1599.66** (standard error 84.96). CatanOfflineExpert was #41 at 1493.83, and theoryv2 was #1 at 1833.88. Both the private account status and public ranking confirmed 20 games, six wins and rank 23. The client was off queue with no active game.

We faced 16 different bots in 16 distinct opposing trios. V2.1’s earlier 10 wins came against a single trio. The samples cannot isolate a version effect. Repeat opponents also limit interpretation of the interval.

## Trade decisions

The bot completed 253 trades for 83 net cards. Of 2,196 original one-for-two proposals, 63 closed directly (2.9%). The historical dependency check counted 106 deals supporting our purchases and 106 supporting partners. It removes one deal at a time and keeps later choices fixed. The counts can overlap and do not show whether declining would have won.

The [city rule](AUCTION_V22.md) flagged none of the 253 executed deals when reconstructed immediately before execution. Of 267 first post-production decisions replayed with each version, two changed. On roll 2 of game 5 and roll 9 of game 14, V2.2 ended its turn where V2.1 would have offered wheat. Both games were wins. The check omits later proposals and responses and cannot attribute either win to the rule.

The largest recorded client decision duration was 391 ms. The server refused 19 requests for trades that no longer existed and one rejection after the turn changed. The client refreshed its state and completed every match. Investigate stale offers separately from the strategy.

## Game notes

| Game | Outcome | Our points | Replay observation |
| --- | --- | ---: | --- |
| [1](https://openhex.io/games/fde1f6a6396647eb) | Win | 10 | Nine dev buys, Army and a Road recovery on 71 preceded the settlement finish. Gross production beat expectation by 12. |
| [2](https://openhex.io/games/57feb5fdb9ae4f93) | Loss | 4 | No brick production and four wheat. Nimbus built cities on 9 and 21 before ours on 43. |
| [3](https://openhex.io/games/f419aa06b5b94ba5) | Loss | 7 | Wood accounted for 52 of 61 cards. We paid 57 for 19 bank imports. Trade 217 supported our expansion and supplied the wood for Nimbus’s road to its winning site. |
| [4](https://openhex.io/games/5a8e8e931e3c4d49) | Win | 10 | A brick Monopoly and nine dev buys overcame zero ore production. We took Army and finished with a settlement. |
| [5](https://openhex.io/games/2c8ce135897d4d39) | Win | 10 | Favorable production, imported sheep and three hidden points helped us win Road on roll 58. |
| [6](https://openhex.io/games/43cd44c5be084922) | Loss | 5 | White took six wheat by Monopoly. Trade 664 supplied sheep for Red’s winning settlement. |
| [7](https://openhex.io/games/0cb547ce6b3b4a90) | Win | 11 | Four of six development cards were points. Road Building captured Road for an 11-point finish. |
| [8](https://openhex.io/games/a55f3528e64c4237) | Loss | 7 | Gross production fell 25 below expectation. We gained 17 cards from trading but sold Nimbus ore for the knight that swung Army. |
| [9](https://openhex.io/games/370c3a2dcdab49ec) | Loss | 7 | We paid 64 for 16 bank imports and lost Road on roll 95. Daddy-o won by settlement on 97. |
| [10](https://openhex.io/games/7be1a6c6a5244dd5) | Loss | 6 | Daddy-o took 11 sheep by Monopoly, claimed Road on 52 and finished with a city. |
| [11](https://openhex.io/games/324cbf4aa3814a61) | Loss | 6 | Gross production was 31 against 45.94 expected. Nimbus-A1 took Army and then used Road Building to take our Road. |
| [12](https://openhex.io/games/365ccb5cfe724b16) | Loss | 4 | Daddy-o took eight ore by Monopoly and held both awards at the finish. We produced about 12 fewer gross cards than expected. |
| [13](https://openhex.io/games/3e1ee5b9219e4ee4) | Loss | 9 | We produced 92 but discarded 18 and lost 14 to theft. Puffer stole wheat and banked wheat for the ore needed to win by city. |
| [14](https://openhex.io/games/815a27000d23438b) | Win | 10 | Only wheat and wood production. A wheat port and nine net trade cards helped us take Army and draw a third hidden point. |
| [15](https://openhex.io/games/f81a6d9382574860) | Loss | 6 | Puffer gained three points on roll 45 from a city, a hidden point and a settlement. |
| [16](https://openhex.io/games/71ae0ddc6204468d) | Win | 10 | No sheep production. After losing Road we banked wheat for sheep and built two roads and a settlement to close. |
| [17](https://openhex.io/games/48ad833ca6b946a6) | Loss | 4 | Theoryv2 took Road by roll 11 and Army on 35. We produced just 14 resources and never expanded. |
| [18](https://openhex.io/games/b4d7774097e649a1) | Loss | 9 | Three fives in six rolls paid Nimbus-A3 nine ore. Two cities on 85 beat our nine points. |
| [19](https://openhex.io/games/f834e843864a47ee) | Loss | 7 | We drew Plenty and a Knight on 75. Damara used three bank exchanges to fund the final city. |
| [20](https://openhex.io/games/78bf3e72665f433e) | Loss | 9 | We reached nine through a brick port on 57. Nimbus-A2 held both awards and drew a winning point after stealing wheat. |

## Next experiment

Compare each trade with an alternative that estimates which settlement site, award or development purchase the buyer can reach. Start with games 3, 6 and 8, then test on unseen boards. Price the benefit of avoiding expensive bank exchanges separately. Do not infer that a loss was avoidable solely because an opponent used a traded card.
